// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Campo stellare: stelle misurate, posizioni in parsec, eclittica J2000, origine nel Sole,
// epoca 2016,0. Lo stesso codice disegna il vicinato (GCNS, HYG, stelle con pianeti
// dell'archivio NASA) e i livelli di dettaglio delle stelle Gaia DR3 della Galassia.
// La magnitudine apparente si calcola per ogni stella dalla posizione della telecamera:
// m = M + 5 log10(d / 10 pc) = M + 5 log10(d) − 5, d in parsec. Dimensione e intensita' del punto dipendono da m.
// Moto delle stelle: rettilineo, posizione + velocita' x tempo (velocita' eliocentrica dal
// moto proprio e dalla velocita' radiale). Oltre il limite di validita' calcolato dal motore
// (galassia.limite_moto) le stelle misurate non si disegnano.
import * as THREE from 'three';

const UA_KM = 149597870.7;
export const KM_PER_PC = UA_KM * 648000 / Math.PI;
const COLONNE = 8;          // x, y, z (pc), M, Teff (K), vx, vy, vz (pc/anno)
const MARGINE_ETICHETTE = 4; // nome solo alle stelle almeno 4 magnitudini sopra il limite
// Il Sole come punto del campo, visibile da lontano: magnitudine assoluta V 4,81
// (Willmer 2018, ApJS 236, 47), temperatura efficace nominale 5772 K (IAU 2015 B3).
const SOLE_MAG_ASS = 4.81;
const SOLE_TEFF = 5772;
const SOLE_VICINO_KM = 5e11; // da qui in giu' il Sole e' disegnato come corpo, non come punto
// ricostruzione delle posizioni nella scheda grafica: oltre 1000 anni dall'ultima, al piu'
// ogni 250 ms (la parte restante del moto si aggiunge nello shader)
const ANNI_RICOSTRUZIONE = 1000;
const MS_RICOSTRUZIONE = 250;

const VERTICE = /* glsl */ `
  precision highp float;
  attribute float magAss;
  attribute vec3 colore;
  attribute vec3 vel;
  uniform float magLimite;
  uniform float scalaPixel;
  uniform float dtRel;
  uniform int nascosta;
  uniform int nascostaSole;
  uniform int indiceSole;
  uniform int spento;
  varying vec3 vColore;
  varying float vAlfa;
  void main() {
    vec4 mondo = modelMatrix * vec4(position + vel * dtRel, 1.0);
    float dpc = max(length(mondo.xyz - cameraPosition) / ${KM_PER_PC.toFixed(1)}, 1e-9);
    float m = magAss + 5.0 * log(dpc) / log(10.0) - 5.0;
    float k = magLimite - m;
    if (k < 0.0 || gl_VertexID == nascosta || gl_VertexID == nascostaSole || (spento == 1 && gl_VertexID != indiceSole)) {
      gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
      gl_PointSize = 0.0;
      return;
    }
    gl_Position = projectionMatrix * viewMatrix * mondo;
    gl_PointSize = clamp(1.6 + 0.75 * k, 1.6, 12.0) * scalaPixel;
    vAlfa = clamp(0.3 + 0.17 * k, 0.3, 1.0);
    vColore = colore;
  }`;

const FRAMMENTO = /* glsl */ `
  precision highp float;
  varying vec3 vColore;
  varying float vAlfa;
  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float r2 = dot(c, c) * 4.0;
    if (r2 > 1.0) discard;
    gl_FragColor = vec4(vColore, exp(-3.0 * r2) * vAlfa);
  }`;

// Eclittica (z verso il polo) -> scena (y in alto), come in scena.js
function versoScena(x, y, z, v) { return v.set(x, z, -y); }

// proiezione sullo schermo; vero se il punto e' davanti alla telecamera. Il segno si legge
// nello spazio della telecamera: a migliaia di parsec la profondita' proiettata arrotonda a 1.
export function proietta(v, cam) {
  const zCam = cam.matrixWorldInverse.elements[2] * v.x + cam.matrixWorldInverse.elements[6] * v.y
    + cam.matrixWorldInverse.elements[10] * v.z + cam.matrixWorldInverse.elements[14];
  v.project(cam);
  return zCam < 0;
}

