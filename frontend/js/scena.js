// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Scena 3D. Le posizioni arrivano dal motore in doppia precisione (km, eclittica J2000).
// Origine mobile: ogni fotogramma si sottrae in doppia precisione la posizione del corpo
// osservato, cosi' la scheda grafica (precisione singola) riceve solo numeri piccoli.
// Profondita' logaritmica: copre da pochi km a migliaia di miliardi di km.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CampoStellare, KM_PER_PC, proietta } from './campo.js';

const caricatore = new THREE.TextureLoader();
const PUNTI_SCIA = 1500;

function caricaMappa(file, renderer) {
  const tex = caricatore.load(`img/mappe/${file}`);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return tex;
}

// Anelli nel piano equatoriale del pianeta (piano xz locale), coordinate in raggi equatoriali.
// La mappa degli anelli varia con la distanza dal centro: coordinata u radiale.
function creaAnelli(anelli, rEq, renderer) {
  const interno = anelli.r_interno / rEq;
  const esterno = anelli.r_esterno / rEq;
  const geo = new THREE.RingGeometry(interno, esterno, 256, 1);
  const pos = geo.attributes.position;
  const uv = geo.attributes.uv;
  const v = new THREE.Vector3();
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    uv.setXY(i, (v.length() - interno) / (esterno - interno), 0.5);
  }
  geo.rotateX(-Math.PI / 2);
  const mat = new THREE.MeshStandardMaterial({
    map: caricaMappa(anelli.file, renderer), transparent: true, side: THREE.DoubleSide,
    depthWrite: false, roughness: 1, metalness: 0,
  });
  return new THREE.Mesh(geo, mat);
}

// Eclittica (x, y, z con z verso il polo nord dell'eclittica) -> Three.js (y in alto)
const UA_KM_SCENA = 149597870.7;

function versoScena(x, y, z, v = new THREE.Vector3()) {
  return v.set(x, z, -y);
}

// Cerchio vuoto: sagoma della posizione di riferimento (simulazione senza modifiche)
function texturaSagoma() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d');
  g.strokeStyle = 'rgba(255,255,255,0.95)';
  g.lineWidth = 5;
  g.setLineDash([9, 6]);
  g.beginPath();
  g.arc(32, 32, 26, 0, 2 * Math.PI);
  g.stroke();
  return new THREE.CanvasTexture(c);
}

