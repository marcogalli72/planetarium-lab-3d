// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Esperimento «Dalla nebulosa alle stelle», versione illustrativa. Calcolati dal motore: la nube
// (massa di Jeans, tempo di caduta libera, contrazione senza pressione), le masse delle stelle
// (funzione iniziale di massa di Kroupa), la traccia MIST e l'esito di ciascuna. Illustrativi e
// dichiarati: tempi di nascita, posizioni, gas che svanisce, lampo delle supernove.
// Il tempo avanza per passi: lineari durante la caduta libera, poi in scala logaritmica.

const DURATA_MS = 36000;           // tutta l'animazione
const PASSI_LAMPO = 6;             // durata del lampo di una supernova, in passi
const LOG_TEFF = [5.45, 3.3];      // asse orizzontale del diagramma HR (temperatura decrescente)
const LOG_L = [-4.5, 6.9];
const N_GAS = 1600;

function interpola(x, xs, ys) {
  // ricerca binaria su xs crescente
  if (x <= xs[0]) return ys[0];
  const n = xs.length - 1;
  if (x >= xs[n]) return ys[n];
  let a = 0; let b = n;
  while (b - a > 1) { const m = (a + b) >> 1; if (xs[m] <= x) a = m; else b = m; }
  const f = (x - xs[a]) / (xs[b] - xs[a]);
  return ys[a] + (ys[b] - ys[a]) * f;
}

export class AnimazioneFormazione {
  constructor(tela, telaHr, testi, alPasso) {
    this.tela = tela;
    this.telaHr = telaHr;
    this.testi = testi;
    this.alPasso = alPasso;
    this.d = null;
    this.k = 0;
    this.inCorso = false;
    this._ultimo = 0;
    this._ciclo = this._ciclo.bind(this);
    // particelle del gas: punti uniformi nella sfera unitaria, proiettati
    let s = 12345;
    const caso = () => { s = (s * 1103515245 + 12345) % 2147483648; return s / 2147483648; };
    this.gas = [];
    while (this.gas.length < N_GAS) {
      const x = 2 * caso() - 1; const y = 2 * caso() - 1; const z = 2 * caso() - 1;
      if (x * x + y * y + z * z <= 1) this.gas.push([x, y]);
    }
  }

  imposta(d) {
    this.d = d;
    this.k = 0;
    const tempi = d.tempi;
    const indici = tempi.map((_, i) => i);
    this.indici = indici;
    // passo (frazionario) in cui ogni stella finisce la sua traccia
    this.morte = d.stelle.map((s) => {
      const tr = d.tracce[s.traccia];
      const tm = s.nascita + tr.eta[tr.eta.length - 1];
      return tm <= tempi[tempi.length - 1] ? interpola(tm, tempi, indici) : Infinity;
    });
    this.disegna();
  }

  get passi() { return this.d ? this.d.tempi.length : 0; }

  tempo() { return this.d && this.passi ? interpola(this.k, this.indici, this.d.tempi) : 0; }

  vai(k) {
    this.k = Math.max(0, Math.min(this.passi - 1, k));
    this.disegna();
    this.alPasso?.(this);
  }

  avvia() {
    if (!this.d || !this.passi) return;
    if (this.k >= this.passi - 1) this.k = 0;
    this.inCorso = true;
    this._ultimo = performance.now();
    requestAnimationFrame(this._ciclo);
  }

  ferma() { this.inCorso = false; }

  _ciclo(ora) {
    if (!this.inCorso) return;
    if (!this.tela.isConnected) { this.inCorso = false; return; }
    const dt = ora - this._ultimo;
    this._ultimo = ora;
    this.k = Math.min(this.passi - 1, this.k + dt / DURATA_MS * this.passi);
    if (this.k >= this.passi - 1) this.inCorso = false;
    this.disegna();
    this.alPasso?.(this);
    if (this.inCorso) requestAnimationFrame(this._ciclo);
  }

  // stato di una stella al tempo t: null se non e' nata
  stato(s, t) {
    if (t < s.nascita) return null;
    const tr = this.d.tracce[s.traccia];
    const eta = t - s.nascita;
    const fine = tr.eta[tr.eta.length - 1];
    if (eta < fine) return { viva: true, log_L: interpola(eta, tr.eta, tr.log_L), log_Teff: interpola(eta, tr.eta, tr.log_Teff) };
    return { viva: false, esito: tr.esito, log_L: tr.log_L[tr.log_L.length - 1], log_Teff: tr.log_Teff[tr.log_Teff.length - 1], espulsa: tr.espulsa };
  }

  colore(logT) {
    const c = this.d.colori;
    const x = (logT - c.log_t[0]) / (c.log_t[c.log_t.length - 1] - c.log_t[0]);
    return c.colori[Math.max(0, Math.min(c.colori.length - 1, Math.round(x * (c.colori.length - 1))))];
  }

  _prepara(c) {
    const dpr = window.devicePixelRatio || 1;
    const w = c.clientWidth; const h = c.clientHeight;
    if (c.width !== Math.round(w * dpr) || c.height !== Math.round(h * dpr)) { c.width = Math.round(w * dpr); c.height = Math.round(h * dpr); }
    const g = c.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = '#05070c';
    g.fillRect(0, 0, w, h);
    return [g, w, h];
  }

  disegna() {
    this._disegnaNube();
    this._disegnaHr();
  }