export class CampoStellare {
  // dati: Float32Array con COLONNE valori per stella; colori: [[teff, '#rrggbb'], ...]
  // opz: nomi (indice -> nome), sistemi (indice -> sistema planetario), nomeSole (funzione;
  // assente: niente Sole nel campo), prefisso e base degli identificativi, etichette,
  // nomeAnonimo (funzione dell'indice globale)
  constructor(scena, datiCatalogo, colori, opz = {}) {
    this.scena = scena;
    this.prefisso = opz.prefisso ?? 'stella';
    this.base = opz.base ?? 0;
    this.nomeSole = opz.nomeSole ?? null;
    this.nomi = opz.nomi ?? new Map();
    this.sistemi = opz.sistemi ?? new Map();
    this.nomeAnonimo = opz.nomeAnonimo ?? (() => '');
    const extra = this.nomeSole ? COLONNE : 0;
    const dati = new Float32Array(datiCatalogo.length + extra);
    dati.set(datiCatalogo);
    if (extra) dati.set([0, 0, 0, SOLE_MAG_ASS, SOLE_TEFF, 0, 0, 0], datiCatalogo.length);
    this.n = dati.length / COLONNE;
    this.indiceSole = this.nomeSole ? this.n - 1 : -1;
    this.posKm = new Float64Array(this.n * 3);
    this.velKm = new Float64Array(this.n * 3);   // km/anno
    this.magAss = new Float32Array(this.n);
    this.magLimite = 8;
    this.dt = 0;          // anni dall'epoca del catalogo
    this.dt0 = 0;         // anni dall'epoca alla ricostruzione delle posizioni
    this.ultimaRicostruzione = 0;
    this.spento = false;
    const colore = new Float32Array(this.n * 3);
    const vel = new Float32Array(this.n * 3);
    const tabella = colori.map(([t, c]) => [Math.log(t), new THREE.Color(c)]);
    const neutro = new THREE.Color('#fff4ea');
    const tmp = new THREE.Color();
    const v = new THREE.Vector3();
    for (let i = 0; i < this.n; i++) {
      const r = COLONNE * i;
      for (let k = 0; k < 3; k++) {
        this.posKm[3 * i + k] = dati[r + k] * KM_PER_PC;
        this.velKm[3 * i + k] = dati[r + 5 + k] * KM_PER_PC;
      }
      versoScena(this.velKm[3 * i], this.velKm[3 * i + 1], this.velKm[3 * i + 2], v);
      vel[3 * i] = v.x; vel[3 * i + 1] = v.y; vel[3 * i + 2] = v.z;
      this.magAss[i] = dati[r + 3];
      const teff = dati[r + 4];
      // il colore resta nello spazio sRGB della tabella: il punto non passa per l'illuminazione
      if (teff > 0) this._coloreTeff(tabella, Math.log(teff), tmp); else tmp.copy(neutro);
      colore.set([tmp.r, tmp.g, tmp.b], 3 * i);
    }
    this.ancora = [0, 0, 0];
    const geo = new THREE.BufferGeometry();
    this.attrPos = new THREE.BufferAttribute(new Float32Array(this.n * 3), 3);
    geo.setAttribute('position', this.attrPos);
    geo.setAttribute('magAss', new THREE.BufferAttribute(this.magAss, 1));
    geo.setAttribute('colore', new THREE.BufferAttribute(colore, 3));
    geo.setAttribute('vel', new THREE.BufferAttribute(vel, 3));
    this.materiale = new THREE.ShaderMaterial({
      vertexShader: VERTICE, fragmentShader: FRAMMENTO,
      uniforms: {
        magLimite: { value: this.magLimite },
        scalaPixel: { value: scena.renderer.getPixelRatio() },
        dtRel: { value: 0 },
        nascosta: { value: -1 },
        nascostaSole: { value: -1 },
        indiceSole: { value: this.indiceSole },
        spento: { value: 0 },
      },
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, transparent: false,
    });
    this.punti = new THREE.Points(geo, this.materiale);
    this.punti.frustumCulled = false;
    this.punti.renderOrder = -1; // prima dei corpi: i pianeti coprono le stelle dietro di loro
    this._ricostruisci([0, 0, 0]);
    scena.scene.add(this.punti);

    // contrassegno della stella selezionata
    this.contrassegno = new THREE.Sprite(new THREE.SpriteMaterial({
      map: scena.texSagoma, color: 0xffe28a, sizeAttenuation: false, depthTest: false, transparent: true,
    }));
    this.contrassegno.scale.setScalar(0.03);
    this.contrassegno.visible = false;
    scena.scene.add(this.contrassegno);

    // etichette: un insieme fisso di pulsanti riassegnati alle stelle con nome piu' brillanti
    this.etichette = [];
    for (let k = 0; k < (opz.etichette ?? 14); k++) {
      const el = document.createElement('button');
      el.className = 'etichetta tipo-stella-lontana';
      el.innerHTML = '<span class="punto"></span><span class="nome"></span>';
      el.style.display = 'none';
      el.addEventListener('click', (e) => { e.stopPropagation(); const id = this.idDi(Number(el.dataset.i)); if (el.dataset.i && id) scena.alSeleziona(id); });
      el.addEventListener('dblclick', (e) => { e.stopPropagation(); const id = this.idDi(Number(el.dataset.i)); if (el.dataset.i && id) scena.alCentra(id); });
      scena.livelloEtichette.appendChild(el);
      this.etichette.push(el);
    }
    this.assegnate = [];       // indici delle stelle con etichetta
    this.ultimaScelta = 0;
    this.coloreCss = (i) => `rgb(${[0, 1, 2].map((k) => Math.round(255 * colore[3 * i + k])).join(',')})`;
  }

