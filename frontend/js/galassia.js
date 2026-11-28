// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Galassia vista da lontano: MODELLO, non stelle misurate. Campione della densita' stellare
// di McMillan (2017) calcolato dal motore con galpy (dischi sottile e spesso e bulge): ogni
// punto rappresenta la stessa massa stellare. Rotazione differenziale con la velocita'
// angolare Omega(R) = vc(R) / R della curva di rotazione del modello; il Sole segue la sua
// orbita integrata nel potenziale. La scena resta centrata sul Sole: la Galassia si muove
// intorno a lui. Il modello compare quando la telecamera si allontana oltre circa un
// kiloparsec, dove le stelle misurate diventano rade.
import * as THREE from 'three';
import { KM_PER_PC, proietta } from './campo.js';

const KM_PER_KPC = 3.0856775814913673e16;
const ANNO_S = 365.25 * 86400;
const DISSOLVENZA_PC = [1000, 4000]; // distanza della telecamera dal Sole: da invisibile a pieno
const ALFA_MASSIMA = 0.07;
const ORBITA_VISIBILE_ANNI = 250e6;   // tratto dell'orbita del Sole disegnato, prima e dopo
const ALFA_STRUTTURA = 0.16;          // bracci e barra, a piena visibilita'

const VERTICE = /* glsl */ `
  precision highp float;
  attribute float raggio;
  attribute float fi0;
  attribute float quota;
  attribute float omega;
  attribute float componente;
  uniform float dt;
  uniform mat3 matrice;
  uniform vec3 scarto;
  uniform float alfa;
  uniform float scalaPixel;
  varying vec3 vColore;
  varying float vAlfa;
  void main() {
    float fi = fi0 + omega * dt;
    // galpy -> Galactocentric di astropy (x cambia segno), poi eclittica in parsec
    vec3 gc = vec3(-raggio * cos(fi), raggio * sin(fi), quota);
    vec3 e = matrice * gc + scarto;
    vec3 s = vec3(e.x, e.z, -e.y) * ${KM_PER_PC.toFixed(1)};
    gl_Position = projectionMatrix * viewMatrix * vec4(s, 1.0);
    gl_PointSize = 1.6 * scalaPixel;
    vColore = componente > 0.5 ? vec3(1.0, 0.86, 0.66) : vec3(0.78, 0.84, 1.0);
    vAlfa = alfa;
  }`;

const FRAMMENTO = /* glsl */ `
  precision highp float;
  varying vec3 vColore;
  varying float vAlfa;
  void main() {
    vec2 c = gl_PointCoord - 0.5;
    if (dot(c, c) > 0.25) discard;
    gl_FragColor = vec4(vColore * vAlfa, 1.0);
  }`;

// Bracci (Reid et al. 2019) e barra (Wegg et al. 2015): rotazione rigida con la velocita'
// angolare del disegno; si spengono oltre l'intervallo di tempo in cui l'incertezza di quella
// velocita' sposta l'angolo di piu' di 30 gradi (limiti dal motore).
const VERTICE_STRUTTURA = /* glsl */ `
  precision highp float;
  attribute float raggio;
  attribute float fi0;
  attribute float quota;
  attribute float componente;
  attribute float peso;
  attribute float omega;
  uniform float dt;
  uniform mat3 matrice;
  uniform vec3 scarto;
  uniform float alfa;
  uniform float scalaPixel;
  uniform float limiteBracci;
  uniform float limiteBarra;
  varying vec3 vColore;
  varying float vAlfa;
  void main() {
    float fi = fi0 + omega * dt;
    vec3 gc = vec3(-raggio * cos(fi), raggio * sin(fi), quota);
    vec3 e = matrice * gc + scarto;
    vec3 s = vec3(e.x, e.z, -e.y) * ${KM_PER_PC.toFixed(1)};
    gl_Position = projectionMatrix * viewMatrix * vec4(s, 1.0);
    gl_PointSize = 1.8 * scalaPixel;
    bool barra = componente > 2.5;
    float limite = barra ? limiteBarra : limiteBracci;
    vColore = barra ? vec3(1.0, 0.8, 0.55) : vec3(0.6, 0.76, 1.0);
    vAlfa = abs(dt) > limite ? 0.0 : alfa * peso;
  }`;

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

// interpolazione lineare in una tabella ordinata
function interpola(x, xs, ys) {
  if (x <= xs[0]) return ys[0];
  if (x >= xs[xs.length - 1]) return ys[ys.length - 1];
  let a = 0;
  let b = xs.length - 1;
  while (b - a > 1) { const m = (a + b) >> 1; if (xs[m] <= x) a = m; else b = m; }
  return ys[a] + (ys[b] - ys[a]) * (x - xs[a]) / (xs[b] - xs[a]);
}

