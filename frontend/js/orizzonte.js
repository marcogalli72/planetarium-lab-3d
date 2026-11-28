// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Esperimento «L'orizzonte degli eventi»: immagine di un buco nero di Schwarzschild calcolata
// raggio per raggio. Ogni pixel e' un raggio di luce seguito all'indietro dall'osservatore con
// l'equazione dell'orbita d^2u/dphi^2 = -u + 3u^2 (u = 1/r, unita' G = c = M = 1), con lo
// stesso integratore di backend/motore/orizzonte.py (Runge e Kutta del quarto ordine, passo in
// phi PASSO_PHI), verificato contro sqrt(27) e contro la deviazione esatta della luce.
// Il raggio finisce nell'orizzonte (nero), sul disco (colore del disco) o lontano (cielo).
//
// Osservatore fermo a distanza r_c: un raggio che forma l'angolo alfa con la direzione radiale
// ha parametro d'impatto b = r_c sin(alfa) / sqrt(1 - 2/r_c).
// Disco sottile nel piano equatoriale, da r = 6 (ultima orbita circolare stabile) al raggio
// esterno scelto, gas in orbita kepleriana Omega = r^(-3/2); emissione proporzionale al flusso
// r^-3 (1 - sqrt(6/r)) (forma newtoniana di Shakura e Sunyaev 1973). Rapporto delle frequenze
// fra osservatore ed emettitore g = sqrt(1 - 3/r) / (sqrt(1 - 2/r_c) (1 - Omega L_z)), intensita'
// osservata proporzionale a g^4. Il colore e' quello del corpo nero alla temperatura
// g T(r), con T(r) proporzionale alla radice quarta del flusso e una temperatura massima
// illustrativa: la scala dei colori e' relativa, non una misura.

const VERTICI = `#version 300 es
in vec2 p;
void main() { gl_Position = vec4(p, 0.0, 1.0); }`;