  _coloreTeff(tabella, lt, out) {
    if (lt <= tabella[0][0]) return out.copy(tabella[0][1]);
    for (let k = 1; k < tabella.length; k++) {
      if (lt <= tabella[k][0]) {
        const f = (lt - tabella[k - 1][0]) / (tabella[k][0] - tabella[k - 1][0]);
        return out.copy(tabella[k - 1][1]).lerp(tabella[k][1], f);
      }
    }
    return out.copy(tabella[tabella.length - 1][1]);
  }

  // Le posizioni nella scheda grafica sono relative a un'ancora vicina al punto osservato:
  // cosi' la precisione singola resta sufficiente anche accanto a una stella lontana.
  _ricostruisci(ancora) {
    this.ancora = [...ancora];
    this.dt0 = this.dt;
    this.ultimaRicostruzione = performance.now();
    const a = this.attrPos.array;
    const v = new THREE.Vector3();
    const p = this.posKm;
    const w = this.velKm;
    const t = this.dt;
    for (let i = 0; i < this.n; i++) {
      const j = 3 * i;
      versoScena(p[j] + w[j] * t - ancora[0], p[j + 1] + w[j + 1] * t - ancora[1], p[j + 2] + w[j + 2] * t - ancora[2], v);
      a[j] = v.x; a[j + 1] = v.y; a[j + 2] = v.z;
    }
    this.attrPos.needsUpdate = true;
    this.materiale.uniforms.dtRel.value = 0;
  }

  // dopo un aggiornamento dei cataloghi il campo si ricrea
  rimuovi() {
    this.scena.scene.remove(this.punti, this.contrassegno);
    this.punti.geometry.dispose();
    this.materiale.dispose();
    for (const el of this.etichette) el.remove();
    if (this.scena.campo === this) this.scena.campo = null;
    this.scena.campiGaia = this.scena.campiGaia.filter((c) => c !== this);
  }

  // posizione all'istante corrente, km
  posizione(i) {
    const j = 3 * i;
    const t = this.dt;
    return [this.posKm[j] + this.velKm[j] * t, this.posKm[j + 1] + this.velKm[j + 1] * t, this.posKm[j + 2] + this.velKm[j + 2] * t];
  }

  nome(i) { return i === this.indiceSole ? this.nomeSole() : (this.nomi.get(i) ?? null); }

