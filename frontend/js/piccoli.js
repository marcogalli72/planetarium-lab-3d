// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Asteroidi e comete conosciuti (elementi orbitali del JPL Solar System Dynamics).
// MODELLO: orbita kepleriana a due corpi intorno al Sole, con gli elementi osculanti della
// tabella; le perturbazioni dei pianeti non si integrano. Si disegnano solo nella vista del
// Sistema Solare: spenti da lontano, nei sistemi extrasolari e fuori dall'intervallo di DE440.
// Orbite quasi chiuse (e < 0,95) calcolate dalla scheda grafica; le altre (comete quasi
// paraboliche e iperboliche) in doppia precisione qui, perche' la singola precisione non basta.
import * as THREE from 'three';
import { proietta } from './campo.js';

const UA_KM = 149597870.7;
const K_GAUSS = 0.01720209895;          // rad/giorno
const COLONNE = 8;                       // q, e, i, nodo, peri, tp (giorni dal riferimento), indice, segni
const E_SCHEDA = 0.95;                   // limite di eccentricita' del calcolo sulla scheda grafica
const DISSOLVENZA_UA = [1500, 6000];     // distanza della telecamera dal Sole
export const COLORI_PICCOLI = { numerato: '#cdbb9c', non_numerato: '#8d95a6', cometa: '#7fe3ff', maggiore: '#ffd27a' };

const VERTICE = /* glsl */ `
  precision highp float;
  attribute vec3 elementi;     // q, e, tp
  attribute vec3 angoli;       // i, nodo, peri
  attribute vec3 colore;
  attribute float numero;
  uniform float t;
  uniform float scelta;        // 1: si disegna il numero del punto invece del colore
  uniform float escluso;       // numero del punto da non disegnare (0: nessuno)
  varying float vNumero;
  uniform float scalaPixel;
  varying vec3 vColore;
  void main() {
    float q = elementi.x;
    float e = elementi.y;
    float a = q / (1.0 - e);
    float n = ${K_GAUSS} * pow(a, -1.5);
    float M = mod(n * (t - elementi.z) + 3.14159265, 6.28318531) - 3.14159265;
    float E = e < 0.8 ? M : (M < 0.0 ? -3.14159265 : 3.14159265);
    for (int k = 0; k < 10; k++) E -= (E - e * sin(E) - M) / (1.0 - e * cos(E));
    float x = a * (cos(E) - e);
    float y = a * sqrt(1.0 - e * e) * sin(E);
    float ci = cos(angoli.x); float si = sin(angoli.x);
    float cn = cos(angoli.y); float sn = sin(angoli.y);
    float cw = cos(angoli.z); float sw = sin(angoli.z);
    vec3 P = vec3(cn * cw - sn * sw * ci, sn * cw + cn * sw * ci, sw * si);
    vec3 Q = vec3(-cn * sw - sn * cw * ci, -sn * sw + cn * cw * ci, cw * si);
    vec3 r = x * P + y * Q;                       // UA, eclittica
    gl_Position = projectionMatrix * modelViewMatrix * vec4(r.x, r.z, -r.y, 1.0);
    gl_PointSize = scelta > 0.5 ? 9.0 : 1.6 * scalaPixel;
    if (abs(numero - escluso) < 0.5) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); gl_PointSize = 0.0; }
    vColore = colore;
    vNumero = numero;
  }`;

// numero del punto (da 1) in tre byte: rosso, verde, blu
const FRAMMENTO_SCELTA = /* glsl */ `
  precision highp float;
  varying float vNumero;
  void main() {
    float n = vNumero;
    gl_FragColor = vec4(mod(n, 256.0), mod(floor(n / 256.0), 256.0), floor(n / 65536.0), 255.0) / 255.0;
  }`;

const FRAMMENTO = /* glsl */ `
  precision highp float;
  uniform float alfa;
  varying vec3 vColore;
  void main() {
    vec2 c = gl_PointCoord - 0.5;
    if (dot(c, c) > 0.25) discard;
    gl_FragColor = vec4(vColore, alfa);
  }`;

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

