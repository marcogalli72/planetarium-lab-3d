// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Buchi neri misurati: Sgr A* e i buchi neri di massa stellare in sistemi binari, alle loro
// posizioni misurate (posizioni in parsec, eclittica J2000, origine nel Sole). Un buco nero non
// emette luce: si disegna un contrassegno con l'etichetta, visibile quando la telecamera e'
// abbastanza lontana dal Sole da inquadrare la scala delle loro distanze.
import * as THREE from 'three';
import { KM_PER_PC, proietta } from './campo.js';

const DISSOLVENZA_PC = [20, 200];   // distanza della telecamera dal Sole: da invisibile a pieno
export const COLORE_BUCO_NERO = '#c58bff';

function versoScena(x, y, z, v) { return v.set(x, z, -y); }

export class BuchiNeri {
  // elenco: messaggio buchi_neri
  constructor(scena, elenco) {
    this.scena = scena;
    this.gruppo = new THREE.Group();
    scena.scene.add(this.gruppo);
    this.voci = elenco.buchi_neri;
    this.perId = new Map(this.voci.map((b) => [b.id, b]));
    this.contrassegni = new Map();
    this.etichette = new Map();
    for (const b of this.voci) {
      const sprite = new THREE.Sprite(new THREE.SpriteMaterial({
        map: scena.texSagoma, color: COLORE_BUCO_NERO, sizeAttenuation: false, depthTest: false, transparent: true,
      }));
      sprite.scale.setScalar(0.026);
      this.gruppo.add(sprite);
      this.contrassegni.set(b.id, sprite);
      const el = document.createElement('button');
      el.className = 'etichetta tipo-buco-nero';
      el.innerHTML = `<span class="punto" style="background:${COLORE_BUCO_NERO}"></span><span class="nome"></span>`;
      el.querySelector('.nome').textContent = b.nome;
      el.addEventListener('click', (ev) => { ev.stopPropagation(); scena.alSeleziona(`bn:${b.id}`); });
      el.addEventListener('dblclick', (ev) => { ev.stopPropagation(); scena.alCentra(`bn:${b.id}`); });
      scena.livelloEtichette.appendChild(el);
      this.etichette.set(b.id, el);
    }
  }

  // posizione (km, eclittica, origine nel Sole)
  posizione(id) {
    const b = this.perId.get(id);
    return b ? b.pos_pc.map((c) => c * KM_PER_PC) : [0, 0, 0];
  }

  aggiorna(selezionato) {
    const f = this.scena.fuoco.pos;
    const cam = this.scena.camera.position;
    const dpc = Math.hypot(f[0] + cam.x, f[1] - cam.z, f[2] + cam.y) / KM_PER_PC;
    const [a, b] = DISSOLVENZA_PC;
    const kAlfa = Math.min(1, Math.max(0, Math.log(dpc / a) / Math.log(b / a)));
    const scelto = selezionato?.startsWith('bn:') ? selezionato.slice(3) : null;
    const w = this.scena.contenitore.clientWidth;
    const h = this.scena.contenitore.clientHeight;
    for (const [id, sprite] of this.contrassegni) {
      const p = this.posizione(id);
      versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], sprite.position);
      const visibile = kAlfa > 0 || id === scelto;
      sprite.visible = visibile;
      sprite.material.opacity = Math.max(kAlfa, id === scelto ? 1 : 0);
      const el = this.etichette.get(id);
      const v = sprite.position.clone();
      const davanti = visibile && proietta(v, this.scena.camera);
      el.style.display = davanti ? '' : 'none';
      if (davanti) el.style.transform = `translate(${(v.x + 1) / 2 * w}px, ${(1 - v.y) / 2 * h}px)`;
      el.classList.toggle('selezionata', id === scelto);
    }
  }
}