  // indice locale dall'identificativo della scena, null se non appartiene al campo
  indiceDa(id) {
    if (typeof id !== 'string' || !id.startsWith(`${this.prefisso}:`)) return null;
    const i = Number(id.slice(this.prefisso.length + 1)) - this.base;
    return i >= 0 && i < this.n && i !== this.indiceSole ? i : null;
  }

  // identificativo per la scena: il Sole e' un corpo; da un sistema esterno non si seleziona
  idDi(i) {
    if (i !== this.indiceSole) return `${this.prefisso}:${this.base + i}`;
    return this.scena.corpi.get('sole')?.presente ? 'sole' : null;
  }

  impostaMagLimite(m) {
    this.magLimite = m;
    this.materiale.uniforms.magLimite.value = m;
    this.ultimaScelta = 0;
  }

  // tempo dall'epoca del catalogo (anni) e stelle spente oltre il limite del moto rettilineo
  impostaTempo(dtAnni, spento) {
    this.dt = dtAnni;
    this.spento = spento;
    this.materiale.uniforms.dtRel.value = dtAnni - this.dt0;
    this.materiale.uniforms.spento.value = spento ? 1 : 0;
  }

  // stella da non disegnare: la stella di un sistema aperto, gia' presente come corpo
  nascondi(i) { this.materiale.uniforms.nascosta.value = i ?? -1; }

  // posizione della telecamera in km, eclittica, origine nel Sole
  _telecamera() {
    const f = this.scena.fuoco.pos;
    const c = this.scena.camera.position;
    return [f[0] + c.x, f[1] - c.z, f[2] + c.y];
  }

  magnitudineApparente(i, tel = this._telecamera()) {
    const p = this.posizione(i);
    const d = Math.hypot(p[0] - tel[0], p[1] - tel[1], p[2] - tel[2]) / KM_PER_PC;
    return this.magAss[i] + 5 * Math.log10(Math.max(d, 1e-9)) - 5;
  }

  _visibile(i) {
    const u = this.materiale.uniforms;
    return i !== u.nascosta.value && i !== u.nascostaSole.value && (!this.spento || i === this.indiceSole);
  }