// posizione eliocentrica (UA, eclittica) a dt giorni dal passaggio al perielio; ogni e
export function kepleriana(q, e, i, nodo, peri, dt) {
  let r; let nu;
  if (Math.abs(e - 1) < 1e-6) {
    const W = 1.5 * K_GAUSS * dt / Math.sqrt(2 * q ** 3);
    const y = Math.cbrt(W + Math.sqrt(W * W + 1));
    const tv = y - 1 / y;
    nu = 2 * Math.atan(tv);
    r = q * (1 + tv * tv);
  } else if (e < 1) {
    const a = q / (1 - e);
    let M = (K_GAUSS / a ** 1.5 * dt) % (2 * Math.PI);
    if (M > Math.PI) M -= 2 * Math.PI;
    if (M < -Math.PI) M += 2 * Math.PI;
    let E = e < 0.8 ? M : Math.sign(M || 1) * Math.PI;
    for (let k = 0; k < 30; k++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
    nu = 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2));
    r = a * (1 - e * Math.cos(E));
  } else {
    const a = q / (e - 1);
    const M = K_GAUSS / a ** 1.5 * dt;
    let F = Math.asinh(M / e);
    for (let k = 0; k < 50; k++) F -= (e * Math.sinh(F) - F - M) / (e * Math.cosh(F) - 1);
    nu = 2 * Math.atan2(Math.sqrt(e + 1) * Math.sinh(F / 2), Math.sqrt(e - 1) * Math.cosh(F / 2));
    r = a * (e * Math.cosh(F) - 1);
  }
  return orientata(r, peri + nu, i, nodo);
}

function orientata(r, u, i, nodo) {
  const cu = Math.cos(u); const su = Math.sin(u);
  const cn = Math.cos(nodo); const sn = Math.sin(nodo);
  return [r * (cn * cu - sn * su * Math.cos(i)), r * (sn * cu + cn * su * Math.cos(i)), r * su * Math.sin(i)];
}

// punti dell'orbita (UA, eclittica): ellisse intera; parabola e iperbole fino a rMax
function puntiOrbita(q, e, i, nodo, peri, rMax = 80) {
  const punti = [];
  if (e < 1) {
    for (let k = 0; k <= 256; k++) {
      const E = (k / 256) * 2 * Math.PI;
      const nu = 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2));
      const r = q * (1 + e) / (1 + e * Math.cos(nu));
      punti.push(orientata(r, peri + nu, i, nodo));
    }
  } else {
    const r1 = Math.max(rMax, 3 * q);
    const nuMax = Math.acos(Math.max(-1, Math.min(1, (q * (1 + e) / r1 - 1) / e)));
    for (let k = 0; k <= 200; k++) {
      const nu = -nuMax + (2 * nuMax * k) / 200;
      punti.push(orientata(q * (1 + e) / (1 + e * Math.cos(nu)), peri + nu, i, nodo));
    }
  }
  return punti;
}

export class PiccoliCorpi {
  // descr: messaggio piccoli_corpi (gruppi, conteggi, maggiori, jd_rif)
  constructor(scena, descr) {
    this.scena = scena;
    this.descr = descr;
    this.jdRif = descr.jd_rif;
    this.inizioComete = descr.conteggi.numerato + descr.conteggi.non_numerato;
    this.titoliMaggiori = new Map(descr.maggiori.map((m) => [m.indice, m.titolo]));
    this.gruppo = new THREE.Group();
    this.gruppo.scale.setScalar(UA_KM);
    scena.scene.add(this.gruppo);
    this.t = 0;
    this.attivo = false;
    this.mostraOrbite = true;
    this.righe = new Float32Array(0);
    this.punti = null;           // e < 0,95, calcolati dalla scheda grafica
    this.lontani = null;         // e >= 0,95, calcolati qui
    this.righeLontane = [];
    this.orbite = null;
    this.etichette = new Map();  // indice -> elemento (asteroidi maggiori)
    this.scelto = null;          // {indice, scheda, linea, contrassegno, etichetta}
    // posizione calcolata altrove (incontro ravvicinato a N corpi): {indice, fn, numero, righe}
    this.esterna = null;
    this.alSeleziona = () => {};
    this.nomeDi = (i) => this.titoliMaggiori.get(i) ?? '';
  }

