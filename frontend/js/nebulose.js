// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Nebulose della Via Lattea dai cataloghi pubblicati (motore: nebulose.py).
// Due strati:
// - nello spazio: le nebulose con una distanza misurata, alle loro posizioni (parsec, eclittica
//   J2000, origine nel Sole), disegnate con il loro raggio fisico (distanza per raggio angolare);
//   sotto pochi pixel restano un punto;
// - sul cielo: le nebulose senza distanza, solo come direzioni viste dal Sole. Sono disegnate su
//   una sfera centrata nel Sole e molto piu' grande della distanza della telecamera, quindi
//   compaiono nella direzione giusta solo con la telecamera vicina al Sole: lontano si spengono.
// I colori distinguono i tipi e sono convenzionali.
import * as THREE from 'three';
import { KM_PER_PC, proietta } from './campo.js';

export const COLORI_NEBULOSE = {
  emissione: '#ff5d82', riflessione: '#7fa8ff', oscura: '#8a6a4a', planetaria: '#5fe3c0', resto_supernova: '#ffb35c',
  diffusa: '#c99bff',
};
const FORMA = { emissione: 0, riflessione: 0, oscura: 2, planetaria: 1, resto_supernova: 1, diffusa: 0 };   // 0 alone, 1 anello, 2 macchia scura
const CIELO_PC = [0.5, 3];       // distanza della telecamera dal Sole: strato del cielo pieno, poi spento
const MINIMO_PX = 3;

const VERTICI = `
attribute float raggio;
attribute vec3 colore;
attribute float forma;
attribute float acceso;
uniform float scala;
uniform float fattore;
uniform float opacita;
varying vec3 vColore;
varying float vForma;
varying float vAlfa;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_Position = projectionMatrix * mv;
  float s = 2.0 * raggio * fattore * scala / max(-mv.z, 1e-6);
  gl_PointSize = clamp(max(s, ${MINIMO_PX.toFixed(1)}), 1.0, 512.0);
  vColore = colore;
  vForma = forma;
  // le nebulose grandi sullo schermo si attenuano, per non coprire il resto
  vAlfa = acceso * opacita * (s < 24.0 ? 0.9 : clamp(24.0 / s, 0.25, 0.9));
  if (acceso < 0.5) gl_PointSize = 0.0;
}`;

const FRAMMENTI = `
varying vec3 vColore;
varying float vForma;
varying float vAlfa;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float a;
  if (vForma < 0.5) a = exp(-3.0 * d * d);
  else if (vForma < 1.5) a = max(exp(-18.0 * (d - 0.8) * (d - 0.8)), 0.25 * exp(-3.0 * d * d));
  else a = 0.6 * (1.0 - smoothstep(0.6, 1.0, d));
  gl_FragColor = vec4(vColore, a * vAlfa);
}`;

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

export class Nebulose {
  constructor(scena, dati) {
    this.scena = scena;
    this.voci = dati.nebulose;
    this.conti = dati.conti;
    this.fonti = dati.fonti;
    this.filtro = 'tutte';
    this.gruppo = new THREE.Group();
    this.cielo = new THREE.Group();
    scena.scene.add(this.gruppo);
    scena.scene.add(this.cielo);
    this.spazio = this.voci.filter((n) => n.con_distanza);
    this.direzioni = this.voci.filter((n) => !n.con_distanza);
    this.puntiSpazio = this._punti(this.spazio, true);
    this.puntiCielo = this._punti(this.direzioni, false);
    this.gruppo.add(this.puntiSpazio);
    this.cielo.add(this.puntiCielo);
    // etichette: una per nome comune (la regione piu' grande con distanza, se c'e'), piu' quella scelta
    this.etichette = new Map();
    const perNome = new Map();
    for (const n of this.voci) {
      if (!n.comune) continue;
      const prima = perNome.get(n.comune);
      const peso = (x) => (x.con_distanza ? 1e6 : 0) + (x.raggio_arcmin || 0);
      if (!prima || peso(n) > peso(prima)) perNome.set(n.comune, n);
    }
    this.conNome = new Set([...perNome.values()].map((n) => n.i));
    for (const n of this.voci) if (this.conNome.has(n.i)) this._etichetta(n);
    this.scelta = null;     // etichetta temporanea dell'oggetto scelto senza nome comune
  }