  // Ogni fotogramma: posizione rispetto al punto osservato, contrassegno, etichette
  aggiorna(selezionato, inTransizione) {
    const f = this.scena.fuoco.pos;
    const scarto = Math.hypot(f[0] - this.ancora[0], f[1] - this.ancora[1], f[2] - this.ancora[2]);
    const adesso = performance.now();
    const tardi = Math.abs(this.dt - this.dt0) > ANNI_RICOSTRUZIONE && adesso - this.ultimaRicostruzione > MS_RICOSTRUZIONE;
    if ((!inTransizione && scarto > 1e10) || tardi) this._ricostruisci(inTransizione ? this.ancora : f);
    versoScena(this.ancora[0] - f[0], this.ancora[1] - f[1], this.ancora[2] - f[2], this.punti.position);
    const tel = this._telecamera();
    const soleCorpo = this.indiceSole >= 0 && this.scena.corpi.get('sole')?.presente && Math.hypot(...tel) < SOLE_VICINO_KM;
    this.materiale.uniforms.nascostaSole.value = soleCorpo ? this.indiceSole : -1;
    const sel = this.indiceDa(selezionato);
    this.contrassegno.visible = sel !== null && !this.spento;
    if (this.contrassegno.visible) {
      const p = this.posizione(sel);
      versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], this.contrassegno.position);
    }
    if (!this.etichette.length) return;
    if (adesso - this.ultimaScelta > 400) { this.ultimaScelta = adesso; this._scegliEtichette(sel); }
    this._posizionaEtichette(sel);
  }

  // stelle con nome piu' brillanti viste dalla telecamera (piu' quella selezionata)
  _scegliEtichette(sel) {
    const tel = this._telecamera();
    const candidati = [];
    const elenco = this.indiceSole >= 0 ? [...this.nomi.keys(), this.indiceSole] : [...this.nomi.keys()];
    for (const i of elenco) {
      if (!this._visibile(i)) continue;
      const m = this.magnitudineApparente(i, tel);
      if (m <= this.magLimite - MARGINE_ETICHETTE) candidati.push([m, i]);
    }
    candidati.sort((a, b) => a[0] - b[0]);
    const scelte = [];
    const v = new THREE.Vector3();
    const f = this.scena.fuoco.pos;
    for (const [, i] of candidati) {
      if (scelte.length >= this.etichette.length - 1) break;
      const p = this.posizione(i);
      if (proietta(versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], v), this.scena.camera) && Math.abs(v.x) < 1 && Math.abs(v.y) < 1) scelte.push(i);
    }
    if (sel !== null && !scelte.includes(sel) && !this.spento) scelte.push(sel);
    this.assegnate = scelte;
    this.etichette.forEach((el, k) => {
      const i = scelte[k];
      if (i === undefined) { el.dataset.i = ''; el.style.display = 'none'; return; }
      if (el.dataset.i !== String(i)) {
        el.dataset.i = String(i);
        el.querySelector('.nome').textContent = this.nome(i) ?? this.nomeAnonimo(this.base + i);
        el.querySelector('.punto').style.background = this.coloreCss(i);
        el.classList.toggle('con-pianeti', this.sistemi.has(i));
      }
    });
  }

  _posizionaEtichette(sel) {
    const w = this.scena.contenitore.clientWidth;
    const h = this.scena.contenitore.clientHeight;
    const f = this.scena.fuoco.pos;
    const v = new THREE.Vector3();
    this.etichette.forEach((el, k) => {
      const i = this.assegnate[k];
      if (i === undefined) return;
      const p = this.posizione(i);
      const davanti = proietta(versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], v), this.scena.camera) && this._visibile(i);
      el.style.display = davanti ? '' : 'none';
      if (davanti) el.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
      el.classList.toggle('selezionata', i === sel);
    });
  }

  // Stella sotto il puntatore: la piu' brillante entro 8 pixel fra quelle disegnate.
  // Restituisce [identificativo, magnitudine apparente] oppure null.
  scegli(clientX, clientY) {
    const r = this.scena.renderer.domElement.getBoundingClientRect();
    const px = clientX - r.left;
    const py = clientY - r.top;
    const cam = this.scena.camera;
    cam.updateMatrixWorld();
    const m = new THREE.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse).elements;
    const f = this.scena.fuoco.pos;
    const tel = this._telecamera();
    const t = this.dt;
    let migliore = null;
    let mMigliore = Infinity;
    for (let i = 0; i < this.n; i++) {
      if (!this._visibile(i)) continue;
      const j = 3 * i;
      // scena: (x, z, -y) rispetto al punto osservato
      const x = this.posKm[j] + this.velKm[j] * t - f[0];
      const y = this.posKm[j + 2] + this.velKm[j + 2] * t - f[2];
      const z = -(this.posKm[j + 1] + this.velKm[j + 1] * t - f[1]);
      const cw = m[3] * x + m[7] * y + m[11] * z + m[15];
      if (cw <= 0) continue;
      const sx = ((m[0] * x + m[4] * y + m[8] * z + m[12]) / cw + 1) / 2 * r.width;
      const sy = (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / cw) / 2 * r.height;
      if (Math.abs(sx - px) > 5 || Math.abs(sy - py) > 5) continue;   // margine di scelta, pixel
      const ma = this.magnitudineApparente(i, tel);
      if (ma > this.magLimite) continue;
      if (ma < mMigliore) { mMigliore = ma; migliore = i; }
    }
    if (migliore === null) return null;
    const id = this.idDi(migliore);
    return id ? [id, mMigliore] : null;
  }

  // ricerca per nome: prima le corrispondenze esatte, poi quelle che iniziano con il testo
  cerca(testo, quante = 30) {
    const t = testo.trim().toLowerCase();
    if (!t) return [];
    const esatte = [];
    const iniziano = [];
    for (const [i, n] of this.nomi) {
      const l = n.toLowerCase();
      if (l === t) esatte.push(i);
      else if (iniziano.length < quante && l.startsWith(t)) iniziano.push(i);
    }
    return [...esatte, ...iniziano].slice(0, quante);
  }
}