function frammenti(passo, rLontano, passi) {
  return `#version 300 es
precision highp float;
uniform vec2 risoluzione;
uniform vec3 camPos;
uniform vec3 camDestra;
uniform vec3 camSu;
uniform vec3 camAvanti;
uniform float tanMezzoFov;
uniform float rEsterno;
uniform int disco;
uniform int doppler;
uniform sampler2D cielo;
uniform sampler2D tabella;
uniform vec2 logT;
uniform float tDisco;
uniform float esposizione;
out vec4 uscita;
const float PASSO = ${passo.toFixed(6)};
const float R_LONTANO = ${rLontano.toFixed(1)};
const int PASSI = ${passi};
const float PI = 3.141592653589793;
const float R_PICCO = 8.166666666666666;   // massimo del flusso: (3,5 / 3)^2 * 6

vec2 der(vec2 s) { return vec2(s.y, -s.x + 3.0 * s.x * s.x); }
float flusso(float r) { return pow(r, -3.0) * (1.0 - sqrt(6.0 / r)); }
vec3 corpoNero(float T) {
  float x = clamp((log(T) / log(10.0) - logT.x) / (logT.y - logT.x), 0.0, 1.0);
  return texture(tabella, vec2((x * 63.0 + 0.5) / 64.0, 0.5)).rgb;
}
vec3 sfondo(vec3 d) {
  float ra = atan(d.y, d.x);
  float dec = asin(clamp(d.z, -1.0, 1.0));
  return texture(cielo, vec2(fract(ra / (2.0 * PI)), 0.5 - dec / PI)).rgb;
}

void main() {
  vec2 q = (2.0 * gl_FragCoord.xy - risoluzione) / risoluzione.y;
  vec3 d = normalize(camDestra * q.x * tanMezzoFov + camSu * q.y * tanMezzoFov + camAvanti);
  float rc = length(camPos);
  vec3 n = camPos / rc;
  float c = dot(d, n);
  vec3 e2 = d - c * n;
  float l = length(e2);
  float b = rc * sqrt(max(0.0, 1.0 - c * c)) / sqrt(1.0 - 2.0 / rc);
  if (l < 1e-6 || b < 1e-4) {
    // raggio radiale: verso il centro finisce nell'orizzonte, verso l'esterno va dritto
    uscita = vec4(c > 0.0 ? sfondo(d) : vec3(0.0), 1.0);
    return;
  }
  e2 /= l;
  const vec3 N = vec3(0.0, 0.0, 1.0);
  float u = 1.0 / rc;
  float v = sqrt(max(0.0, 1.0 / (b * b) - u * u * (1.0 - 2.0 * u)));
  if (c > 0.0) v = -v;                 // u cresce se il raggio va verso il centro
  vec2 s = vec2(u, v);
  float phi = 0.0;
  float z0 = dot(n, N) * rc;
  for (int i = 0; i < PASSI; i++) {
    vec2 k1 = der(s);
    vec2 k2 = der(s + 0.5 * PASSO * k1);
    vec2 k3 = der(s + 0.5 * PASSO * k2);
    vec2 k4 = der(s + PASSO * k3);
    vec2 sn = s + PASSO / 6.0 * (k1 + 2.0 * k2 + 2.0 * k3 + k4);
    float phin = phi + PASSO;
    if (disco == 1 && sn.x > 0.0) {
      float z1 = dot(cos(phin) * n + sin(phin) * e2, N) / sn.x;
      if (z0 * z1 < 0.0) {
        float f = z0 / (z0 - z1);
        float r = 1.0 / mix(s.x, sn.x, f);
        if (r >= 6.0 && r <= rEsterno) {
          float g = 1.0;
          if (doppler == 1) {
            // il fotone vero va dal disco all'osservatore: momento angolare opposto a quello tracciato
            float Lz = -b * dot(cross(n, e2), N);
            g = sqrt(1.0 - 3.0 / r) / (sqrt(1.0 - 2.0 / rc) * (1.0 - pow(r, -1.5) * Lz));
          }
          float F = flusso(r) / flusso(R_PICCO);
          float T = g * pow(F, 0.25) * tDisco;
          float I = pow(g, 4.0) * F * esposizione;
          uscita = vec4(corpoNero(T) * (1.0 - exp(-I)), 1.0);
          return;
        }
      }
      z0 = z1;
    }
    if (sn.x > 0.5) { uscita = vec4(0.0, 0.0, 0.0, 1.0); return; }
    if (sn.y < 0.0 && sn.x < 1.0 / R_LONTANO) {
      // direzione d'arrivo: derivata in phi della posizione x = (cos phi n + sin phi e2) / u
      vec3 rad = cos(phin) * n + sin(phin) * e2;
      vec3 tng = -sin(phin) * n + cos(phin) * e2;
      uscita = vec4(sfondo(normalize(-sn.y / (sn.x * sn.x) * rad + tng / sn.x)), 1.0);
      return;
    }
    s = sn;
    phi = phin;
  }
  uscita = vec4(0.0, 0.0, 0.0, 1.0);   // non risolto in PASSI passi: contato come catturato
}`;
}

const B_CRITICO = Math.sqrt(27);
const T_DISCO = 10000;                 // temperatura illustrativa al massimo del flusso (kelvin)
const LATO_CIELO = 4096;

function compila(gl, tipo, testo) {
  const s = gl.createShader(tipo);
  gl.shaderSource(s, testo);
  gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}