  _colore(indice, segni) {
    if (segni & 1) return COLORI_PICCOLI.maggiore;
    if (indice >= this.inizioComete) return COLORI_PICCOLI.cometa;
    return indice < this.descr.conteggi.numerato ? COLORI_PICCOLI.numerato : COLORI_PICCOLI.non_numerato;
  }

  _svuota() {
    for (const o of [this.punti, this.lontani, this.orbite]) {
      if (!o) continue;
      this.gruppo.remove(o);
      o.geometry.dispose();
      o.material.dispose();
    }
    this.punti = this.lontani = this.orbite = null;
    for (const el of this.etichette.values()) el.remove();
    this.etichette.clear();
  }

  // righe: Float32Array a COLONNE valori per corpo (binario /api/piccoli_corpi.bin)
  impostaDati(righe) {
    this._svuota();
    this.righe = righe;
    const n = righe.length / COLONNE;
    const vicini = [];
    this.righeLontane = [];
    for (let k = 0; k < n; k++) (righe[k * COLONNE + 1] < E_SCHEDA ? vicini : this.righeLontane).push(k);
    const c = new THREE.Color();

    // corpi su orbite quasi chiuse: posizioni dalla scheda grafica
    const nv = vicini.length;
    const el = new Float32Array(nv * 3);
    const an = new Float32Array(nv * 3);
    const co = new Float32Array(nv * 3);
    const numeri = new Float32Array(nv);
    this.indiciPunti = new Float64Array(nv);
    const tavolozza = {};
    for (const [nome, hex] of Object.entries(COLORI_PICCOLI)) { c.set(hex); tavolozza[nome] = [c.r, c.g, c.b]; }
    for (let j = 0; j < nv; j++) {
      const o = vicini[j] * COLONNE;
      const q = righe[o]; const e = righe[o + 1]; const tp = righe[o + 5];
      el[3 * j] = q; el[3 * j + 1] = e; el[3 * j + 2] = tp;
      an[3 * j] = righe[o + 2]; an[3 * j + 1] = righe[o + 3]; an[3 * j + 2] = righe[o + 4];
      const segni = righe[o + 7]; const ind = righe[o + 6];
      const col = tavolozza[segni & 1 ? 'maggiore' : ind >= this.inizioComete ? 'cometa' : ind < this.descr.conteggi.numerato ? 'numerato' : 'non_numerato'];
      co[3 * j] = col[0]; co[3 * j + 1] = col[1]; co[3 * j + 2] = col[2];
      numeri[j] = j + 1;
      this.indiciPunti[j] = ind;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(vicini.length * 3), 3));
    geo.setAttribute('elementi', new THREE.BufferAttribute(el, 3));
    geo.setAttribute('angoli', new THREE.BufferAttribute(an, 3));
    geo.setAttribute('colore', new THREE.BufferAttribute(co, 3));
    geo.setAttribute('numero', new THREE.BufferAttribute(numeri, 1));
    this.punti = new THREE.Points(geo, new THREE.ShaderMaterial({
      vertexShader: VERTICE, fragmentShader: FRAMMENTO,
      uniforms: { t: { value: this.t }, scalaPixel: { value: this.scena.renderer.getPixelRatio() }, alfa: { value: 0.5 }, scelta: { value: 0 }, escluso: { value: 0 } },
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    }));
    this.punti.frustumCulled = false;
    this.gruppo.add(this.punti);

    // comete quasi paraboliche e iperboliche: doppia precisione
    const g2 = new THREE.BufferGeometry();
    g2.setAttribute('position', new THREE.BufferAttribute(new Float32Array(this.righeLontane.length * 3), 3));
    const c2 = new Float32Array(this.righeLontane.length * 3);
    this.righeLontane.forEach((k, j) => { c.set(this._colore(righe[k * COLONNE + 6], righe[k * COLONNE + 7])); c2.set([c.r, c.g, c.b], 3 * j); });
    g2.setAttribute('color', new THREE.BufferAttribute(c2, 3));
    this.lontani = new THREE.Points(g2, new THREE.PointsMaterial({
      size: 2.4, sizeAttenuation: false, vertexColors: true, transparent: true, opacity: 0.8, depthWrite: false,
    }));
    this.lontani.frustumCulled = false;
    this.gruppo.add(this.lontani);

