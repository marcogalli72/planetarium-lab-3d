// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Esperimento Apophis: traiettoria intorno alla Terra calcolata dal motore a N corpi (REBOUND,
// IAS15, DE440, relativita' e schiacciamento), tre giorni prima e dopo il passaggio del
// 13 aprile 2029. La linea grigia e' il passaggio senza spinta, quella arancione con la spinta
// scelta; il contrassegno si muove con il tempo della scena dentro quella finestra.
import * as THREE from 'three';
import { proietta } from './campo.js';

const UA_KM = 149597870.7;
export const COLORE_APOPHIS = '#ffa64d';

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

function linea(geo, colore, opacita) {
  const punti = new Float32Array(geo.length * 3);
  geo.forEach((p, k) => punti.set([p[0], p[2], -p[1]], 3 * k));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(punti, 3));
  const l = new THREE.Line(g, new THREE.LineBasicMaterial({ color: colore, transparent: true, opacity: opacita, depthWrite: false }));
  l.frustumCulled = false;
  return l;
}

export class IncontroApophis {
  constructor(scena, titolo) {
    this.scena = scena;
    this.gruppo = new THREE.Group();
    scena.scene.add(this.gruppo);
    this.dati = null;
    this.base = null;
    this.jd = 0;
    this.attivo = false;
    this.contrassegno = new THREE.Sprite(new THREE.SpriteMaterial({ map: scena.texSagoma, color: COLORE_APOPHIS, sizeAttenuation: false, depthTest: false, transparent: true }));
    this.contrassegno.scale.setScalar(0.03);
    this.gruppo.add(this.contrassegno);
    this.etichetta = document.createElement('button');
    this.etichetta.className = 'etichetta tipo-piccolo';
    this.etichetta.innerHTML = `<span class="punto" style="background:${COLORE_APOPHIS}"></span><span class="nome"></span>`;
    this.etichetta.querySelector('.nome').textContent = titolo;
    this.etichetta.addEventListener('click', (ev) => { ev.stopPropagation(); if (this.indice !== null) scena.alSeleziona(`pc:${this.indice}`); });
    this.etichetta.addEventListener('dblclick', (ev) => { ev.stopPropagation(); if (this.indice !== null) scena.alCentra(`pc:${this.indice}`); });
    scena.livelloEtichette.appendChild(this.etichetta);
    this.indice = null;
  }

  // d: messaggio apophis (risultato con la spinta scelta, traiettoria senza spinta in base)
  imposta(d, base) {
    for (const o of [...this.gruppo.children]) if (o !== this.contrassegno) { this.gruppo.remove(o); o.geometry.dispose(); o.material.dispose(); }
    this.dati = d.risultato;
    this.indice = d.indice;
    this.base = base;
    this.gruppo.add(linea(base.traiettoria.geocentrica_km, 0x9aa3b5, 0.55));
    if (d.risultato.spinta_mm_s) this.gruppo.add(linea(d.risultato.traiettoria.geocentrica_km, COLORE_APOPHIS, 0.9));
  }

  impostaTempo(jd, attivo) {
    this.jd = jd;
    this.attivo = attivo;
  }

  // posizione geocentrica (km, eclittica) all'istante della scena; null fuori dalla finestra
  geocentrica() {
    if (!this.dati) return null;
    const t = this.dati.traiettoria;
    const x = (this.jd - t.jd_tdb_inizio) / t.passo_giorni;
    const g = t.geocentrica_km;
    if (x < 0 || x > g.length - 1) return null;
    const k = Math.min(Math.floor(x), g.length - 2);
    const f = x - k;
    return [0, 1, 2].map((c) => g[k][c] + (g[k + 1][c] - g[k][c]) * f);
  }

  // posizione eliocentrica (UA) per il catalogo di asteroidi e comete, nella finestra
  eliocentrica() {
    const g = this.attivo ? this.geocentrica() : null;
    if (!g) return null;
    const t = this.scena.posizioneDisegno('terra');
    const s = this.scena.posizioneDisegno('sole');
    return [0, 1, 2].map((c) => (t[c] - s[c] + g[c]) / UA_KM);
  }

  aggiorna() {
    const f = this.scena.fuoco.pos;
    const t = this.scena.posizioneDisegno('terra');
    this.gruppo.visible = this.attivo && !!this.dati;
    versoScena(t[0] - f[0], t[1] - f[1], t[2] - f[2], this.gruppo.position);
    const g = this.gruppo.visible ? this.geocentrica() : null;
    this.contrassegno.visible = !!g;
    const v = new THREE.Vector3();
    let mostra = false;
    if (g) {
      versoScena(g[0], g[1], g[2], this.contrassegno.position);
      v.copy(this.contrassegno.position).add(this.gruppo.position);
      mostra = proietta(v, this.scena.camera);
    }
    this.etichetta.style.display = mostra ? '' : 'none';
    if (mostra) {
      const w = this.scena.contenitore.clientWidth;
      const h = this.scena.contenitore.clientHeight;
      this.etichetta.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
    }
    this.etichetta.classList.toggle('selezionata', this.scena.selezionato === `pc:${this.indice}`);
  }
}