export class ModelloGalassia {
  // campione: Float32Array con R (kpc), fi (rad), z (kpc), componente; descr: messaggio galassia
  constructor(scena, campione, descr, nomeCentro) {
    this.scena = scena;
    const n = campione.length / 4;
    this.n = n;
    const raggio = new Float32Array(n);
    const fi0 = new Float32Array(n);
    const quota = new Float32Array(n);
    const comp = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      raggio[i] = campione[4 * i];
      fi0[i] = campione[4 * i + 1];
      quota[i] = campione[4 * i + 2];
      comp[i] = campione[4 * i + 3];
    }
    const geo = new THREE.BufferGeometry();
    // posizione fittizia: il vertice si calcola nello shader
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    geo.setAttribute('raggio', new THREE.BufferAttribute(raggio, 1));
    geo.setAttribute('fi0', new THREE.BufferAttribute(fi0, 1));
    geo.setAttribute('quota', new THREE.BufferAttribute(quota, 1));
    geo.setAttribute('componente', new THREE.BufferAttribute(comp, 1));
    this.attrOmega = new THREE.BufferAttribute(new Float32Array(n), 1);
    geo.setAttribute('omega', this.attrOmega);
    this.materiale = new THREE.ShaderMaterial({
      vertexShader: VERTICE, fragmentShader: FRAMMENTO,
      uniforms: {
        dt: { value: 0 }, matrice: { value: new THREE.Matrix3() }, scarto: { value: new THREE.Vector3() },
        alfa: { value: 0 }, scalaPixel: { value: scena.renderer.getPixelRatio() },
      },
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, transparent: true,
    });
    this.punti = new THREE.Points(geo, this.materiale);
    this.punti.frustumCulled = false;
    this.punti.renderOrder = -2;
    scena.scene.add(this.punti);