    // orbite note: asteroidi maggiori e comete principali
    const segmenti = [];
    const colSeg = [];
    this.righeMaggiori = [];
    for (let k = 0; k < n; k++) {
      const o = k * COLONNE;
      const segni = righe[o + 7];
      if (!segni) continue;
      if (segni & 1) this.righeMaggiori.push(k);
      const p = puntiOrbita(righe[o], righe[o + 1], righe[o + 2], righe[o + 3], righe[o + 4]);
      c.set(this._colore(righe[o + 6], segni));
      for (let s = 0; s + 1 < p.length; s++) {
        segmenti.push(p[s][0], p[s][2], -p[s][1], p[s + 1][0], p[s + 1][2], -p[s + 1][1]);
        colSeg.push(c.r, c.g, c.b, c.r, c.g, c.b);
      }
    }
    const g3 = new THREE.BufferGeometry();
    g3.setAttribute('position', new THREE.BufferAttribute(new Float32Array(segmenti), 3));
    g3.setAttribute('color', new THREE.BufferAttribute(new Float32Array(colSeg), 3));
    this.orbite = new THREE.LineSegments(g3, new THREE.LineBasicMaterial({ vertexColors: true, transparent: true, opacity: 0.22, depthWrite: false }));
    this.orbite.frustumCulled = false;
    this.gruppo.add(this.orbite);