function texturaAlone() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  const grad = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, 'rgba(255,244,214,0.9)');
  grad.addColorStop(0.25, 'rgba(255,220,150,0.35)');
  grad.addColorStop(1, 'rgba(255,200,120,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

// tasti: con Maiusc premuto le frecce spostano invece di ruotare
const AZIONI_TASTI = {
  Shift: 'maiusc', ArrowLeft: 'sinistra', ArrowRight: 'destra', ArrowUp: 'su', ArrowDown: 'giu',
  '+': 'avvicina', '=': 'avvicina', NumpadAdd: 'avvicina', PageUp: 'avvicina',
  '-': 'allontana', NumpadSubtract: 'allontana', PageDown: 'allontana',
};
const VELOCITA_ROTAZIONE = Math.PI / 2;   // radianti al secondo
const VELOCITA_ZOOM = 1.2;                // logaritmo naturale della distanza al secondo
const VELOCITA_SPOSTA = 0.6;              // altezze dello schermo al secondo
const MARGINE_CORPI = 10;          // pixel: un corpo del Sistema Solare cosi' vicino al clic vince
const SOGLIA_TRASCINA = 8;      // pixel: oltre, il rilascio del tasto non e' un clic

export class Scena {
  constructor(contenitore, livelloEtichette) {
    this.contenitore = contenitore;
    this.livelloEtichette = livelloEtichette;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    contenitore.appendChild(this.renderer.domElement);

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x000000);
    this.camera = new THREE.PerspectiveCamera(45, 1, 1, 1e21);
    this.camera.position.set(0, 6e8, 9e8);
    this.controlli = new OrbitControls(this.camera, this.renderer.domElement);
    this.controlli.enableDamping = true;
    this.controlli.zoomSpeed = 1.6;
    this.controlli.enablePan = false;
    this.controlli.maxDistance = 1e20; // circa 3 Mpc: il Gruppo Locale visto da fuori

    this.luce = new THREE.PointLight(0xffffff, 3, 0, 0);
    this.scene.add(this.luce);
    this.scene.add(new THREE.AmbientLight(0xffffff, 0.06));

    this.corpi = new Map();      // id -> {dati, mesh, etichetta, orbita}
    this.stato = new Map();      // id -> {pos:[x,y,z] km, vel, polo}
    this.fattore = 1;            // ingrandimento dei pianeti (solo disegno)
    this.fuoco = { id: 'sole', pos: [0, 0, 0] };
    this.spostamento = [0, 0, 0]; // scostamento del punto osservato dal corpo, km (eclittica)
    this.transizione = null;
    this.selezionato = null;
    this.misura = null;          // [idA, idB]
    this.scieVisibili = true;
    this.riferimento = null;     // id -> pos km della simulazione di riferimento
    this.texSagoma = texturaSagoma();
    this.zonaVisibile = true;
    this.zona = null;            // zona abitabile: {conservativa_ua, ottimistica_ua}
    this.anelliZona = [0.08, 0.2].map((opacita) => {
      const anello = new THREE.Mesh(new THREE.RingGeometry(1, 2, 256, 1), new THREE.MeshBasicMaterial({
        color: 0x5fd38a, transparent: true, opacity: opacita, side: THREE.DoubleSide, depthWrite: false,
      }));
      anello.rotation.x = -Math.PI / 2; // dal piano XY della geometria al piano dell'eclittica
      anello.visible = false;
      anello.userData.raggi = null;
      this.scene.add(anello);
      return anello;
    });
    this.campo = null;            // campo stellare del vicinato
    this.campiGaia = [];          // livelli di dettaglio delle stelle Gaia DR3 della Galassia
    this.modello = null;          // modello della Galassia (vista da lontano)
    this.gruppo = null;           // Gruppo Locale (realizzazioni Monte Carlo)
    this.piccoli = null;          // asteroidi e comete (elementi orbitali del JPL)
    this.incontro = null;
    this.nebulose = null;         // nebulose dai cataloghi (posizioni in parsec o sole direzioni)
    this.buchiNeri = null;        // buchi neri misurati (posizioni in parsec)         // esperimento Apophis 2029 (traiettoria a N corpi)
    this.idLuce = 'sole';         // stella che illumina la scena
    this.alSeleziona = () => {};
    this.alCentra = () => {};

    const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]);
    this.lineaMisura = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0xffe28a }));
    this.lineaMisura.visible = false;
    this.lineaMisura.frustumCulled = false;
    this.scene.add(this.lineaMisura);

    this.raycaster = new THREE.Raycaster();
    // Clic e trascinamento: un rilascio dopo uno spostamento del puntatore oltre SOGLIA_TRASCINA
    // pixel e' un trascinamento (la vista si e' mossa) e non seleziona nulla.
    this._premuto = null;          // [x, y] alla pressione
    this._trascinato = false;
    const tela = this.renderer.domElement;
    tela.addEventListener('pointerdown', (e) => { this._premuto = [e.clientX, e.clientY]; this._trascinato = false; }, true);
    tela.addEventListener('pointermove', (e) => {
      if (!this._premuto || !e.buttons) return;
      if (Math.hypot(e.clientX - this._premuto[0], e.clientY - this._premuto[1]) > SOGLIA_TRASCINA) this._trascinato = true;
    }, true);
    tela.addEventListener('click', (e) => { if (!this._trascinato) this._clic(e, false); });
    tela.addEventListener('dblclick', (e) => { if (!this._trascinato) this._clic(e, true); });
    // il tasto destro sposta la vista: niente menu del browser sulla scena e sulle sue etichette
    const senzaMenu = (e) => e.preventDefault();
    contenitore.addEventListener('contextmenu', senzaMenu);
    livelloEtichette?.addEventListener('contextmenu', senzaMenu);
    // Spostamento laterale tenendo premuti entrambi i tasti del mouse (o il destro da solo).
    // Il browser segnala il secondo tasto come pointermove con buttons = 3.
    this.renderer.domElement.addEventListener('pointermove', (e) => this._sposta(e));
    window.addEventListener('pointerup', () => { this.controlli.enabled = true; });
    // il clic sulla scena seleziona solo se la funzione lo consente (pulsante «solo navigazione»)
    this.selezioneAttiva = () => true;
    // Tastiera: frecce per ruotare, Maiusc piu' frecce per spostarsi, + e - (o Pag su e Pag giu')
    // per avvicinarsi e allontanarsi. Il moto continua finche' il tasto resta premuto.
    this.tastieraAttiva = () => true;
    this.tasti = new Set();
    this._ultimoTasto = performance.now();
    window.addEventListener('keydown', (e) => {
      const azione = AZIONI_TASTI[e.key] ?? AZIONI_TASTI[e.code];
      if (!azione || e.ctrlKey || e.altKey || e.metaKey || !this.tastieraAttiva()) return;
      if (azione !== 'maiusc') e.preventDefault();
      this.tasti.add(azione);
    });
    window.addEventListener('keyup', (e) => {
      const azione = AZIONI_TASTI[e.key] ?? AZIONI_TASTI[e.code];
      if (azione) this.tasti.delete(azione);
    });
    window.addEventListener('blur', () => this.tasti.clear());
    new ResizeObserver(() => this._ridimensiona()).observe(contenitore);
    this._ridimensiona();
    this.renderer.setAnimationLoop(() => this._fotogramma());
  }

  creaCorpi(catalogo, nomeDi) {
    for (const c of catalogo) {
      const colore = new THREE.Color(c.colore);
      const mappa = c.mappa ? caricaMappa(c.mappa.file, this.renderer) : null;
      const materiale = c.tipo === 'stella'
        ? new THREE.MeshBasicMaterial({ color: mappa ? 0xffffff : colore, map: mappa })
        : new THREE.MeshStandardMaterial({ color: mappa ? 0xffffff : colore, map: mappa, roughness: 0.95, metalness: 0 });
      const mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 128, 64), materiale);
      mesh.userData.id = c.id;
      if (c.mappa?.anelli) mesh.add(creaAnelli(c.mappa.anelli, c.r_eq, this.renderer));
      this.scene.add(mesh);
      if (c.tipo === 'stella') {
        const alone = new THREE.Sprite(new THREE.SpriteMaterial({
          map: texturaAlone(), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true,
        }));
        alone.scale.setScalar(6); // coordinate locali della sfera di raggio 1: alone di 3 raggi
        mesh.add(alone);
      }
      const etichetta = document.createElement('button');
      etichetta.className = `etichetta tipo-${c.tipo}`;
      etichetta.innerHTML = `<span class="punto" style="background:${c.colore}"></span><span class="nome"></span>`;
      etichetta.addEventListener('click', (e) => { e.stopPropagation(); this.alSeleziona(c.id); });
      etichetta.addEventListener('dblclick', (e) => { e.stopPropagation(); this.alCentra(c.id); });
      this.livelloEtichette.appendChild(etichetta);
      // Scia: posizioni passate relative al corpo padre (Sole per i pianeti), in un
      // buffer circolare; si disegna centrata sulla posizione attuale del padre.
      let scia = null;
      if (c.padre) {
        const geo = new THREE.BufferGeometry();
        geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(PUNTI_SCIA * 3), 3));
        geo.setDrawRange(0, 0);
        scia = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: new THREE.Color(c.colore), transparent: true, opacity: 0.85 }));
        scia.frustumCulled = false;
        scia.userData = { n: 0, ultimo: null };
        this.scene.add(scia);
      }
      mesh.visible = false;
      // sagoma del riferimento: dimensione fissa sullo schermo
      const sagoma = new THREE.Sprite(new THREE.SpriteMaterial({
        map: this.texSagoma, color: new THREE.Color(c.colore), sizeAttenuation: false, depthTest: false, transparent: true,
      }));
      sagoma.scale.setScalar(0.035);
      sagoma.visible = false;
      this.scene.add(sagoma);
      this.corpi.set(c.id, { dati: c, mesh, etichetta, orbita: null, scia, sagoma, presente: false, raggio: c.r_eq, modificato: false });
    }
    this.aggiornaNomi(nomeDi);
  }

  creaCampo(dati, colori, opz) {
    this.campo = new CampoStellare(this, dati, colori, opz);
    return this.campo;
  }

  aggiungiCampoGaia(dati, colori, opz) {
    const c = new CampoStellare(this, dati, colori, { prefisso: 'gaia', etichette: 1, ...opz });
    this.campiGaia.push(c);
    return c;
  }

  // campo che contiene la stella dell'identificativo e suo indice locale
  campoDi(id) {
    for (const c of [this.campo, ...this.campiGaia]) {
      const i = c?.indiceDa(id);
      if (i !== null && i !== undefined) return [c, i];
    }
    return [null, null];
  }

  // tempo dall'epoca 2016,0 (anni) per stelle e Galassia; spente: stelle misurate nascoste
  impostaTempoGalattico(dtAnni, spente) {
    for (const c of [this.campo, ...this.campiGaia]) c?.impostaTempo(dtAnni, spente);
    this.modello?.impostaTempo(dtAnni);
    this.gruppo?.impostaTempo(dtAnni);
  }

  // toglie i corpi scelti (i sistemi esterni chiusi)
  rimuoviCorpi(scelta) {
    for (const [id, c] of [...this.corpi]) {
      if (!scelta(id, c)) continue;
      for (const o of [c.mesh, c.scia, c.sagoma, c.orbita]) {
        if (!o) continue;
        this.scene.remove(o);
        o.geometry?.dispose();
      }
      c.etichetta.remove();
      this.corpi.delete(id);
      this.stato.delete(id);
    }
  }

  aggiornaNomi(nomeDi) {
    for (const [id, c] of this.corpi) c.etichetta.querySelector('.nome').textContent = nomeDi(id);
  }

  // registraScia: true durante la simulazione dal vivo
  impostaStato(stato, registraScia = false) {
    const presenti = new Set(stato.corpi.map((s) => s.id));
    for (const [id, c] of this.corpi) {
      c.presente = presenti.has(id);
      c.mesh.visible = c.presente;
      if (c.scia) c.scia.visible = c.presente && this.scieVisibili;
    }
    for (const s of stato.corpi) {
      this.stato.set(s.id, { pos: s.pos_km, vel: s.vel_km_s, polo: s.polo_versore });
      const cc = this.corpi.get(s.id);
      if (!cc) continue;
      cc.raggio = s.raggio_km ?? cc.dati.r_eq;
      cc.modificato = !!s.modificato;
      // le orbite DE440 non descrivono un corpo modificato: si nascondono
      if (cc.orbita) cc.orbita.visible = !cc.modificato;
      // Orientamento IAU: asse x locale = meridiano zero, y locale = polo nord,
      // z locale = longitudine 90 ovest. Con questa terna la mappa equirettangolare
      // (longitudine 0 al centro) cade nella posizione geografica corretta.
      const c = this.corpi.get(s.id);
      const { x, y, z } = s.assi;
      const ex = versoScena(...x);
      const ey = versoScena(...z);
      const ez = versoScena(...y).negate();
      c.mesh.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(ex, ey, ez));
    }
    this.riferimento = stato.riferimento ? new Map(stato.riferimento.map((r) => [r.id, r.pos_km])) : null;
    for (const [id, c] of this.corpi) c.sagoma.visible = !!this.riferimento?.has(id) && c.presente;
    if (registraScia) this._registraScie();
    this._aggiornaScale();
  }

  _registraScie() {
    for (const [id, c] of this.corpi) {
      if (!c.scia || !c.presente) continue;
      const p = this.stato.get(id).pos;
      const q = this.stato.get(c.dati.padre)?.pos;
      if (!q) continue;
      const rel = [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
      const u = c.scia.userData;
      // si registra un punto solo se lo spostamento e' visibile (0,2% della distanza dal padre)
      if (u.ultimo) {
        const d = Math.hypot(rel[0] - u.ultimo[0], rel[1] - u.ultimo[1], rel[2] - u.ultimo[2]);
        if (d < 0.002 * Math.hypot(...rel)) continue;
      }
      u.ultimo = rel;
      const attr = c.scia.geometry.attributes.position;
      const v = versoScena(...rel);
      if (u.n < PUNTI_SCIA) {
        attr.setXYZ(u.n, v.x, v.y, v.z);
        u.n += 1;
      } else {
        attr.array.copyWithin(0, 3); // scorre di un punto: il piu' vecchio esce
        attr.setXYZ(PUNTI_SCIA - 1, v.x, v.y, v.z);
      }
      c.scia.geometry.setDrawRange(0, u.n);
      attr.needsUpdate = true;
    }
  }

  azzeraScie() {
    for (const [, c] of this.corpi) {
      if (!c.scia) continue;
      c.scia.userData.n = 0;
      c.scia.userData.ultimo = null;
      c.scia.geometry.setDrawRange(0, 0);
    }
  }

  // Stella in evoluzione: colore del corpo nero e zona abitabile (null fuori dalla simulazione)
  impostaStella(stella) {
    const c = this.corpi.get('sole');
    if (!c) return;
    const colore = new THREE.Color(stella?.colore ?? '#ffffff');
    if (c.mesh.material.map) c.mesh.material.color.copy(colore);
    for (const figlio of c.mesh.children) if (figlio.isSprite) figlio.material.color.copy(colore);
    this.luce.color.copy(colore);
    this.zona = stella?.zona_abitabile ?? null;
    const coppie = this.zona ? [this.zona.ottimistica_ua, this.zona.conservativa_ua] : [null, null];
    this.anelliZona.forEach((anello, i) => {
      const r = coppie[i];
      if (r && JSON.stringify(r) !== JSON.stringify(anello.userData.raggi)) {
        anello.geometry.dispose();
        anello.geometry = new THREE.RingGeometry(r[0] * UA_KM_SCENA, r[1] * UA_KM_SCENA, 256, 1);
        anello.userData.raggi = r;
      }
      anello.visible = !!r && this.zonaVisibile && c.presente;
    });
  }

  mostraZona(attiva) {
    this.zonaVisibile = attiva;
    const presente = this.corpi.get('sole')?.presente;
    for (const anello of this.anelliZona) anello.visible = attiva && !!this.zona && !!presente;
  }

  mostraScie(attive) {
    this.scieVisibili = attive;
    for (const [, c] of this.corpi) if (c.scia) c.scia.visible = attive && c.presente;
  }

  impostaOrbite(orbite) {
    for (const o of orbite.orbite) {
      const c = this.corpi.get(o.id);
      if (c.orbita) { this.scene.remove(c.orbita); c.orbita.geometry.dispose(); }
      const punti = o.punti_km.map(([x, y, z]) => versoScena(x, y, z));
      const geo = new THREE.BufferGeometry().setFromPoints(punti);
      const linea = new THREE.Line(geo, new THREE.LineBasicMaterial({
        color: new THREE.Color(c.dati.colore), transparent: true, opacity: 0.45,
      }));
      linea.frustumCulled = false;
      linea.userData.padre = o.padre;
      this.scene.add(linea);
      c.orbita = linea;
    }
    this._aggiornaScale();
  }

  impostaFattore(f) {
    this.fattore = f;
    this._aggiornaScale();
    this.controlli.minDistance = this.raggioDisegnato(this.fuoco.id) * 1.15;
  }

  raggioDisegnato(id) {
    const c = this.corpi.get(id);
    if (!c) return 695700; // stella del catalogo: raggio non misurato, quello del Sole
    return c.raggio * (c.dati.tipo === 'stella' ? 1 : this.fattore);
  }

  _aggiornaScale() {
    for (const [id, c] of this.corpi) {
      const r = this.raggioDisegnato(id);
      c.mesh.scale.set(r, r * ((c.dati.r_pol ?? c.dati.r_eq) / c.dati.r_eq), r);
      c.etichetta.classList.toggle('modificato', c.modificato);
      // Con i pianeti ingranditi, anche la distanza dei satelliti dal pianeta si ingrandisce
      // dello stesso fattore, altrimenti la Luna finirebbe dentro la Terra.
      if (c.orbita) c.orbita.scale.setScalar(c.dati.tipo === 'satellite' ? this.fattore : 1);
      if (c.scia) c.scia.scale.setScalar(c.dati.tipo === 'satellite' ? this.fattore : 1);
    }
  }

  // Posizione di disegno (km, doppia precisione). Uguale a quella vera, salvo i satelliti
  // quando i pianeti sono ingranditi.
  posizioneDisegno(id) {
    if (id === 'galassia:centro') return this.modello ? this.modello.posizioneCentro() : [0, 0, 0];
    if (id.startsWith('gruppo:')) return this.gruppo ? this.gruppo.posizione(id.slice(7)) : [0, 0, 0];
    if (id.startsWith('pc:')) return this.piccoli ? this.piccoli.posizione(Number(id.slice(3))) : [0, 0, 0];
    if (id.startsWith('bn:')) return this.buchiNeri ? this.buchiNeri.posizione(id.slice(3)) : [0, 0, 0];
    if (id.startsWith('neb:')) {
      // una nebulosa senza distanza si guarda dal Sole, nella sua direzione
      const n = this.nebulose?.voce(Number(id.slice(4)));
      return n?.con_distanza ? this.nebulose.posizione(n.i) : [0, 0, 0];
    }
    if (id.startsWith('stella:') || id.startsWith('gaia:')) {
      const [c, i] = this.campoDi(id);
      return c ? c.posizione(i) : [0, 0, 0];
    }
    const s = this.stato.get(id);
    const c = this.corpi.get(id);
    if (!s) return [0, 0, 0];
    if (c.dati.tipo !== 'satellite' || this.fattore === 1) return s.pos;
    const p = this.stato.get(c.dati.padre).pos;
    return [0, 1, 2].map((i) => p[i] + (s.pos[i] - p[i]) * this.fattore);
  }

  _posizioneRiferimento(id) {
    const s = this.riferimento.get(id);
    const c = this.corpi.get(id);
    const p = this.riferimento.get(c.dati.padre);
    if (c.dati.tipo !== 'satellite' || this.fattore === 1 || !p) return s;
    return [0, 1, 2].map((i) => p[i] + (s[i] - p[i]) * this.fattore);
  }

  centra(id, animato = true, distanza = null) {
    const da = [...this.fuoco.pos];
    const distanzaIniziale = this.camera.position.length();
    const r = this.raggioDisegnato(id);
    // una stella del catalogo si guarda da circa 20 UA, dove i suoi pianeti sarebbero visibili
    const neb = id.startsWith('neb:') ? this.nebulose?.voce(Number(id.slice(4))) : null;
    const distanzaFinale = distanza ?? (id === 'galassia:centro' ? 1e17 : id.startsWith('gruppo:') ? 3e18 : id.startsWith('pc:') ? 1.5e8 : id.startsWith('bn:') ? 3e14
      : neb ? (neb.con_distanza ? Math.max((neb.raggio_pc ?? 0) * KM_PER_PC * 8, 3e13) : 5e9)
      : id.startsWith('stella:') || id.startsWith('gaia:') ? 3e9 : Math.max(r * 6, 2e4));
    if (neb && !neb.con_distanza) {
      // dal lato opposto del Sole rispetto alla nebulosa, cosi' la sua direzione e' davanti alla telecamera
      const d = new THREE.Vector3();
      versoScena(neb.pos_pc[0], neb.pos_pc[1], neb.pos_pc[2], d);
      this.camera.position.copy(d.multiplyScalar(-Math.max(this.camera.position.length(), 1)));
    }
    this.fuoco.id = id;
    this.spostamento = [0, 0, 0];
    this.controlli.minDistance = r * 1.15;
    if (!animato) {
      this.fuoco.pos = this.posizioneDisegno(id);
      this.camera.position.setLength(distanzaFinale);
      return;
    }
    this.transizione = { da, inizio: performance.now(), durata: 1400, distanzaIniziale, distanzaFinale };
  }

  impostaMisura(coppia) {
    this.misura = coppia;
    this.lineaMisura.visible = !!coppia;
  }

  _sposta(e) {
    if (e.buttons !== 3 && e.buttons !== 2) return;
    this.controlli.enabled = false; // niente rotazione mentre ci si sposta
    this._spostaPixel(e.movementX, e.movementY);
  }

  // movimento da tastiera, un passo per fotogramma
  _tastiera() {
    const ora = performance.now();
    const dt = Math.min(0.1, (ora - this._ultimoTasto) / 1000);
    this._ultimoTasto = ora;
    if (!this.tasti.size || this.transizione) return;
    const t = this.tasti;
    const dx = (t.has('destra') ? 1 : 0) - (t.has('sinistra') ? 1 : 0);
    const dy = (t.has('giu') ? 1 : 0) - (t.has('su') ? 1 : 0);
    const maiusc = t.has('maiusc');
    if ((dx || dy) && maiusc) {
      const h = this.contenitore.clientHeight || 1;
      this._spostaPixel(-dx * VELOCITA_SPOSTA * h * dt, -dy * VELOCITA_SPOSTA * h * dt);
    } else if (dx || dy) {
      // rotazione intorno al punto osservato, come il trascinamento con il tasto sinistro
      const s = new THREE.Spherical().setFromVector3(this.camera.position);
      s.theta += dx * VELOCITA_ROTAZIONE * dt;
      s.phi = Math.min(Math.PI - 1e-3, Math.max(1e-3, s.phi + dy * VELOCITA_ROTAZIONE * dt));
      this.camera.position.setFromSpherical(s);
    }
    const dz = (t.has('allontana') ? 1 : 0) - (t.has('avvicina') ? 1 : 0);
    if (dz) {
      const c = this.controlli;
      const d = this.camera.position.length() * Math.exp(dz * VELOCITA_ZOOM * dt);
      this.camera.position.setLength(Math.min(c.maxDistance, Math.max(c.minDistance, d)));
    }
  }

  _spostaPixel(mx, my) {
    if (this.transizione) return;
    const h = this.contenitore.clientHeight || 1;
    const distanza = this.camera.position.length();
    const kmPerPixel = 2 * distanza * Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2)) / h;
    const destra = new THREE.Vector3(1, 0, 0).applyQuaternion(this.camera.quaternion);
    const su = new THREE.Vector3(0, 1, 0).applyQuaternion(this.camera.quaternion);
    const d = destra.multiplyScalar(-mx * kmPerPixel).add(su.multiplyScalar(my * kmPerPixel));
    // da coordinate della scena (y in alto) a eclittica (z in alto)
    this.spostamento[0] += d.x;
    this.spostamento[1] += -d.z;
    this.spostamento[2] += d.y;
  }

  _clic(e, doppio) {
    if (!this.selezioneAttiva()) return;
    const r =this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.raycaster.setFromCamera(ndc, this.camera);
    const colpiti = this.raycaster.intersectObjects([...this.corpi.values()].filter((c) => c.presente).map((c) => c.mesh), false);
    let id = colpiti.length ? colpiti[0].object.userData.id : null;
    // un corpo del Sistema Solare entro MARGINE_CORPI pixel prevale sullo sfondo (nebulose, stelle)
    if (!id) {
      const v = new THREE.Vector3();
      let migliore = MARGINE_CORPI;
      for (const [cid, c] of this.corpi) {
        if (!c.presente || c.etichetta.style.display === 'none') continue;   // solo i corpi con il nome a schermo
        v.copy(c.mesh.position).project(this.camera);
        if (v.z <= -1 || v.z >= 1) continue;
        const d = Math.hypot(r.left + (v.x + 1) / 2 * r.width - e.clientX, r.top + (1 - v.y) / 2 * r.height - e.clientY);
        if (d <= migliore) { migliore = d; id = cid; }
      }
    }
    // nella vista del Sistema Solare un asteroide o una cometa sotto il puntatore prevale
    if (!id) id = this.piccoli?.scegli(e.clientX, e.clientY)?.[0] ?? null;
    // una nebulosa prevale sulle stelle solo se il puntatore e' quasi sul suo centro
    const neb = id ? null : this.nebulose?.scegli(e.clientX, e.clientY);
    if (!id && neb && neb[1] <= 5) id = neb[0];
    if (!id) {
      // fra i campi stellari, la stella piu' brillante sotto il puntatore
      let migliore = null;
      for (const c of [this.campo, ...this.campiGaia]) {
        const r = c?.scegli(e.clientX, e.clientY);
        if (r && (!migliore || r[1] < migliore[1])) migliore = r;
      }
      id = migliore?.[0] ?? null;
    }
    if (!id && neb) id = neb[0];
    if (!id) return;
    if (doppio) this.alCentra(id); else this.alSeleziona(id);
  }

  _ridimensiona() {
    const w = this.contenitore.clientWidth;
    const h = this.contenitore.clientHeight;
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / Math.max(h, 1);
    this.camera.updateProjectionMatrix();
  }

  _fotogramma() {
    if (this.transizione) {
      const tr = this.transizione;
      const k = Math.min(1, (performance.now() - tr.inizio) / tr.durata);
      const e = k < 0.5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2;
      const verso = this.posizioneDisegno(this.fuoco.id);
      this.fuoco.pos = [0, 1, 2].map((i) => tr.da[i] + (verso[i] - tr.da[i]) * e);
      // distanza interpolata in scala logaritmica: il volo attraversa ordini di grandezza
      const d = Math.exp(Math.log(tr.distanzaIniziale) + (Math.log(tr.distanzaFinale) - Math.log(tr.distanzaIniziale)) * e);
      this.camera.position.setLength(d);
      if (k >= 1) this.transizione = null;
    } else {
      const p = this.posizioneDisegno(this.fuoco.id);
      this.fuoco.pos = [0, 1, 2].map((i) => p[i] + this.spostamento[i]);
    }
    const f = this.fuoco.pos;
    const v = new THREE.Vector3();
    for (const [id, c] of this.corpi) {
      const p = this.posizioneDisegno(id);
      versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], c.mesh.position);
      if (c.orbita) {
        const pp = this.posizioneDisegno(c.orbita.userData.padre);
        versoScena(pp[0] - f[0], pp[1] - f[1], pp[2] - f[2], c.orbita.position);
      }
      if (c.scia && c.scia.visible) {
        const pp = this.posizioneDisegno(c.dati.padre);
        versoScena(pp[0] - f[0], pp[1] - f[1], pp[2] - f[2], c.scia.position);
      }
      if (c.sagoma.visible) {
        const p = this._posizioneRiferimento(id);
        versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], c.sagoma.position);
      }
      if (id === this.idLuce) {
        this.luce.position.copy(c.mesh.position);
        for (const anello of this.anelliZona) anello.position.copy(c.mesh.position);
      }
    }
    if (this.misura) {
      const pos = this.lineaMisura.geometry.attributes.position;
      this.misura.forEach((id, i) => {
        const p = this.posizioneDisegno(id);
        versoScena(p[0] - f[0], p[1] - f[1], p[2] - f[2], v);
        pos.setXYZ(i, v.x, v.y, v.z);
      });
      pos.needsUpdate = true;
    }
    this.campo?.aggiorna(this.selezionato, !!this.transizione);
    for (const c of this.campiGaia) c.aggiorna(this.selezionato, !!this.transizione);
    this.modello?.aggiorna(this.selezionato);
    this.gruppo?.aggiorna(this.selezionato);
    if (this.piccoli) {
      // orbita e contrassegno del corpo scelto solo finche' resta selezionato
      if (this.piccoli.scelto && this.selezionato !== `pc:${this.piccoli.scelto.indice}` && this.fuoco.id !== `pc:${this.piccoli.scelto.indice}`) this.piccoli.togliScelto();
      this.piccoli.aggiorna(this.selezionato);
    }
    this.incontro?.aggiorna();
    this.buchiNeri?.aggiorna(this.selezionato);
    this.nebulose?.aggiorna(this.selezionato);
    this._tastiera();
    this.controlli.update();
    this.renderer.render(this.scene, this.camera);
    this._posizionaEtichette();
    this._diradaEtichette();
  }

  // Diradamento dei nomi: un nome resta scritto solo se non copre il punto ne' il nome di un oggetto
  // con piu' priorita' (selezionato o in misura, poi l'ordine di creazione: prima i corpi del
  // Sistema Solare). Dell'etichetta coperta si nasconde solo il nome: il punto resta visibile e
  // cliccabile, e il nome riappare avvicinandosi.
  _diradaEtichette() {
    const LATO = 80;
    const celle = new Map();
    const inserisci = (r) => {
      for (let cx = Math.floor(r.x0 / LATO); cx <= Math.floor(r.x1 / LATO); cx++) {
        for (let cy = Math.floor(r.y0 / LATO); cy <= Math.floor(r.y1 / LATO); cy++) {
          const k = `${cx},${cy}`;
          if (!celle.has(k)) celle.set(k, []);
          celle.get(k).push(r);
        }
      }
    };
    const copre = (r) => {
      for (let cx = Math.floor(r.x0 / LATO); cx <= Math.floor(r.x1 / LATO); cx++) {
        for (let cy = Math.floor(r.y0 / LATO); cy <= Math.floor(r.y1 / LATO); cy++) {
          for (const o of celle.get(`${cx},${cy}`) ?? []) {
            if (o.el !== r.el && r.x0 < o.x1 && o.x0 < r.x1 && r.y0 < o.y1 && o.y0 < r.y1) return true;
          }
        }
      }
      return false;
    };
    const voci = [];
    for (const el of this.livelloEtichette.children) {
      if (el.style.display === 'none' || el.hidden) continue;
      const m = /translate\(([-\d.e+]+)px,\s*([-\d.e+]+)px\)/.exec(el.style.transform);
      if (!m) { el.classList.remove('diradata'); continue; }
      const testo = el.textContent;
      if (el._testo !== testo || !el._misure) {
        // geometria letta una volta sola (e di nuovo se cambia il testo), relativa alla traslazione
        const r = el.getBoundingClientRect();
        const p = el.querySelector('.punto')?.getBoundingClientRect();
        const n = el.querySelector('.nome')?.getBoundingClientRect();
        if (!r.width || !p || !n) continue;
        el._testo = testo;
        el._misure = { px0: p.left - r.left, py0: p.top - r.top, px1: p.right - r.left, py1: p.bottom - r.top,
          nx0: n.left - r.left, ny0: n.top - r.top, nx1: n.right - r.left, ny1: n.bottom - r.top,
          ox: r.left - Number(m[1]), oy: r.top - Number(m[2]) };
      }
      const g = el._misure; const x = Number(m[1]) + g.ox; const y = Number(m[2]) + g.oy;
      const fissa = el.classList.contains('selezionata') || el.classList.contains('in-misura');
      // margine di 3 px: in scena il marcatore 3D (alone, cerchio tratteggiato) e' piu' largo del punto
      const punto = { el, x0: x + g.px0 - 3, y0: y + g.py0 - 3, x1: x + g.px1 + 3, y1: y + g.py1 + 3 };
      voci.push({ el, fissa, punto, x0: x + g.nx0, y0: y + g.ny0 + 1, x1: x + g.nx1, y1: y + g.ny1 - 1 });
    }
    voci.sort((a, b) => b.fissa - a.fissa);   // sort stabile: a parita' resta l'ordine di creazione
    // in ordine di priorita': il nome cede solo ai punti e ai nomi gia' posati, cioe' piu' importanti;
    // se e' il punto di un oggetto minore a cadere sul nome di uno maggiore (un asteroide sul nome del
    // Sole) a questa distanza si nasconde l'intera etichetta minore
    const nomi = new Set();
    const copreNome = (r) => {
      for (let cx = Math.floor(r.x0 / LATO); cx <= Math.floor(r.x1 / LATO); cx++) {
        for (let cy = Math.floor(r.y0 / LATO); cy <= Math.floor(r.y1 / LATO); cy++) {
          for (const o of celle.get(`${cx},${cy}`) ?? []) {
            if (nomi.has(o) && r.x0 < o.x1 && o.x0 < r.x1 && r.y0 < o.y1 && o.y0 < r.y1) return true;
          }
        }
      }
      return false;
    };
    for (const v of voci) {
      const sparita = !v.fissa && copreNome(v.punto);
      const coperta = sparita || (!v.fissa && copre(v));
      v.el.classList.toggle('sparita', sparita);
      v.el.classList.toggle('diradata', coperta);
      if (sparita) continue;
      inserisci(v.punto);
      if (!coperta) { inserisci(v); nomi.add(v); }
    }
  }

  _posizionaEtichette() {
    const w = this.contenitore.clientWidth;
    const h = this.contenitore.clientHeight;
    const schermo = new Map();
    const v = new THREE.Vector3();
    for (const [id, c] of this.corpi) {
      // davanti o dietro dalla profondita' nello spazio della telecamera: la z proiettata, con il
      // piano lontano a 1e21 km, vista dalla Galassia vale 1 - 2e-18 e oscilla fra 1 e appena
      // meno di 1 per arrotondamento, e il Sole lampeggiava
      const davanti = proietta(v.copy(c.mesh.position), this.camera);
      const x = (v.x + 1) / 2 * w;
      const y = (1 - v.y) / 2 * h;
      schermo.set(id, { x, y, davanti });
    }
    for (const [id, c] of this.corpi) {
      const s = schermo.get(id);
      let visibile = s.davanti && c.presente;
      // un corpo troppo vicino al suo padre sullo schermo (un satellite al pianeta, un pianeta
      // al Sole visto da lontano) nasconde l'etichetta
      if (visibile && c.dati.padre && this.fuoco.id !== id) {
        const p = schermo.get(c.dati.padre);
        if (p && Math.hypot(s.x - p.x, s.y - p.y) < 16) visibile = false;
      }
      c.etichetta.style.display = visibile ? '' : 'none';
      if (visibile) c.etichetta.style.transform = `translate(${s.x}px, ${s.y}px)`;
      c.etichetta.classList.toggle('selezionata', this.selezionato === id);
      c.etichetta.classList.toggle('in-misura', !!this.misura?.includes(id));
    }
  }
}
