// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Lingue dell'interfaccia: italiano e inglese.
const testi = {};
let lingua = 'it';
// modello di evoluzione stellare in uso ('mist' o 'sse'): con SSE si preferiscono le chiavi '<chiave>_sse'
let modello = 'mist';

export function impostaModello(m) { modello = m === 'sse' ? 'sse' : 'mist'; }
export function modelloCorrente() { return modello; }

function leggiPreferenza() {
  try { return localStorage.getItem('planetarium.lingua'); } catch { return null; }
}

function salvaPreferenza(l) {
  try { localStorage.setItem('planetarium.lingua', l); } catch { /* memoria non disponibile */ }
}

export async function caricaLingue() {
  for (const l of ['it', 'en']) {
    testi[l] = await (await fetch(`i18n/${l}.json`)).json();
  }
  const pref = leggiPreferenza();
  lingua = pref === 'en' || pref === 'it' ? pref : (navigator.language || 'it').startsWith('it') ? 'it' : 'en';
}

export function linguaCorrente() { return lingua; }

export function impostaLingua(l) {
  lingua = l;
  salvaPreferenza(l);
  document.documentElement.lang = l;
  applicaTesti();
}

// t('chiave', {segnaposto: valore})
export function t(chiave, valori = {}) {
  if (modello === 'sse' && (testi[lingua]?.[`${chiave}_sse`] ?? testi.it?.[`${chiave}_sse`]) !== undefined) chiave = `${chiave}_sse`;
  let s = testi[lingua]?.[chiave] ?? testi.it?.[chiave] ?? chiave;
  for (const [k, v] of Object.entries(valori)) s = s.replaceAll(`{${k}}`, v);
  return s;
}

export function applicaTesti(radice = document) {
  radice.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
  radice.querySelectorAll('[data-i18n-title]').forEach((el) => { el.title = t(el.dataset.i18nTitle); });
  radice.querySelectorAll('[data-i18n-placeholder]').forEach((el) => { el.placeholder = t(el.dataset.i18nPlaceholder); });
}

// Numeri nel formato della lingua; i valori molto grandi o piccoli in notazione scientifica.
export function numero(x, cifre = 4) {
  const loc = lingua === 'it' ? 'it-IT' : 'en-GB';
  if (x === 0) return '0';
  const a = Math.abs(x);
  if (a >= 1e7 || a < 1e-3) {
    const e = Math.floor(Math.log10(a));
    const m = x / 10 ** e;
    const sup = String(e).split('').map((c) => '⁰¹²³⁴⁵⁶⁷⁸⁹'['0123456789'.indexOf(c)] ?? '⁻').join('');
    return `${m.toLocaleString(loc, { maximumFractionDigits: cifre - 1 })} × 10${sup}`;
  }
  return x.toLocaleString(loc, { maximumSignificantDigits: Math.max(cifre, Math.ceil(Math.log10(a + 1))) });
}

export function intero(x) {
  return Math.round(x).toLocaleString(lingua === 'it' ? 'it-IT' : 'en-GB');
}