  _disegnaNube() {
    const [g, w, h] = this._prepara(this.tela);
    if (!this.d) return;
    const d = this.d;
    const cx = w / 2; const cy = h / 2;
    const R = Math.min(w, h) * 0.45;
    const t = this.tempo();
    const tff = d.nube.t_ff_anni;
    g.font = '11px system-ui, sans-serif';
    // contorno della nube iniziale e barra di scala
    g.strokeStyle = 'rgba(255,255,255,0.10)';
    g.setLineDash([4, 4]);
    g.beginPath(); g.arc(cx, cy, R, 0, 2 * Math.PI); g.stroke();
    g.setLineDash([]);
    const pc = d.nube.raggio_pc;
    const passo = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50].find((x) => x >= pc / 4) ?? 50;
    const lung = passo / pc * R;
    g.strokeStyle = 'rgba(255,255,255,0.6)';
    g.beginPath(); g.moveTo(12, h - 14); g.lineTo(12 + lung, h - 14); g.stroke();
    g.fillStyle = 'rgba(255,255,255,0.7)';
    g.fillText(`${passo} pc`, 12, h - 20);
    // gas: contrazione senza pressione fino al tempo di caduta libera, poi svanisce
    const x = t / tff;
    if (x < 1) {
      const r = interpola(x, d.caduta.x, d.caduta.r);
      const a = 0.55 * (1 - x) ** 0.7;
      g.fillStyle = `rgba(214,120,170,${a.toFixed(3)})`;
      for (const [px, py] of this.gas) g.fillRect(cx + px * R * r - 0.8, cy + py * R * r - 0.8, 1.6, 1.6);
    }
    if (d.nube.stabile) return;
    // stelle
    for (let i = 0; i < d.stelle.length; i++) {
      const s = d.stelle[i];
      const st = this.stato(s, t);
      if (!st) continue;
      const px = cx + s.pos[0] * R; const py = cy + s.pos[1] * R;
      if (st.viva) {
        const r = Math.max(0.7, Math.min(5, 1.2 + 0.45 * st.log_L));
        g.fillStyle = this.colore(st.log_Teff);
        g.beginPath(); g.arc(px, py, r, 0, 2 * Math.PI); g.fill();
        continue;
      }
      // lampo della supernova (illustrativo)
      const dk = this.k - this.morte[i];
      if (st.espulsa > 0.005 && dk >= 0 && dk < PASSI_LAMPO) {
        const f = dk / PASSI_LAMPO;
        g.strokeStyle = `rgba(255,210,150,${(1 - f).toFixed(3)})`;
        g.lineWidth = 2;
        g.beginPath(); g.arc(px, py, 3 + 16 * f, 0, 2 * Math.PI); g.stroke();
        g.lineWidth = 1;
      }
      if (st.esito === 'buco_nero') {
        g.fillStyle = '#000'; g.strokeStyle = '#c58bff';
        g.beginPath(); g.arc(px, py, 2.6, 0, 2 * Math.PI); g.fill(); g.stroke();
      } else if (st.esito === 'stella_di_neutroni') {
        g.fillStyle = '#8fd3ff';
        g.beginPath(); g.arc(px, py, 1.6, 0, 2 * Math.PI); g.fill();
      } else if (st.esito === 'nana_bianca') {
        g.fillStyle = 'rgba(220,230,255,0.75)';
        g.fillRect(px - 0.7, py - 0.7, 1.4, 1.4);
      } else {
        g.strokeStyle = 'rgba(160,160,160,0.6)';
        g.beginPath(); g.arc(px, py, 1.8, 0, 2 * Math.PI); g.stroke();
      }
    }
  }

  _disegnaHr() {
    const [g, w, h] = this._prepara(this.telaHr);
    if (!this.d) return;
    const x0 = 44; const x1 = w - 10; const y0 = 10; const y1 = h - 34;
    const X = (v) => x0 + (LOG_TEFF[0] - v) / (LOG_TEFF[0] - LOG_TEFF[1]) * (x1 - x0);
    const Y = (v) => y1 - (v - LOG_L[0]) / (LOG_L[1] - LOG_L[0]) * (y1 - y0);
    g.font = '11px system-ui, sans-serif';
    g.strokeStyle = 'rgba(255,255,255,0.08)';
    g.fillStyle = 'rgba(255,255,255,0.7)';
    g.textAlign = 'right';
    for (let v = -4; v <= 6; v += 2) {
      g.beginPath(); g.moveTo(x0, Y(v)); g.lineTo(x1, Y(v)); g.stroke();
      g.fillText(String(v), x0 - 6, Y(v) + 4);
    }
    g.textAlign = 'center';
    let ultima = -Infinity;
    for (const T of [100000, 30000, 10000, 5000, 3000]) {
      const v = Math.log10(T);
      g.beginPath(); g.moveTo(X(v), y0); g.lineTo(X(v), y1); g.stroke();
      // etichetta solo se non si sovrappone alla precedente (finestre strette)
      if (X(v) - ultima < 44) continue;
      g.fillText(T.toLocaleString(this.testi.lingua), X(v), y1 + 14);
      ultima = X(v);
    }
    g.fillText(this.testi.asseTeff, (x0 + x1) / 2, h - 4);
    g.save(); g.translate(12, (y0 + y1) / 2); g.rotate(-Math.PI / 2); g.fillText(this.testi.asseL, 0, 0); g.restore();
    g.textAlign = 'left';
    if (this.d.nube.stabile) return;
    const t = this.tempo();
    for (const s of this.d.stelle) {
      const st = this.stato(s, t);
      if (!st || (!st.viva && st.esito !== 'nana_bianca')) continue;
      const px = X(Math.min(LOG_TEFF[0], Math.max(LOG_TEFF[1], st.log_Teff)));
      const py = Y(Math.min(LOG_L[1], Math.max(LOG_L[0], st.log_L)));
      g.fillStyle = st.viva ? this.colore(st.log_Teff) : 'rgba(220,230,255,0.75)';
      g.beginPath(); g.arc(px, py, st.viva ? 2 : 1.4, 0, 2 * Math.PI); g.fill();
    }
  }
}
