// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Gruppo Locale: Andromeda (M31), M33 e Grande Nube di Magellano intorno alla Via Lattea.
// MODELLO a realizzazioni: il motore integra migliaia di futuri possibili estratti dalle
// incertezze delle misure (metodo di Sawala e colleghi 2025); qui si disegnano la realizzazione
// con i valori centrali (contrassegni ed etichette, con la traiettoria) e una nuvola delle prime
// realizzazioni, ciascuna un punto per galassia. Posizioni relative alla Via Lattea (o a cio'
// che la contiene dopo una fusione), nel sistema galattocentrico di astropy, portate
// nell'eclittica della scena con la terna del modello della Galassia. Solo futuro: prima di
// oggi le galassie restano nella posizione misurata.
import * as THREE from 'three';
import { KM_PER_PC, proietta } from './campo.js';

const DISSOLVENZA_PC = [15000, 60000];   // distanza della telecamera dal Sole
export const COLORI_GRUPPO = { M31: '#ff9ec7', M33: '#8be0a4', LMC: '#8fd3ff', MW: '#ffb46b' };

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

export class GruppoLocale {
  // descr: messaggio gruppo_locale con risultato; binario: Float32Array (centrale poi realizzazioni)
  constructor(scena, descr, binario, nomeDi) {
    this.scena = scena;
    this.nomeDi = nomeDi;
    this.gruppo = new THREE.Group();
    scena.scene.add(this.gruppo);
    this.etichette = new Map();
    this.contrassegni = new Map();
    this.linee = [];
    this.nuvola = null;
    this.alfa = 0;
    this.dtGyr = 0;
    this.imposta(descr, binario);
  }