    for (const k of this.righeMaggiori) {
      const indice = righe[k * COLONNE + 6];
      const e = document.createElement('button');
      e.className = 'etichetta tipo-piccolo';
      e.innerHTML = `<span class="punto" style="background:${COLORI_PICCOLI.maggiore}"></span><span class="nome"></span>`;
      e.querySelector('.nome').textContent = this.titoliMaggiori.get(indice) ?? '';
      e.addEventListener('click', (ev) => { ev.stopPropagation(); this.scena.alSeleziona(`pc:${indice}`); });
      e.addEventListener('dblclick', (ev) => { ev.stopPropagation(); this.scena.alCentra(`pc:${indice}`); });
      this.scena.livelloEtichette.appendChild(e);
      this.etichette.set(indice, e);
    }
    this._calcolaLontani();
  }

  // jd: istante della scena (TDB); attivo: Sistema Solare aperto e dentro DE440
  impostaTempo(jd, attivo) {
    this.t = jd - this.jdRif;
    this.attivo = attivo;
    if (this.punti) this.punti.material.uniforms.t.value = this.t;
    this._calcolaLontani();
  }

  _riga(k) {
    const o = k * COLONNE;
    return kepleriana(this.righe[o], this.righe[o + 1], this.righe[o + 2], this.righe[o + 3], this.righe[o + 4], this.t - this.righe[o + 5]);
  }

  _calcolaLontani() {
    if (!this.lontani) return;
    const pos = this.lontani.geometry.attributes.position;
    this.righeLontane.forEach((k, j) => { const p = this._riga(k); pos.setXYZ(j, p[0], p[2], -p[1]); });
    pos.needsUpdate = true;
  }

  // corpo scelto (anche fuori dai filtri): contrassegno, etichetta e orbita
  impostaScelto(indice, scheda, titolo) {
    this.togliScelto();
    if (indice === null) return;
    const rad = Math.PI / 180;
    const el = [scheda.q_ua, scheda.e, scheda.i_gradi * rad, scheda.nodo_gradi * rad, scheda.peri_gradi * rad, scheda.tp_rif_giorni];
    const p = puntiOrbita(...el.slice(0, 5), 120);
    const geo = new THREE.BufferGeometry().setFromPoints(p.map((v) => new THREE.Vector3(v[0], v[2], -v[1])));
    const colore = scheda.classe === 'cometa' ? COLORI_PICCOLI.cometa : this.titoliMaggiori.has(indice) ? COLORI_PICCOLI.maggiore : COLORI_PICCOLI.numerato;
    const linea = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: colore, transparent: true, opacity: 0.75 }));
    linea.frustumCulled = false;
    this.gruppo.add(linea);
    const contrassegno = new THREE.Sprite(new THREE.SpriteMaterial({ map: this.scena.texSagoma, color: colore, sizeAttenuation: false, depthTest: false, transparent: true }));
    contrassegno.scale.setScalar(0.03);
    this.gruppo.add(contrassegno);
    const etichetta = document.createElement('button');
    etichetta.className = 'etichetta tipo-piccolo selezionata';
    etichetta.innerHTML = `<span class="punto" style="background:${colore}"></span><span class="nome"></span>`;
    etichetta.querySelector('.nome').textContent = titolo;
    etichetta.addEventListener('dblclick', (ev) => { ev.stopPropagation(); this.scena.alCentra(`pc:${indice}`); });
    this.scena.livelloEtichette.appendChild(etichetta);
    this.scelto = { indice, el, linea, contrassegno, etichetta };
  }

  togliScelto() {
    if (!this.scelto) return;
    const s = this.scelto;
    this.gruppo.remove(s.linea); s.linea.geometry.dispose(); s.linea.material.dispose();
    this.gruppo.remove(s.contrassegno); s.contrassegno.material.dispose();
    s.etichetta.remove();
    this.scelto = null;
  }

  // esperimento Pianeta Nove: orbite del campione (colore per gruppo) e orbita ipotetica del
  // pianeta, tratteggiata e senza contrassegno, perche' il pianeta non e' stato osservato e la
  // sua posizione sull'orbita non e' nota; l'etichetta sta all'afelio
  impostaIpotesi(oggetti, pianeta, colori, titolo) {
    this.togliIpotesi();
    const rad = Math.PI / 180;
    const g = new THREE.Group();
    const traccia = (el, materiale) => {
      const p = puntiOrbita(el.q, el.e, el.i * rad, el.nodo * rad, el.peri * rad);
      const geo = new THREE.BufferGeometry().setFromPoints(p.map((v) => new THREE.Vector3(v[0], v[2], -v[1])));
      const l = new THREE.Line(geo, materiale);
      l.frustumCulled = false;
      g.add(l);
      return l;
    };
    for (const o of oggetti) {
      traccia({ q: o.q_ua, e: o.e, i: o.i_gradi, nodo: o.nodo_gradi, peri: o.peri_gradi },
        new THREE.LineBasicMaterial({ color: colori[o.gruppo], transparent: true, opacity: 0.6, depthWrite: false }));
    }
    const m = pianeta;
    const linea = traccia({ q: m.a_ua * (1 - m.e), e: m.e, i: m.i_gradi, nodo: m.nodo_gradi, peri: m.peri_gradi },
      new THREE.LineDashedMaterial({ color: colori.pianeta, dashSize: 14, gapSize: 9, transparent: true, opacity: 0.95, depthWrite: false }));
    linea.computeLineDistances();
    this.gruppo.add(g);
    const etichetta = document.createElement('button');
    etichetta.className = 'etichetta tipo-piccolo';
    etichetta.innerHTML = `<span class="punto" style="background:${colori.pianeta}"></span><span class="nome"></span>`;
    etichetta.querySelector('.nome').textContent = titolo;
    this.scena.livelloEtichette.appendChild(etichetta);
    const afelio = orientata(m.a_ua * (1 + m.e), m.peri_gradi * rad + Math.PI, m.i_gradi * rad, m.nodo_gradi * rad);
    this.ipotesi = { gruppo: g, etichetta, afelio };
  }

  togliIpotesi() {
    if (!this.ipotesi) return;
    const s = this.ipotesi;
    this.gruppo.remove(s.gruppo);
    for (const l of s.gruppo.children) { l.geometry.dispose(); l.material.dispose(); }
    s.etichetta.remove();
    this.ipotesi = null;
  }

  // indice: corpo la cui posizione viene da fn() (UA eliocentriche, null fuori dalla finestra)
  impostaEsterna(indice, fn) {
    this.esterna = indice === null ? null : { indice, fn, numero: 0, righe: null };
  }

  _posizioneEsterna(indice) {
    return this.esterna && this.esterna.indice === indice ? this.esterna.fn() : null;
  }

  // posizione eliocentrica (UA) del corpo scelto
  _eliocentricaScelto() {
    const pe = this._posizioneEsterna(this.scelto.indice);
    if (pe) return pe;
    const e = this.scelto.el;
    return kepleriana(e[0], e[1], e[2], e[3], e[4], this.t - e[5]);
  }

  // posizione nella scena (km, eclittica, baricentrica) del corpo scelto
  posizione(indice) {
    const sole = this.scena.posizioneDisegno('sole');
    if (!this.scelto || this.scelto.indice !== indice) return sole;
    const p = this._eliocentricaScelto();
    return [0, 1, 2].map((k) => sole[k] + p[k] * UA_KM);
  }

  _visibilita() {
    const f = this.scena.fuoco.pos;
    const cam = this.scena.camera.position;
    const sole = this.scena.posizioneDisegno('sole');
    const dUa = Math.hypot(f[0] + cam.x - sole[0], f[1] - cam.z - sole[1], f[2] + cam.y - sole[2]) / UA_KM;
    const [a, b] = DISSOLVENZA_UA;
    return this.attivo ? Math.min(1, Math.max(0, Math.log(b / dUa) / Math.log(b / a))) : 0;
  }

  aggiorna(selezionato) {
    const k = this._visibilita();
    this.gruppo.visible = k > 0;
    const f = this.scena.fuoco.pos;
    const sole = this.scena.posizioneDisegno('sole');
    versoScena(sole[0] - f[0], sole[1] - f[1], sole[2] - f[2], this.gruppo.position);
    if (this.punti) {
      this.punti.material.uniforms.alfa.value = 0.5 * k;
      // il punto kepleriano del corpo calcolato altrove non si disegna finche' c'e' la posizione esterna
      const es = this.esterna;
      if (es && es.righe !== this.righe) {
        es.righe = this.righe;
        es.numero = this.indiciPunti.indexOf(es.indice) + 1;
      }
      this.punti.material.uniforms.escluso.value = es && es.numero && es.fn() ? es.numero : 0;
    }
    if (this.lontani) this.lontani.material.opacity = 0.8 * k;
    if (this.orbite) { this.orbite.visible = this.mostraOrbite; this.orbite.material.opacity = 0.22 * k; }
    const w = this.scena.contenitore.clientWidth;
    const h = this.scena.contenitore.clientHeight;
    const v = new THREE.Vector3();
    const metti = (el, p, mostra) => {
      versoScena(p[0], p[1], p[2], v).multiplyScalar(UA_KM).add(this.gruppo.position);
      const davanti = mostra && k > 0 && proietta(v, this.scena.camera);
      el.style.display = davanti ? '' : 'none';
      if (davanti) el.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
    };
    for (const kk of this.righeMaggiori ?? []) {
      const indice = this.righe[kk * COLONNE + 6];
      const el = this.etichette.get(indice);
      metti(el, this._riga(kk), !(this.scelto && this.scelto.indice === indice));
      el.classList.toggle('selezionata', selezionato === `pc:${indice}`);
    }
    if (this.scelto) {
      // con la posizione esterna contrassegno ed etichetta li disegna chi la calcola
      const esterna = !!this._posizioneEsterna(this.scelto.indice);
      const p = this._eliocentricaScelto();
      versoScena(p[0], p[1], p[2], this.scelto.contrassegno.position);
      this.scelto.contrassegno.visible = !esterna;
      metti(this.scelto.etichetta, p, !esterna);
    }
    if (this.ipotesi) metti(this.ipotesi.etichetta, this.ipotesi.afelio, true);
  }

  // corpo sotto il puntatore (entro 7 pixel), il piu' vicino; null se nessuno
  scegli(clientX, clientY) {
    if (!this.gruppo.visible || !this.righe.length) return null;
    const r = this.scena.renderer.domElement.getBoundingClientRect();
    const px = clientX - r.left;
    const py = clientY - r.top;
    const cam = this.scena.camera;
    cam.updateMatrixWorld();
    const m = new THREE.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse).elements;
    const g = this.gruppo.position;
    let migliore = null;
    let dMigliore = 7;
    const prova = (ex, ey, ez, indice) => {
      const x = g.x + ex * UA_KM; const y = g.y + ez * UA_KM; const z = g.z - ey * UA_KM;
      const cw = m[3] * x + m[7] * y + m[11] * z + m[15];
      if (cw <= 0) return;
      const sx = ((m[0] * x + m[4] * y + m[8] * z + m[12]) / cw + 1) / 2 * r.width;
      const sy = (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / cw) / 2 * r.height;
      const d = Math.hypot(sx - px, sy - py);
      if (d < dMigliore) { dMigliore = d; migliore = indice; }
    };
    // orbite quasi chiuse: la scheda grafica disegna il numero di ogni punto in un quadrato di
    // LATO pixel intorno al puntatore; vince il punto piu' vicino al centro
    if (this.punti && this.indiciPunti.length) {
      const LATO = 15;
      const ren = this.scena.renderer;
      if (!this.bersaglio) {
        this.bersaglio = new THREE.WebGLRenderTarget(LATO, LATO);
        this.materialeScelta = new THREE.ShaderMaterial({ vertexShader: VERTICE, fragmentShader: FRAMMENTO_SCELTA, uniforms: this.punti.material.uniforms, depthTest: false, depthWrite: false });
        this.scenaScelta = new THREE.Scene();
        this.puntiScelta = new THREE.Points(undefined, this.materialeScelta);
        this.puntiScelta.frustumCulled = false;
        this.puntiScelta.matrixAutoUpdate = false;
        this.scenaScelta.add(this.puntiScelta);
      }
      this.materialeScelta.uniforms = this.punti.material.uniforms;
      this.puntiScelta.geometry = this.punti.geometry;
      this.gruppo.updateMatrixWorld();
      this.puntiScelta.matrix.copy(this.gruppo.matrixWorld);
      this.puntiScelta.matrixWorld.copy(this.gruppo.matrixWorld);
      const pr = ren.getPixelRatio();
      const W = r.width * pr; const H = r.height * pr;
      cam.setViewOffset(W, H, px * pr - LATO / 2, py * pr - LATO / 2, LATO, LATO);
      const prima = ren.getRenderTarget();
      const sfondo = ren.getClearColor(new THREE.Color());
      const alfaSfondo = ren.getClearAlpha();
      this.punti.material.uniforms.scelta.value = 1;
      ren.setRenderTarget(this.bersaglio);
      ren.setClearColor(0x000000, 0);
      ren.clear();
      ren.render(this.scenaScelta, cam);
      const pixel = new Uint8Array(LATO * LATO * 4);
      ren.readRenderTargetPixels(this.bersaglio, 0, 0, LATO, LATO, pixel);
      ren.setRenderTarget(prima);
      ren.setClearColor(sfondo, alfaSfondo);
      this.punti.material.uniforms.scelta.value = 0;
      cam.clearViewOffset();
      for (let y = 0; y < LATO; y++) {
        for (let x = 0; x < LATO; x++) {
          const o = 4 * (y * LATO + x);
          const numero = pixel[o] + 256 * pixel[o + 1] + 65536 * pixel[o + 2];
          if (!numero || numero > this.indiciPunti.length) continue;
          const d = Math.hypot(x - (LATO - 1) / 2, y - (LATO - 1) / 2) / pr;
          if (d < dMigliore) { dMigliore = d; migliore = this.indiciPunti[numero - 1]; }
        }
      }
    }
    // comete quasi paraboliche e iperboliche: posizioni gia' calcolate
    const pos = this.lontani.geometry.attributes.position.array;
    this.righeLontane.forEach((k, j) => prova(pos[3 * j], -pos[3 * j + 2], pos[3 * j + 1], this.righe[k * COLONNE + 6]));
    return migliore === null ? null : [`pc:${migliore}`, dMigliore];
  }

  rimuovi() {
    this._svuota();
    this.togliScelto();
    this.scena.scene.remove(this.gruppo);
  }
}