  _punti(voci, spazio) {
    const n = voci.length;
    const pos = new Float32Array(n * 3);
    const raggio = new Float32Array(n);
    const colore = new Float32Array(n * 3);
    const forma = new Float32Array(n);
    const acceso = new Float32Array(n).fill(1);
    const v = new THREE.Vector3();
    const c = new THREE.Color();
    voci.forEach((x, k) => {
      const p = x.pos_pc;
      if (spazio) versoScena(p[0] * KM_PER_PC, p[1] * KM_PER_PC, p[2] * KM_PER_PC, v);
      else versoScena(p[0], p[1], p[2], v);         // direzione unitaria
      pos.set([v.x, v.y, v.z], k * 3);
      const ang = x.raggio_arcmin ? Math.tan(x.raggio_arcmin / 60 * Math.PI / 180) : 0;
      raggio[k] = spazio ? (x.raggio_pc ?? 0) * KM_PER_PC : ang;
      c.set(COLORI_NEBULOSE[x.tipo]);
      colore.set([c.r, c.g, c.b], k * 3);
      forma[k] = FORMA[x.tipo];
    });
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    g.setAttribute('raggio', new THREE.BufferAttribute(raggio, 1));
    g.setAttribute('colore', new THREE.BufferAttribute(colore, 3));
    g.setAttribute('forma', new THREE.BufferAttribute(forma, 1));
    g.setAttribute('acceso', new THREE.BufferAttribute(acceso, 1));
    g.computeBoundingSphere();
    const m = new THREE.ShaderMaterial({
      uniforms: { scala: { value: 1 }, fattore: { value: 1 }, opacita: { value: 1 } },
      vertexShader: VERTICI, fragmentShader: FRAMMENTI, transparent: true, depthWrite: false, depthTest: false,
    });
    const p = new THREE.Points(g, m);
    p.frustumCulled = false;
    p.renderOrder = -2;          // prima di tutto il resto: pianeti e stelle restano sopra
    p.userData.voci = voci;
    return p;
  }

  _etichetta(n) {
    const scena = this.scena;
    const el = document.createElement('button');
    el.className = 'etichetta tipo-nebulosa';
    el.innerHTML = `<span class="punto" style="background:${COLORI_NEBULOSE[n.tipo]}"></span><span class="nome"></span>`;
    el.addEventListener('click', (ev) => { ev.stopPropagation(); scena.alSeleziona(`neb:${n.i}`); });
    el.addEventListener('dblclick', (ev) => { ev.stopPropagation(); scena.alCentra(`neb:${n.i}`); });
    scena.livelloEtichette.appendChild(el);
    this.etichette.set(n.i, el);
    return el;
  }

  aggiornaNomi(nomeDi) {
    for (const [i, el] of this.etichette) el.querySelector('.nome').textContent = nomeDi(`neb:${i}`);
    this._nomeDi = nomeDi;
  }

  imposta(filtro) {
    this.filtro = filtro;
    for (const p of [this.puntiSpazio, this.puntiCielo]) {
      const a = p.geometry.getAttribute('acceso');
      p.userData.voci.forEach((x, k) => { a.array[k] = this._visibile(x) ? 1 : 0; });
      a.needsUpdate = true;
    }
  }

  _visibile(x) { return this.filtro === 'tutte' || this.filtro === x.tipo; }

  voce(i) { return this.voci[i]; }

  // posizione (km, eclittica, origine nel Sole); per una nebulosa senza distanza un punto lontano
  // nella sua direzione, a 1 pc, solo per orientare la telecamera
  posizione(i) {
    const n = this.voci[i];
    return n ? n.pos_pc.map((c) => c * KM_PER_PC) : [0, 0, 0];
  }

  _distanzaSolePc() {
    const f = this.scena.fuoco.pos;
    const cam = this.scena.camera.position;
    return Math.hypot(f[0] + cam.x, f[1] - cam.z, f[2] + cam.y) / KM_PER_PC;
  }

  _kCielo() {
    const d = this._distanzaSolePc();
    const [a, b] = CIELO_PC;
    return d <= a ? 1 : d >= b ? 0 : 1 - Math.log(d / a) / Math.log(b / a);
  }