  imposta(descr, binario) {
    this._svuota();
    const r = descr.risultato;
    this.descr = descr;
    this.galassie = r.galassie;
    const k = this.galassie.length;
    this.passoGyr = descr.parametri.fotogrammi_ogni_gyr;
    this.fotogrammi = Math.round(descr.parametri.durata_gyr / this.passoGyr) + 1;
    const nCentrale = this.fotogrammi * k * 3;
    this.centrale = binario.subarray(0, nCentrale);
    this.realizzazioni = binario.subarray(nCentrale);
    this.R = this.realizzazioni.length / (this.fotogrammi * k * 3);
    this.fuse = r.fuse_mostrate;

    // traiettoria della realizzazione centrale di ciascuna galassia (pc, eclittica)
    for (let g = 1; g < k; g++) {
      const id = this.galassie[g];
      const pos = new Float32Array(this.fotogrammi * 3);
      for (let f = 0; f < this.fotogrammi; f++) {
        const e = this._ecl(this.centrale, (f * k + g) * 3);
        const v = versoScena(e[0], e[1], e[2], new THREE.Vector3());
        pos.set([v.x, v.y, v.z], 3 * f);
      }
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      const linea = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: COLORI_GRUPPO[id], transparent: true, opacity: 0.45 }));
      linea.scale.setScalar(KM_PER_PC);
      linea.frustumCulled = false;
      this.gruppo.add(linea);
      this.linee.push(linea);

      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
        map: this.scena.texSagoma, color: COLORI_GRUPPO[id], sizeAttenuation: false, depthTest: false, transparent: true,
      }));
      sprite.scale.setScalar(0.03);
      this.gruppo.add(sprite);
      this.contrassegni.set(id, sprite);

      const el = document.createElement('button');
      el.className = 'etichetta tipo-galassia';
      el.innerHTML = `<span class="punto" style="background:${COLORI_GRUPPO[id]}"></span><span class="nome"></span>`;
      el.addEventListener('click', (ev) => { ev.stopPropagation(); this.scena.alSeleziona(`gruppo:${id}`); });
      el.addEventListener('dblclick', (ev) => { ev.stopPropagation(); this.scena.alCentra(`gruppo:${id}`); });
      this.scena.livelloEtichette.appendChild(el);
      this.etichette.set(id, el);
    }
    this.aggiornaNomi();

    // nuvola delle realizzazioni: un punto per galassia (esclusa la Via Lattea) e realizzazione
    const n = this.R * (k - 1);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    const colori = new Float32Array(n * 3);
    const c = new THREE.Color();
    for (let s = 0; s < this.R; s++) {
      for (let g = 1; g < k; g++) {
        c.set(COLORI_GRUPPO[this.galassie[g]]);
        colori.set([c.r, c.g, c.b], 3 * (s * (k - 1) + g - 1));
      }
    }
    geo.setAttribute('color', new THREE.BufferAttribute(colori, 3));
    this.nuvola = new THREE.Points(geo, new THREE.PointsMaterial({
      size: 3, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.55, depthTest: false, depthWrite: false,
    }));
    this.nuvola.frustumCulled = false;
    this.nuvola.scale.setScalar(KM_PER_PC);
    this.gruppo.add(this.nuvola);
    this.impostaTempo(this.dtGyr * 1e9);
  }

  _svuota() {
    for (const o of [...this.gruppo.children]) {
      o.geometry?.dispose();
      o.material?.dispose();
      this.gruppo.remove(o);
    }
    for (const el of this.etichette.values()) el.remove();
    this.etichette.clear();
    this.contrassegni.clear();
    this.linee = [];
  }

  rimuovi() {
    this._svuota();
    this.scena.scene.remove(this.gruppo);
  }

  aggiornaNomi() {
    for (const [id, el] of this.etichette) el.querySelector('.nome').textContent = this.nomeDi(`gruppo:${id}`);
  }

  // galattocentrico (kpc) -> eclittica (pc) con la terna del modello della Galassia
  _ecl(arr, o) {
    const A = this.scena.modello?.A;
    if (!A) return [0, 0, 0];
    const x = arr[o]; const y = arr[o + 1]; const z = arr[o + 2];
    return [0, 1, 2].map((r) => A[r][0] * x + A[r][1] * y + A[r][2] * z);
  }

  // tempo dall'epoca dei cataloghi, anni; prima di oggi: posizioni misurate
  impostaTempo(dtAnni) {
    this.dtGyr = Math.max(0, dtAnni / 1e9);
    const x = Math.min(this.dtGyr / this.passoGyr, this.fotogrammi - 1);
    this.f0 = Math.min(Math.floor(x), this.fotogrammi - 2);
    this.fr = x - this.f0;
    this.fuori = dtAnni / 1e9 > this.descr.parametri.durata_gyr;
    const k = this.galassie.length;
    const pos = this.nuvola.geometry.attributes.position;
    for (let s = 0; s < this.R; s++) {
      for (let g = 1; g < k; g++) {
        const p = this._interpolata(this.realizzazioni, (f) => ((f * this.R + s) * k + g) * 3);
        pos.setXYZ(s * (k - 1) + g - 1, p[0], p[2], -p[1]);
      }
    }
    pos.needsUpdate = true;
    for (const l of this.linee) l.geometry.setDrawRange(0, Math.max(2, this.f0 + 2));
  }

  _interpolata(arr, indice) {
    const a = this._ecl(arr, indice(this.f0));
    const b = this._ecl(arr, indice(this.f0 + 1));
    return [0, 1, 2].map((c) => a[c] + (b[c] - a[c]) * this.fr);
  }

  // posizione di una galassia nella scena (km, origine nel Sole)
  posizione(id) {
    // punto di vista d'insieme: a meta' strada fra la Via Lattea e Andromeda
    if (id === 'centro') {
      const c = this.scena.modello ? this.scena.modello.posizioneCentro() : [0, 0, 0];
      const m = this.posizione('M31');
      return [0, 1, 2].map((k) => (c[k] + m[k]) / 2);
    }
    const g = this.galassie.indexOf(id);
    const centro = this.scena.modello ? this.scena.modello.posizioneCentro() : [0, 0, 0];
    if (g < 0) return centro;
    const k = this.galassie.length;
    const p = this._interpolata(this.centrale, (f) => (f * k + g) * 3);
    return [0, 1, 2].map((c) => centro[c] + p[c] * KM_PER_PC);
  }

  aggiorna(selezionato) {
    const f = this.scena.fuoco.pos;
    const cam = this.scena.camera.position;
    const tel = [f[0] + cam.x, f[1] - cam.z, f[2] + cam.y];
    const dpc = Math.hypot(...tel) / KM_PER_PC;
    const [a, b] = DISSOLVENZA_PC;
    const kAlfa = Math.min(1, Math.max(0, Math.log(dpc / a) / Math.log(b / a)));
    const scelto = selezionato?.startsWith('gruppo:');
    const visibile = kAlfa > 0 || scelto;
    this.gruppo.visible = visibile;
    this.nuvola.material.opacity = 0.55 * Math.max(kAlfa, scelto ? 0.6 : 0);
    for (const l of this.linee) l.material.opacity = 0.45 * Math.max(kAlfa, scelto ? 0.6 : 0);
    const centro = this.scena.modello ? this.scena.modello.posizioneCentro() : [0, 0, 0];
    versoScena(centro[0] - f[0], centro[1] - f[1], centro[2] - f[2], this.nuvola.position);
    for (const l of this.linee) l.position.copy(this.nuvola.position);
    const w = this.scena.contenitore.clientWidth;
    const h = this.scena.contenitore.clientHeight;
    // relative alla Via Lattea, nella realizzazione centrale: una galassia gia' fusa in una
    // che la precede nell'elenco (Via Lattea per prima) non ha piu' contrassegno ne' etichetta
    const k = this.galassie.length;
    const rel = this.galassie.map((_, g) => this._interpolata(this.centrale, (fr) => (fr * k + g) * 3));
    const fusa = (g) => rel.slice(0, g).some((q) => Math.hypot(q[0] - rel[g][0], q[1] - rel[g][1], q[2] - rel[g][2]) < 1);
    for (const [id, sprite] of this.contrassegni) {
      const p = this.posizione(id);
      versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], sprite.position);
      const el = this.etichette.get(id);
      const v = sprite.position.clone();
      const assorbita = fusa(this.galassie.indexOf(id));
      sprite.visible = !assorbita;
      const davanti = visibile && !assorbita && proietta(v, this.scena.camera);
      el.style.display = davanti ? '' : 'none';
      if (davanti) el.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
      el.classList.toggle('selezionata', selezionato === `gruppo:${id}`);
    }
  }
}