    // orbita del Sole: tratto intorno all'istante corrente
    this.orbita = new THREE.Line(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: 0xffe28a, transparent: true, opacity: 0.6 }));
    this.orbita.frustumCulled = false;
    scena.scene.add(this.orbita);

    // centro galattico: contrassegno ed etichetta
    this.centro = new THREE.Sprite(new THREE.SpriteMaterial({
      map: scena.texSagoma, color: 0xffb46b, sizeAttenuation: false, depthTest: false, transparent: true,
    }));
    this.centro.scale.setScalar(0.03);
    scena.scene.add(this.centro);
    this.etichetta = document.createElement('button');
    this.etichetta.className = 'etichetta tipo-galassia';
    this.etichetta.innerHTML = '<span class="punto" style="background:#ffb46b"></span><span class="nome"></span>';
    this.etichetta.addEventListener('click', (e) => { e.stopPropagation(); scena.alSeleziona('galassia:centro'); });
    this.etichetta.addEventListener('dblclick', (e) => { e.stopPropagation(); scena.alCentra('galassia:centro'); });
    scena.livelloEtichette.appendChild(this.etichetta);
    this.nomeCentro = nomeCentro;
    this.aggiornaNome();

    this.dt = 0;
    this.alfa = 0;
    this.struttura = null;      // bracci e barra, caricati a richiesta
    this.mostraStruttura = false;
    this.soleEcl = [0, 0, 0];   // posizione del Sole rispetto al centro, eclittica, pc
    this.imposta(descr);
  }

  aggiornaNome() { this.etichetta.querySelector('.nome').textContent = this.nomeCentro(); }

  // nuovo modello (fattore dell'alone): velocita' angolari, orbita del Sole, matrice
  imposta(descr) {
    this.descr = descr;
    const A = descr.terna.A;
    this.A = A;
    this.materiale.uniforms.matrice.value.set(A[0][0], A[0][1], A[0][2], A[1][0], A[1][1], A[1][2], A[2][0], A[2][1], A[2][2]);
    // Omega(R) in radianti all'anno, nel verso di rotazione di galpy
    const Rs = descr.curva.R_kpc;
    const vc = descr.curva.totale_km_s;
    const raggio = this.punti.geometry.attributes.raggio.array;
    const om = this.attrOmega.array;
    for (let i = 0; i < this.n; i++) {
      const R = Math.max(raggio[i], Rs[0]);
      om[i] = interpola(R, Rs, vc) / (R * KM_PER_KPC) * ANNO_S;
    }
    this.attrOmega.needsUpdate = true;
    // orbita del Sole in eclittica (pc), centrata sul centro galattico
    const o = descr.orbita;
    this.anni = o.anni;
    this.passo = o.anni[1] - o.anni[0];
    this.orbitaEcl = new Float64Array(o.pos_kpc.length * 3);
    const pos = new Float32Array(o.pos_kpc.length * 3);
    const v = new THREE.Vector3();
    o.pos_kpc.forEach((p, k) => {
      const e = this._ecl(p);
      this.orbitaEcl.set(e, 3 * k);
      versoScena(e[0], e[1], e[2], v);
      pos.set([v.x, v.y, v.z], 3 * k);
    });
    this.orbita.geometry.dispose();
    this.orbita.geometry = new THREE.BufferGeometry();
    this.orbita.geometry.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    this.orbita.scale.setScalar(KM_PER_PC);
    this.impostaTempo(this.dt);
  }

  _ecl(p) {
    const A = this.A;
    return [0, 1, 2].map((r) => A[r][0] * p[0] + A[r][1] * p[1] + A[r][2] * p[2]);
  }

  // campione: Float32Array a 6 colonne (R, fi, z, componente, peso, omega); info: limiti dal motore
  impostaStruttura(campione, info) {
    const n = campione.length / 6;
    const col = (k) => { const a = new Float32Array(n); for (let i = 0; i < n; i++) a[i] = campione[6 * i + k]; return a; };
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    ['raggio', 'fi0', 'quota', 'componente', 'peso', 'omega'].forEach((nome, k) => geo.setAttribute(nome, new THREE.BufferAttribute(col(k), 1)));
    const u = this.materiale.uniforms;
    const materiale = new THREE.ShaderMaterial({
      vertexShader: VERTICE_STRUTTURA, fragmentShader: FRAMMENTO,
      uniforms: {
        dt: { value: this.dt }, matrice: u.matrice, scarto: u.scarto, alfa: { value: 0 }, scalaPixel: u.scalaPixel,
        limiteBracci: { value: info.bracci_anni }, limiteBarra: { value: info.barra_anni },
      },
      blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, transparent: true,
    });
    this.struttura = new THREE.Points(geo, materiale);
    this.struttura.frustumCulled = false;
    this.struttura.renderOrder = -1;
    this.struttura.visible = false;
    this.scena.scene.add(this.struttura);
  }

  // tempo dall'epoca 2016,0, anni; fuori dall'intervallo integrato il Sole resta all'estremo
  impostaTempo(dtAnni) {
    this.dt = dtAnni;
    this.fuori = dtAnni < this.anni[0] || dtAnni > this.anni[this.anni.length - 1];
    const x = Math.min(Math.max((dtAnni - this.anni[0]) / this.passo, 0), this.anni.length - 1);
    const k = Math.min(Math.floor(x), this.anni.length - 2);
    const f = x - k;
    const e = this.orbitaEcl;
    this.soleEcl = [0, 1, 2].map((c) => e[3 * k + c] + (e[3 * (k + 1) + c] - e[3 * k + c]) * f);
    this.materiale.uniforms.dt.value = dtAnni;
    if (this.struttura) this.struttura.material.uniforms.dt.value = dtAnni;
    const mezzo = Math.round(ORBITA_VISIBILE_ANNI / this.passo);
    const inizio = Math.max(0, k - mezzo);
    this.orbita.geometry.setDrawRange(inizio, Math.min(2 * mezzo, this.anni.length - inizio));
  }

  // centro galattico nella scena, km (origine nel Sole)
  posizioneCentro() { return this.soleEcl.map((c) => -c * KM_PER_PC); }

  // Ogni fotogramma: posizione rispetto al punto osservato e dissolvenza con la distanza
  aggiorna(selezionato) {
    const f = this.scena.fuoco.pos;
    const c = this.scena.camera.position;
    const tel = [f[0] + c.x, f[1] - c.z, f[2] + c.y];
    const dpc = Math.hypot(...tel) / KM_PER_PC;
    const [a, b] = DISSOLVENZA_PC;
    const k = Math.min(1, Math.max(0, Math.log(dpc / a) / Math.log(b / a)));
    this.alfa = k;
    this.materiale.uniforms.alfa.value = ALFA_MASSIMA * k;
    this.punti.visible = k > 0;
    if (this.struttura) {
      this.struttura.visible = this.mostraStruttura && k > 0;
      this.struttura.material.uniforms.alfa.value = ALFA_STRUTTURA * k;
    }
    this.orbita.visible = k > 0;
    this.orbita.material.opacity = 0.6 * k;
    // scarto: - posizione del Sole - punto osservato, pc
    const s = this.soleEcl;
    this.materiale.uniforms.scarto.value.set(-s[0] - f[0] / KM_PER_PC, -s[1] - f[1] / KM_PER_PC, -s[2] - f[2] / KM_PER_PC);
    versoScena(-s[0] * KM_PER_PC - f[0], -s[1] * KM_PER_PC - f[1], -s[2] * KM_PER_PC - f[2], this.orbita.position);
    const pc = this.posizioneCentro();
    versoScena(pc[0] - f[0], pc[1] - f[1], pc[2] - f[2], this.centro.position);
    const visibile = k > 0 || selezionato === 'galassia:centro';
    this.centro.visible = visibile;
    const v = this.centro.position.clone();
    const davanti = proietta(v, this.scena.camera) && visibile;
    this.etichetta.style.display = davanti ? '' : 'none';
    if (davanti) {
      const w = this.scena.contenitore.clientWidth;
      const h = this.scena.contenitore.clientHeight;
      this.etichetta.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
    }
    this.etichetta.classList.toggle('selezionata', selezionato === 'galassia:centro');
  }
}
