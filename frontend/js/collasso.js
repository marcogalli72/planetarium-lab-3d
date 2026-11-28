// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Esperimento «Dalla stella al buco nero»: la stella segue la sua traccia MIST, riga per riga
// (punti evolutivi equivalenti, non tempo costante), fino alla fine della combustione del
// carbonio; poi il collasso del nucleo e il residuo calcolato con la prescrizione di Fryer e
// colleghi (2012). Il disegno della stella: raggio in scala logaritmica, colore del corpo nero
// alla temperatura efficace, anelli interni proporzionali alla FRAZIONE DI MASSA dei nuclei di
// elio e di carbonio e ossigeno (non alla loro dimensione, che e' molto piu' piccola).
// Il collasso finale e' una sequenza illustrativa di due secondi: le masse sono quelle calcolate,
// i tempi no.

const DURATA_TRACCIA_MS = 16000;
const DURATA_COLLASSO_MS = 2600;
const LOGR = [-0.3, 3.4];          // intervallo del logaritmo del raggio (raggi solari) disegnato

export class AnimazioneCollasso {
  constructor(canvas, alPasso) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.alPasso = alPasso;
    this.d = null;
    this.k = 0;              // riga della traccia (frazionaria)
    this.collasso = 0;       // 0..1 dopo l'ultima riga
    this.inCorso = false;
    this._ultimo = 0;
    this._ciclo = this._ciclo.bind(this);
  }

  imposta(d) {
    this.d = d;
    this.k = 0;
    this.collasso = 0;
    this.disegna();
  }

  get righe() { return this.d ? this.d.traccia.eta_anni.length : 0; }

  vai(k) {
    this.k = Math.max(0, Math.min(this.righe - 1, k));
    this.collasso = 0;
    this.disegna();
    this.alPasso?.(this);
  }

  avvia() {
    if (!this.d) return;
    if (this.collasso >= 1) { this.k = 0; this.collasso = 0; }
    this.inCorso = true;
    this._ultimo = performance.now();
    requestAnimationFrame(this._ciclo);
  }

  ferma() { this.inCorso = false; }

  _ciclo(ora) {
    if (!this.inCorso) return;
    if (!this.canvas.isConnected) { this.inCorso = false; return; }
    const dt = ora - this._ultimo;
    this._ultimo = ora;
    if (this.k < this.righe - 1) {
      this.k = Math.min(this.righe - 1, this.k + dt / DURATA_TRACCIA_MS * this.righe);
    } else {
      this.collasso = Math.min(1, this.collasso + dt / DURATA_COLLASSO_MS);
      if (this.collasso >= 1) this.inCorso = false;
    }
    this.disegna();
    this.alPasso?.(this);
    if (this.inCorso) requestAnimationFrame(this._ciclo);
  }

  valore(nome) {
    const a = this.d.traccia[nome];
    const i = Math.floor(this.k);
    const f = this.k - i;
    return i + 1 < a.length ? a[i] + (a[i + 1] - a[i]) * f : a[i];
  }

  _raggioPx(logR, R) {
    const x = (Math.min(LOGR[1], Math.max(LOGR[0], logR)) - LOGR[0]) / (LOGR[1] - LOGR[0]);
    return 4 + x * (R - 4);
  }

  disegna() {
    const c = this.canvas;
    const dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth; const h = c.clientHeight;
    if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
    const g = this.ctx;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = '#05070c';
    g.fillRect(0, 0, w, h);
    if (!this.d) return;
    const cx = w / 2; const cy = h / 2;
    const Rmax = Math.min(w, h) / 2 - 10;
    // scala dei raggi: cerchi guida a 1, 10, 100 e 1000 raggi solari
    g.strokeStyle = 'rgba(255,255,255,0.08)';
    g.fillStyle = 'rgba(255,255,255,0.35)';
    g.font = '11px system-ui, sans-serif';
    for (const lr of [0, 1, 2, 3]) {
      const r = this._raggioPx(lr, Rmax);
      g.beginPath(); g.arc(cx, cy, r, 0, 2 * Math.PI); g.stroke();
      g.fillText(`${10 ** lr} R☉`, cx + r * 0.71 + 3, cy - r * 0.71 - 3);
    }
    const i = Math.min(this.righe - 1, Math.round(this.k));
    const tr = this.d.traccia;
    const r = this._raggioPx(this.valore('log_R'), Rmax);
    const m = this.valore('massa');
    const fHe = Math.min(1, this.valore('nucleo_he') / m);
    const fCO = Math.min(1, this.valore('nucleo_co') / m);
    const s = this.collasso;
    const res = this.d.residuo;
    if (s <= 0) {
      this._stella(g, cx, cy, r, tr.colore[i], fHe, fCO);
      return;
    }
    // collasso: il nucleo si chiude, l'involucro espulso si allontana e svanisce (se c'e')
    const fine = this._raggioPx(tr.log_R[this.righe - 1], Rmax);
    const espulsa = res.espulsa / this.d.finale.massa;
    if (espulsa > 0.01) {
      const re = fine * (1 + 2.5 * s);
      const grad = g.createRadialGradient(cx, cy, re * 0.6, cx, cy, re);
      grad.addColorStop(0, 'rgba(255,170,90,0)');
      grad.addColorStop(0.8, `rgba(255,190,120,${(0.75 * (1 - s)).toFixed(3)})`);
      grad.addColorStop(1, 'rgba(255,190,120,0)');
      g.fillStyle = grad;
      g.beginPath(); g.arc(cx, cy, re, 0, 2 * Math.PI); g.fill();
    } else {
      // collasso diretto: tutta la stella cade nel buco nero
      this._stella(g, cx, cy, fine * (1 - s), tr.colore[this.righe - 1], fHe, fCO);
    }
    const rf = res.tipo === 'buco_nero' ? 9 : 4;
    const rc = Math.max(rf, fine * Math.sqrt(fCO) * (1 - s));
    if (res.tipo === 'buco_nero') {
      g.fillStyle = '#000';
      g.strokeStyle = `rgba(197,139,255,${(0.4 + 0.6 * s).toFixed(3)})`;
      g.lineWidth = 2;
      g.beginPath(); g.arc(cx, cy, rc, 0, 2 * Math.PI); g.fill(); g.stroke();
      g.lineWidth = 1;
    } else {
      g.fillStyle = '#bfe3ff';
      g.beginPath(); g.arc(cx, cy, rc, 0, 2 * Math.PI); g.fill();
    }
  }

  _stella(g, cx, cy, r, colore, fHe, fCO) {
    const grad = g.createRadialGradient(cx, cy, r * 0.2, cx, cy, r);
    grad.addColorStop(0, colore);
    grad.addColorStop(1, `${colore}cc`);
    g.fillStyle = grad;
    g.beginPath(); g.arc(cx, cy, r, 0, 2 * Math.PI); g.fill();
    // anelli: frazione di massa dei nuclei (raggio proporzionale alla radice dell'area)
    g.setLineDash([4, 3]);
    if (fHe > 0.001) { g.strokeStyle = 'rgba(40,40,60,0.85)'; g.beginPath(); g.arc(cx, cy, r * Math.sqrt(fHe), 0, 2 * Math.PI); g.stroke(); }
    if (fCO > 0.001) { g.strokeStyle = 'rgba(120,20,20,0.9)'; g.beginPath(); g.arc(cx, cy, r * Math.sqrt(fCO), 0, 2 * Math.PI); g.stroke(); }
    g.setLineDash([]);
  }
}