  aggiorna(selezionato) {
    const sc = this.scena;
    const f = sc.fuoco.pos;
    const h = sc.contenitore.clientHeight;
    const w = sc.contenitore.clientWidth;
    const scala = h / (2 * Math.tan(THREE.MathUtils.degToRad(sc.camera.fov / 2)));
    const attivo = this.filtro !== 'nessuna';
    // strato nello spazio: il gruppo sta nel Sole
    versoScena(-f[0], -f[1], -f[2], this.gruppo.position);
    this.gruppo.visible = attivo;
    this.puntiSpazio.material.uniforms.scala.value = scala;
    // strato del cielo: sfera centrata nel Sole, raggio mille volte la distanza della telecamera
    const kCielo = this._kCielo();
    const R = Math.max(1e9, 1000 * this._distanzaSolePc() * KM_PER_PC);
    this.cielo.position.copy(this.gruppo.position);
    this.cielo.scale.setScalar(R);
    this.cielo.visible = attivo && kCielo > 0;
    const u = this.puntiCielo.material.uniforms;
    u.scala.value = scala;
    u.fattore.value = R;
    u.opacita.value = kCielo;
    // etichette
    const scelto = selezionato?.startsWith('neb:') ? Number(selezionato.slice(4)) : null;
    if (scelto !== null && !this.conNome.has(scelto)) {
      if (!this.scelta || this.scelta.i !== scelto) {
        this.scelta?.el.remove();
        if (this.scelta) this.etichette.delete(this.scelta.i);
        const el = this._etichetta(this.voci[scelto]);
        el.querySelector('.nome').textContent = this._nomeDi?.(`neb:${scelto}`) ?? this.voci[scelto].nome;
        this.scelta = { i: scelto, el };
      }
    } else if (this.scelta) {
      this.scelta.el.remove();
      this.etichette.delete(this.scelta.i);
      this.scelta = null;
    }
    const v = new THREE.Vector3();
    for (const [i, el] of this.etichette) {
      const n = this.voci[i];
      const mostrabile = attivo && (this._visibile(n) || i === scelto) && (n.con_distanza || kCielo > 0);
      let davanti = false;
      if (mostrabile) {
        if (n.con_distanza) versoScena(n.pos_pc[0] * KM_PER_PC - f[0], n.pos_pc[1] * KM_PER_PC - f[1], n.pos_pc[2] * KM_PER_PC - f[2], v);
        else { versoScena(n.pos_pc[0], n.pos_pc[1], n.pos_pc[2], v); v.multiplyScalar(R).add(this.cielo.position); }
        davanti = proietta(v, sc.camera);
      }
      el.style.display = davanti ? '' : 'none';
      if (davanti) el.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
      el.classList.toggle('selezionata', i === scelto);
    }
  }

  // la nebulosa sotto il puntatore (nella parte luminosa del disco disegnato), la piu' vicina al centro
  scegli(cx, cy) {
    if (this.filtro === 'nessuna') return null;
    const sc = this.scena;
    const r = sc.renderer.domElement.getBoundingClientRect();
    const w = r.width; const h = r.height;
    const f = sc.fuoco.pos;
    const scala = h / (2 * Math.tan(THREE.MathUtils.degToRad(sc.camera.fov / 2)));
    const kCielo = this._kCielo();
    const R = Math.max(1e9, 1000 * this._distanzaSolePc() * KM_PER_PC);
    const v = new THREE.Vector3();
    let migliore = null;
    for (const n of this.voci) {
      // lo strato del cielo si sceglie solo quando si vede bene
      if (!this._visibile(n) || (!n.con_distanza && kCielo < 0.3)) continue;
      let rpx;
      if (n.con_distanza) {
        versoScena(n.pos_pc[0] * KM_PER_PC - f[0], n.pos_pc[1] * KM_PER_PC - f[1], n.pos_pc[2] * KM_PER_PC - f[2], v);
        const d = v.distanceTo(sc.camera.position);
        rpx = (n.raggio_pc ?? 0) * KM_PER_PC * scala / d;
      } else {
        versoScena(n.pos_pc[0], n.pos_pc[1], n.pos_pc[2], v);
        v.multiplyScalar(R).add(this.cielo.position);
        rpx = (n.raggio_arcmin ? Math.tan(n.raggio_arcmin / 60 * Math.PI / 180) : 0) * scala;
      }
      if (!proietta(v, sc.camera)) continue;
      const x = r.left + (v.x + 1) / 2 * w; const y = r.top + (1 - v.y) / 2 * h;
      const dist = Math.hypot(x - cx, y - cy);
      // solo nella parte luminosa del disco disegnato: la meta' interna (il bordo sfuma), al massimo
      // 24 pixel dal centro, perche' le nebulose grandi si disegnano attenuate; i punti piccoli con
      // un margine di due pixel. Le nebulose grandi si scelgono anche dal nome.
      if (dist > Math.max(MINIMO_PX / 2 + 2, Math.min(rpx / 2, 24))) continue;
      if (!migliore || dist < migliore[1]) migliore = [`neb:${n.i}`, dist];
    }
    return migliore;
  }
}