function rgbDaEsadecimale(h) {
  return [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
}

export class VistaOrizzonte {
  constructor(canvas, d) {
    this.canvas = canvas;
    this.d = d;
    const gl = canvas.getContext('webgl2', { antialias: false, preserveDrawingBuffer: true });
    if (!gl) throw new Error('webgl2');
    this.gl = gl;
    this.p = { rc: 60, inclinazione: 80, azimut: 0, disco: true, rEsterno: 24, doppler: true, griglia: true, esposizione: 1, zoom: 1 };
    const prog = gl.createProgram();
    gl.attachShader(prog, compila(gl, gl.VERTEX_SHADER, VERTICI));
    gl.attachShader(prog, compila(gl, gl.FRAGMENT_SHADER, frammenti(d.passo_phi, d.r_lontano, d.passi_max)));
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
    this.prog = prog;
    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, 'p');
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    this.u = {};
    for (const nome of ['risoluzione', 'camPos', 'camDestra', 'camSu', 'camAvanti', 'tanMezzoFov', 'rEsterno', 'disco',
      'doppler', 'cielo', 'tabella', 'logT', 'tDisco', 'esposizione']) this.u[nome] = gl.getUniformLocation(prog, nome);
    // tabella dei colori del corpo nero (dal motore)
    const tab = new Uint8Array(d.colori.length * 4);
    d.colori.forEach((h, i) => { tab.set([...rgbDaEsadecimale(h), 255], i * 4); });
    this.texTabella = gl.createTexture();
    gl.activeTexture(gl.TEXTURE1);
    gl.bindTexture(gl.TEXTURE_2D, this.texTabella);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, d.colori.length, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, tab);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    this.texCielo = gl.createTexture();
    this._cielo();
    this._attesa = null;
    this._animazione = null;
  }

  // cielo in proiezione equirettangolare: stelle HYG nelle loro direzioni e, a scelta, la griglia
  // delle coordinate equatoriali ogni 30 gradi (aiuta a vedere la deformazione)
  _cielo() {
    const W = LATO_CIELO; const H = LATO_CIELO / 2;
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const g = c.getContext('2d');
    g.fillStyle = '#000';
    g.fillRect(0, 0, W, H);
    if (this.p.griglia) {
      g.strokeStyle = 'rgba(90,140,220,0.55)';
      g.lineWidth = 2;
      for (let ra = 0; ra < 360; ra += 30) { const x = ra / 360 * W; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); }
      for (let dec = -60; dec <= 60; dec += 30) {
        const y = (0.5 - dec / 180) * H;
        g.strokeStyle = dec === 0 ? 'rgba(140,190,255,0.8)' : 'rgba(90,140,220,0.55)';
        g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke();
      }
    }
    for (const [ra, dec, mag, k] of this.d.stelle) {
      const x = ra / 360 * W; const y = (0.5 - dec / 180) * H;
      const a = Math.min(1, Math.max(0.12, 10 ** (-0.4 * (mag - 1))));
      const r = 1.2 + (this.d.mag_sfondo - mag) * 0.45;
      const [R, G, B] = rgbDaEsadecimale(this.d.colori[k]);
      const grad = g.createRadialGradient(x, y, 0, x, y, r);
      grad.addColorStop(0, `rgba(${R},${G},${B},${a.toFixed(3)})`);
      grad.addColorStop(1, `rgba(${R},${G},${B},0)`);
      g.fillStyle = grad;
      g.beginPath(); g.arc(x, y, r, 0, 2 * Math.PI); g.fill();
    }
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.texCielo);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  }

  imposta(p) {
    const grigliaPrima = this.p.griglia;
    Object.assign(this.p, p);
    if (this.p.griglia !== grigliaPrima) this._cielo();
    this.richiedi();
  }

  // semiampiezza verticale del campo: comprende il disco (o l'ombra) con un margine, poi lo zoom
  mezzoCampo() {
    const p = this.p;
    const base = p.disco ? (p.rEsterno * 1.15) / p.rc : (3 * B_CRITICO) / p.rc;
    const gradi = Math.min(70, Math.max(0.3, Math.atan(base) * 180 / Math.PI)) / p.zoom;
    return Math.min(85, Math.max(0.02, gradi));
  }

  // disegno subito a bassa risoluzione, poi a piena risoluzione quando i comandi si fermano
  richiedi() {
    this.disegna(0.5);
    clearTimeout(this._attesa);
    this._attesa = setTimeout(() => this.disegna(1), 180);
  }

  disegna(scala = 1) {
    const c = this.canvas;
    if (!c.isConnected) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 1.5) * scala;
    const w = Math.max(1, Math.round(c.clientWidth * dpr)); const h = Math.max(1, Math.round(c.clientHeight * dpr));
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const gl = this.gl; const p = this.p; const u = this.u;
    gl.viewport(0, 0, w, h);
    const inc = Math.min(179, Math.max(1, p.inclinazione)) * Math.PI / 180;
    const az = p.azimut * Math.PI / 180;
    const n = [Math.sin(inc) * Math.cos(az), Math.sin(inc) * Math.sin(az), Math.cos(inc)];
    const avanti = n.map((x) => -x);
    // destra = avanti x z, su = destra x avanti
    let destra = [avanti[1], -avanti[0], 0];
    const ld = Math.hypot(...destra);
    destra = destra.map((x) => x / ld);
    const su = [destra[1] * avanti[2] - destra[2] * avanti[1], destra[2] * avanti[0] - destra[0] * avanti[2], destra[0] * avanti[1] - destra[1] * avanti[0]];
    gl.uniform2f(u.risoluzione, w, h);
    gl.uniform3fv(u.camPos, n.map((x) => x * p.rc));
    gl.uniform3fv(u.camDestra, destra);
    gl.uniform3fv(u.camSu, su);
    gl.uniform3fv(u.camAvanti, avanti);
    gl.uniform1f(u.tanMezzoFov, Math.tan(this.mezzoCampo() * Math.PI / 180));
    gl.uniform1f(u.rEsterno, p.rEsterno);
    gl.uniform1i(u.disco, p.disco ? 1 : 0);
    gl.uniform1i(u.doppler, p.doppler ? 1 : 0);
    gl.uniform1i(u.cielo, 0);
    gl.uniform1i(u.tabella, 1);
    gl.uniform2f(u.logT, this.d.log_t[0], this.d.log_t[1]);
    gl.uniform1f(u.tDisco, T_DISCO);
    gl.uniform1f(u.esposizione, p.esposizione);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.texCielo);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.texTabella);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  // avvicinamento: la distanza scende in scala logaritmica fino a 'a' in 'durata' millisecondi
  avvicina(a, durata, alPasso, allaFine) {
    this.ferma();
    const da = this.p.rc; const t0 = performance.now();
    const passo = (ora) => {
      if (!this._animazione) return;
      if (!this.canvas.isConnected) { this._animazione = null; return; }
      const x = Math.min(1, (ora - t0) / durata);
      this.p.rc = da * (a / da) ** x;
      this.disegna(0.5);
      alPasso?.(this.p.rc);
      if (x < 1) this._animazione = requestAnimationFrame(passo);
      else { this._animazione = null; this.disegna(1); allaFine?.(); }
    };
    this._animazione = requestAnimationFrame(passo);
  }

  ferma() {
    if (this._animazione) cancelAnimationFrame(this._animazione);
    this._animazione = null;
  }

  get inMoto() { return this._animazione !== null; }
}

// Grandezze fisiche per una massa (masse solari) e una distanza x in raggi di Schwarzschild.
// Raggio di Schwarzschild r_s = 2GM/c^2; orologio fermo: dtau/dt = sqrt(1 - r_s/r); marea
// radiale su una lunghezza L: 2GML/r^3; caduta da ferma all'infinito: dr/dtau = -c sqrt(r_s/r),
// quindi tau = (2/3)(r_s/c)(x^(3/2) - 1) fino all'orizzonte e (2/3)(r_s/c) x^(3/2) fino al centro
// (Misner, Thorne e Wheeler 1973, Gravitation, cap. 25 e 31).
const G_SI = 6.67430e-11;
const C_M_S = 299792458;
const M_SOLE_KG = 1.988409870698051e30;
export const LUNGHEZZA_SONDA_M = 2;

export function grandezze(massa, x) {
  const gm = G_SI * massa * M_SOLE_KG;
  const rs = 2 * gm / C_M_S ** 2;
  const r = x * rs;
  return {
    rs_km: rs / 1000,
    orologio: x > 1 ? Math.sqrt(1 - 1 / x) : 0,
    marea_m_s2: 2 * gm * LUNGHEZZA_SONDA_M / r ** 3,
    caduta_orizzonte_s: x > 1 ? (2 / 3) * (rs / C_M_S) * (x ** 1.5 - 1) : 0,
    caduta_centro_s: (2 / 3) * (rs / C_M_S) * x ** 1.5,
  };
}
