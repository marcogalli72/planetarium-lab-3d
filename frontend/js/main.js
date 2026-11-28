// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Avvio dell'interfaccia: attende i dati, crea la scena, collega pannelli e comandi.
import { richiesta, ErroreMotore, FlussoSimulazione } from './motore.js';
import { caricaLingue, impostaLingua, linguaCorrente, t, numero, intero, applicaTesti, impostaModello, modelloCorrente } from './i18n.js';

// massa iniziale massima della stella: 300 masse solari con MIST, 150 con le formule SSE
function massaStellaMax() { return modelloCorrente() === 'sse' ? 150 : 300; }
function nomeModello() { return modelloCorrente() === 'sse' ? 'SSE' : 'MIST'; }
// fonte della temperatura dal colore: 'mamajek' (dato protetto installato) o 'relazioni' (temperatura.py)
let temperaturaColore = 'mamajek';
import { Scena } from './scena.js';
import { ModelloGalassia } from './galassia.js';
import { GruppoLocale, COLORI_GRUPPO } from './gruppo.js';
import { PiccoliCorpi, COLORI_PICCOLI, kepleriana } from './piccoli.js';
import { IncontroApophis } from './incontro.js';
import { BuchiNeri, COLORE_BUCO_NERO } from './buchineri.js';
import { Nebulose, COLORI_NEBULOSE } from './nebulose.js';
import { AnimazioneCollasso } from './collasso.js';
import { AnimazioneFormazione } from './formazione.js';
import { contenutoInfo } from './info.js';
import { VistaOrizzonte, grandezze } from './orizzonte.js';

const UA_KM = 149597870.7;            // IAU 2012, definizione esatta
const ANNO_LUCE_KM = 9460730472580.8; // anno giuliano x c, esatto
const PARSEC_KM = UA_KM * 648000 / Math.PI; // IAU 2015, definizione esatta
const C_KM_S = 299792.458;
const G_SI = 6.67430e-11; // CODATA 2018, come nel motore

const $ = (sel) => document.querySelector(sel);
let catalogo = [];
let perId = new Map();
let statoCorrente = null;
let scena = null;
let infoMotore = null;
let modoMisura = null;
let campo = null;                 // campo stellare del vicinato (scena.campo)
let sistemiStelle = new Map();    // indice della stella -> nome del sistema planetario
let indiceSistema = new Map();    // nome del sistema -> indice della stella
const schedeStelle = new Map();   // indice -> scheda dal motore
const schedeGaia = new Map();     // indice globale Gaia DR3 -> scheda dal motore
let coloriStelle = null;          // tabella del colore del corpo nero (messaggio vicinato)
let esterno = null;               // sistema extrasolare aperto: {nome, catalogo, indice, scheda}
let centraDopo = null;            // [id, distanza]: centratura al primo stato del sistema aperto
let indiceRicerca = [];           // [testo minuscolo, testo, id]

function nomeDi(id) {
  if (id.startsWith('eso:')) return id.slice(4);
  if (id.startsWith('stella:')) {
    const i = Number(id.slice(7));
    return campo?.nome(i) ?? (schedeStelle.get(i)?.gaia_dr3 ? `Gaia DR3 ${schedeStelle.get(i).gaia_dr3}` : t('stella_anonima'));
  }
  if (id.startsWith('gaia:')) {
    const s = schedeGaia.get(Number(id.slice(5)));
    return s ? `Gaia DR3 ${s.gaia_dr3}` : t('stella_gaia');
  }
  if (id === 'galassia:centro') return t('centro_galattico');
  if (id === 'gruppo:centro') return t('gruppo_locale');
  if (id.startsWith('gruppo:')) return t(`galassia_${id.slice(7)}`);
  if (id === 'cosmo:universo') return t('universo');
  if (id.startsWith('bn:')) return scena?.buchiNeri?.perId.get(id.slice(3))?.nome ?? t('buco_nero');
  if (id.startsWith('neb:')) return nomeNebulosa(Number(id.slice(4)));
  if (id.startsWith('pc:')) return schedePiccoli.get(Number(id.slice(3)))?.titolo ?? scena?.piccoli?.nomeDi(Number(id.slice(3))) ?? t('piccolo_corpo');
  return t(`corpo_${id}`);
}

function messaggioErrore(e) {
  const codice = e instanceof ErroreMotore ? e.codice : 'errore_generico';
  return t(`errore_${codice}`);
}

function avviso(testo) {
  const el = $('#avviso');
  el.textContent = testo;
  el.hidden = false;
  clearTimeout(avviso.timer);
  avviso.timer = setTimeout(() => { el.hidden = true; }, 5000);
}

// ---------- attesa dei dati ----------
async function attendiDati() {
  const schermata = $('#preparazione');
  for (;;) {
    let info;
    try { info = await richiesta('info'); } catch (e) {
      $('#preparazione-testo').textContent = messaggioErrore(e);
      await new Promise((r) => setTimeout(r, 2000));
      continue;
    }
    if (info.pronto) {
      schermata.hidden = true;
      const mancanti = Object.entries(info.dati.mancanti ?? {}).filter(([, e]) => e !== 'in_corso').map(([n]) => n);
      if (mancanti.length) setTimeout(() => avviso(t('dati_mancanti', { elenco: mancanti.join(', ') })), 3000);
      return info;
    }
    const d = info.dati;
    if (d.fase === 'errore') {
      $('#preparazione-testo').textContent = t('dati_errore', { errore: testoErrore(d.errore) });
    } else {
      const perc = d.totale ? Math.floor(100 * d.scaricati / d.totale) : 0;
      $('#preparazione-testo').textContent = t('dati_preparazione', { p: perc });
      $('#preparazione-barra').style.width = `${perc}%`;
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
}

// ---------- data ----------
function isoLocaleUTC(iso) { return iso.slice(0, 16); }

async function vaiAllaData(dataUtc) {
  if (esterno) { avviaSimulazione(dataUtc, false); return; }
  if (sim.attiva || sim.preparazione) fermaSimulazione();
  try {
    const [stato, orbite] = await Promise.all([
      richiesta('stato', { data_utc: dataUtc }),
      richiesta('orbite', { data_utc: dataUtc }),
    ]);
    statoCorrente = stato;
    scena.impostaStato(stato);
    scena.impostaOrbite(orbite);
    aggiornaTempoGalattico();
    $('#data').value = isoLocaleUTC(stato.data_utc);
    $('#data-tdb').textContent = t('jd_tdb', { jd: stato.jd_tdb.toFixed(5) });
    aggiornaPannello();
    aggiornaMisura();
  } catch (e) {
    avviso(messaggioErrore(e));
  }
}

// ---------- simulazione dal vivo ----------
// Velocita' in giorni simulati per secondo reale
const VELOCITA = [
  ['vel_reale', 1 / 86400], ['vel_minuto', 1 / 1440], ['vel_ora', 1 / 24], ['vel_6ore', 0.25],
  ['vel_giorno', 1], ['vel_settimana', 7], ['vel_mese', 30.4375], ['vel_anno', 365.25],
  ['vel_10anni', 3652.5], ['vel_100anni', 36525],
  // da qui il regime secolare: il Sole evolve e le orbite seguono la sua massa
  ['vel_1000anni', 365250], ['vel_10mila', 3652500], ['vel_100mila', 36525000], ['vel_milione', 365250000],
  ['vel_10milioni', 3652500000], ['vel_100milioni', 36525000000], ['vel_miliardo', 365250000000],
];
let flusso = null;
const sim = { attiva: false, inCorso: false, satelliti: false, verso: 1, preparazione: false };
let ultimoAggiornamentoPannelli = 0;

function velocitaScelta() { return Number($('#velocita').value) * sim.verso; }

function preparaVelocita() {
  const sel = $('#velocita');
  const scelto = sel.value || String(VELOCITA[4][1]);
  sel.innerHTML = VELOCITA.map(([k, v]) => `<option value="${v}">${t(k)}</option>`).join('');
  sel.value = scelto;
}

function aggiornaPulsanti() {
  $('#btn-play').textContent = sim.inCorso ? '❚❚' : '▶';
  $('#btn-play').title = t(sim.inCorso ? 'pausa_titolo' : 'play_titolo');
  $('#btn-verso').classList.toggle('indietro', sim.verso < 0);
  $('#btn-verso').textContent = sim.verso < 0 ? '◀◀' : '▶▶';
}

function playPausa() {
  if (sim.preparazione || !statoCorrente) return;
  if (sim.inCorso) {
    flusso.invia('pausa');
    sim.inCorso = false;
  } else if (sim.attiva) {
    flusso.invia('velocita', { giorni_al_secondo: velocitaScelta() });
    flusso.invia('riprendi');
    sim.inCorso = true;
  } else {
    avviaSimulazione(statoCorrente.data_utc, true);
  }
  aggiornaPulsanti();
}

// Una simulazione nuova parte dalle posizioni reali di DE440: la data deve stare
// nell'intervallo delle effemeridi. Fuori (simulazione gia' arrivata a un tempo lontano, o
// scenario con una data fuori intervallo) la data di partenza la sceglie l'utente.
function dentroIntervallo(dataUtc) {
  if (dataUtc === statoCorrente?.data_utc && statoCorrente) {
    const i = infoMotore.intervallo;
    return statoCorrente.jd_tdb >= i.jd_tdb_inizio && statoCorrente.jd_tdb <= i.jd_tdb_fine;
  }
  if (!dataUtc) return true;  // nessuna data: adesso
  const ms = Date.parse(dataUtc);
  return ms >= Date.parse(infoMotore.intervallo.utc_inizio) && ms <= Date.parse(infoMotore.intervallo.utc_fine);
}

// estremi dell'intervallo al minuto, interni all'intervallo
function estremiIntervallo() {
  const i = infoMotore.intervallo;
  const minuto = (ms) => new Date(ms).toISOString().slice(0, 16);
  return [minuto(Date.parse(i.utc_inizio) + 60000), minuto(Date.parse(i.utc_fine))];
}

function dataLeggibile(isoMinuto) {
  return new Date(`${isoMinuto}:00Z`).toLocaleDateString(linguaCorrente() === 'en' ? 'en-GB' : 'it-IT',
    { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });
}

function scegliDataPartenza(riprendi, dataUtc) {
  const [min, max] = estremiIntervallo();
  const jd = statoCorrente?.jd_tdb;
  const proposta = jd !== undefined && jd < infoMotore.intervallo.jd_tdb_inizio ? min : max;
  const testo = statoCorrente && dataUtc === statoCorrente.data_utc
    ? t('partenza_anno', { anno: intero(Math.floor(statoCorrente.anno)) })
    : t('partenza_fuori');
  $('#partenza-testo').textContent = `${testo} ${t('partenza_spiegazione', { a: dataLeggibile(min), b: dataLeggibile(max) })}`;
  const campoData = $('#partenza-data');
  campoData.min = min;
  campoData.max = max;
  campoData.value = proposta;
  $('#partenza').hidden = false;
  campoData.focus();
  $('#partenza-annulla').onclick = () => { $('#partenza').hidden = true; };
  $('#partenza-modulo').onsubmit = (e) => {
    e.preventDefault();
    const v = campoData.value;
    if (!v || v < min || v > max) { avviso(t('errore_data_fuori_intervallo')); return; }
    $('#partenza').hidden = true;
    avviaSimulazione(`${v}:00Z`, riprendi);
  };
}

function avviaSimulazione(dataUtc, riprendi) {
  if (!dentroIntervallo(dataUtc)) { scegliDataPartenza(riprendi, dataUtc); return; }
  sim.preparazione = true;
  sim.satelliti = $('#chk-satelliti').checked;
  scena.azzeraScie();
  flusso.invia('velocita', { giorni_al_secondo: velocitaScelta() });
  flusso.invia('avvia', {
    data_utc: dataUtc, satelliti: sim.satelliti, riprendi,
    effetti: effettiDaInviare(), modifiche: esperimento.modifiche, confronto: esperimento.confronto,
    stella: esperimento.stella, sistema_esterno: esterno?.nome,
  });
  sim.inCorso = riprendi;
  aggiornaPulsanti();
}

function fermaSimulazione() {
  if (flusso) flusso.invia('ferma');
  sim.attiva = false;
  sim.inCorso = false;
  sim.preparazione = false;
  scena.azzeraScie();
  aggiornaPulsanti();
  $('#info-sim').textContent = '';
  scena.impostaStella(null);
}

// durata in giorni -> testo nell'unita' piu' leggibile; il segno meno indica il tempo all'indietro
function durataLeggibile(giorni) {
  const a = Math.abs(giorni);
  const segno = giorni < 0 ? '−' : '';
  const anni = a / 365.25;
  const [valore, unita] = anni >= 0.95e9 ? [anni / 1e9, 'miliardo'] : anni >= 0.95e6 ? [anni / 1e6, 'milione']
    : a >= 0.95 * 365.25 ? [a / 365.25, 'anno'] : a >= 0.95 ? [a, 'giorno']
    : a >= 0.95 / 24 ? [a * 24, 'ora'] : [a * 86400, 'secondo'];
  const testo = numero(valore, 3);
  return `${segno}${testo} ${t(testo === '1' ? `u_${unita}` : `u_${unita}_pl`)}`;
}

// intervallo in anni con tre cifre significative
function durataAnni(anni) {
  if (anni >= 1e9) return `${numero(anni / 1e9, 3)} ${t('u_miliardo_pl')}`;
  if (anni >= 1e6) return `${numero(anni / 1e6, 3)} ${t('u_milione_pl')}`;
  return `${numero(anni, 3)} ${t('u_anno_pl')}`;
}

// eta' in anni -> testo in miliardi, milioni o anni
function etaLeggibile(anni) {
  if (anni >= 1e9) return `${numero(anni / 1e9, 5)} ${t('u_miliardo_pl')}`;
  if (anni >= 1e6) return `${numero(anni / 1e6, 5)} ${t('u_milione_pl')}`;
  return `${intero(anni)} ${t('u_anno_pl')}`;
}

let limiteAvvisato = null;

function alMessaggioSimulazione(m) {
  if (m.tipo === 'simulazione_preparazione') {
    $('#info-sim').textContent = t(m.con_satelliti ? 'sim_preparazione_satelliti' : 'sim_preparazione');
  } else if (m.tipo === 'simulazione_pronta') {
    sim.attiva = true;
    sim.preparazione = false;
    eventiVisti = 0;
    if (m.sistema_esterno) entraSistema(m);
  } else if (m.tipo === 'stato_simulazione') {
    if (!sim.attiva) return; // stato arrivato dopo un "ferma": si ignora
    statoCorrente = m;
    scena.impostaStato(m, !m.in_pausa);
    aggiornaTempoGalattico();
    if (centraDopo) { scena.centra(centraDopo[0], true, centraDopo[1]); centraDopo = null; }
    for (const ev of (m.eventi ?? []).slice(eventiVisti)) {
      if (ev.tipo === 'collisione') avviso(t('evento_collisione', { a: nomeDi(ev.assorbito), b: nomeDi(ev.corpo) }));
      if (ev.tipo === 'inglobato') avviso(t('evento_inglobato', { a: nomeDi(ev.assorbito), eta: etaLeggibile(statoCorrente.stella?.eta_anni ?? 0) }));
    }
    eventiVisti = m.eventi?.length ?? 0;
    scena.impostaStella(m.stella);
    if (m.limite_traccia && m.limite_traccia !== limiteAvvisato) {
      sim.inCorso = false;
      aggiornaPulsanti();
      avviso(t(`limite_traccia_${m.limite_traccia}`));
    }
    limiteAvvisato = m.limite_traccia ?? null;
    if (document.activeElement !== $('#data')) $('#data').value = m.data_utc ? isoLocaleUTC(m.data_utc) : '';
    const adesso = performance.now();
    if (!sim.preparazione && (m.in_pausa || adesso - ultimoAggiornamentoPannelli > 300)) {
      ultimoAggiornamentoPannelli = adesso;
      $('#data-tdb').textContent = m.data_utc ? t('jd_tdb', { jd: m.jd_tdb.toFixed(5) })
        : t('anno_lontano', { anno: intero(Math.floor(m.anno)) });
      const v = m.in_pausa ? t('in_pausa') : t('vel_effettiva', { v: durataLeggibile(m.velocita_effettiva) });
      const lenta = !m.in_pausa && m.velocita_effettiva !== 0
        && Math.abs(m.velocita_effettiva) < 0.8 * Math.abs(m.velocita_richiesta);
      $('#info-sim').title = `${t('lab_relativita')}: ${t(`rel_${m.effetti.relativita}`)} · ${t('lab_schiacciamento')}: ${t(m.effetti.schiacciamento ? 'si' : 'no')} · ${t('lab_maree')}: ${t(m.effetti.maree ? 'si' : 'no')}`;
      const testa = m.regime === 'secolare'
        ? t('sim_info_secolare', { fase: t(`fase_${m.stella.fase}`), eta: etaLeggibile(m.stella.eta_anni) })
        : m.regime === 'sistema' ? t('sim_info_sistema', { nome: m.sistema_esterno, n: m.n_corpi, e: numero(m.errore_energia, 2) })
        : t(m.dissipativo ? 'sim_info_diss' : 'sim_info', { n: m.n_corpi, e: numero(m.errore_energia, 2) });
      $('#info-sim').innerHTML = `${testa} · ${v}`
        + (Object.keys(m.modifiche ?? {}).length || m.eventi?.some((e) => e.tipo === 'collisione') || (m.stella && m.stella.massa_iniziale !== 1)
          ? ` · <span class="modificato">${t('natura_modificato')}</span>` : '')
        + (lenta ? ` · <span class="fuori">${t(m.con_satelliti ? 'sim_lenta_satelliti' : 'sim_lenta')}</span>` : '')
        + (m.dentro_de440 || m.regime === 'secolare' ? '' : ` · <span class="fuori">${t('fuori_de440')}</span>`);
      aggiornaPannello();
      aggiornaMisura();
    }
  } else if (m.tipo === 'errore') {
    sim.preparazione = false;
    if (!sim.attiva) { sim.inCorso = false; $('#info-sim').textContent = ''; }
    aggiornaPulsanti();
    avviso(t(`errore_${m.codice}`));
  }
}

// ---------- esperimenti ----------
// Stato dell'esperimento: effetti fisici, modifiche ai corpi, confronto con il riferimento.
// Le modifiche sono sempre relative ai valori reali e si applicano alla data di partenza.
const EFFETTI_BASE = { relativita: null, schiacciamento: true, maree: true };
const esperimento = { effetti: { ...EFFETTI_BASE }, modifiche: {}, confronto: true, descrizione: null, stella: null, alone: null };
let indiceScenari = [];
let eventiVisti = 0;

function effettiDaInviare() {
  const e = { ...esperimento.effetti };
  if (e.relativita === null) delete e.relativita; // scelta automatica del motore
  return e;
}

function esperimentoAttivo() {
  return Object.keys(esperimento.modifiche).length > 0 || esperimento.stella !== null || esperimento.alone !== null
    || esperimento.effetti.relativita !== null || !esperimento.effetti.schiacciamento || !esperimento.effetti.maree;
}

function scenarioCorrente() {
  return {
    formato: 'planetarium-scenario', versione: 1,
    titolo: esperimento.descrizione?.titolo ?? null,
    descrizione: esperimento.descrizione?.descrizione ?? null,
    data_utc: statoCorrente?.data_utc ?? null,
    satelliti: $('#chk-satelliti').checked,
    effetti: effettiDaInviare(),
    modifiche: esperimento.modifiche,
    stella: esperimento.stella,
    galassia: esperimento.alone === null ? null : { fattore_alone: esperimento.alone },
    confronto: esperimento.confronto,
    velocita: Number($('#velocita').value) * sim.verso,
  };
}

function testoModifica(id, m) {
  const parti = [];
  if (m.massa !== undefined) parti.push(`${t('esp_massa')} × ${numero(m.massa, 4)}`);
  if (m.raggio !== undefined) parti.push(`${t('esp_raggio')} × ${numero(m.raggio, 4)}`);
  if (m.orbita) {
    const o = m.orbita;
    if (o.a_km !== undefined) parti.push(`a = ${perId.get(id).padre === 'sole' ? `${numero(o.a_km / UA_KM, 6)} ${t('ua')}` : `${numero(o.a_km, 6)} km`}`);
    if (o.e !== undefined) parti.push(`e = ${numero(o.e, 4)}`);
    if (o.i_gradi !== undefined) parti.push(`i = ${numero(o.i_gradi, 4)}°`);
  }
  return parti.join(', ');
}

function aggiornaLaboratorio() {
  const e = esperimento.effetti;
  const mod = Object.entries(esperimento.modifiche);
  const opzioniScenari = indiceScenari.map((s, i) => `<option value="${i}">${s.titolo[linguaCorrente()] ?? s.titolo.it}</option>`).join('');
  const descr = esperimento.descrizione?.descrizione;
  $('#laboratorio-contenuto').innerHTML = `
    <p class="nota">${t('lab_intro')}</p>
    ${descr ? `<p class="descrizione-scenario"><strong>${esperimento.descrizione.titolo[linguaCorrente()] ?? ''}</strong><br>${descr[linguaCorrente()] ?? descr.it}</p>` : ''}
    <h3>${t('lab_guidati')}</h3>
    <div class="ap-comandi"><button type="button" id="lab-apophis">${t('ap_bottone')}</button><button type="button" id="lab-kirkwood">${t('kw_bottone')}</button><button type="button" id="lab-g710">${t('g7_bottone')}</button><button type="button" id="lab-p9">${t('p9_bottone')}</button><button type="button" id="lab-collasso">${t('cl_bottone')}</button><button type="button" id="lab-orizzonte">${t('or_bottone')}</button><button type="button" id="lab-formazione">${t('fo_bottone')}</button></div>
    <p class="nota">${t('lab_guidati_nota')}</p>
    <h3>${t('lab_fisica')}</h3>
    <label class="campo-lab"><span>${t('lab_relativita')}</span>
      <select id="lab-rel">
        <option value="">${t('rel_automatica')}</option>
        <option value="completa">${t('rel_completa')}</option>
        <option value="sole">${t('rel_sole')}</option>
        <option value="nessuna">${t('rel_nessuna')}</option>
      </select></label>
    <label class="spunta"><input type="checkbox" id="lab-j2"${e.schiacciamento ? ' checked' : ''}> ${t('lab_schiacciamento')}</label>
    <label class="spunta"><input type="checkbox" id="lab-maree"${e.maree ? ' checked' : ''}> ${t('lab_maree')}</label>
    <p class="nota">${t('lab_fisica_nota')}</p>
    <h3>${t('lab_modifiche')}</h3>
    ${mod.length
      ? `<ul class="modifiche">${mod.map(([id, m]) => `<li><span><strong>${nomeDi(id)}</strong>: ${testoModifica(id, m)}</span><button class="chiudi piccolo" data-togli="${id}" aria-label="${t('esp_togli')}">×</button></li>`).join('')}</ul>`
      : `<p class="nota">${t('lab_nessuna_modifica')}</p>`}
    <h3>${t('lab_stella')}</h3>
    <label class="campo-lab"><span>${t('lab_stella_massa')}</span>
      <input type="number" id="lab-stella" min="0.1" max="${massaStellaMax()}" step="any" value="${esperimento.stella?.massa_iniziale ?? 1}"></label>
    <p class="nota">${t('lab_stella_nota')}</p>
    <h3>${t('lab_galassia')}</h3>
    <label class="campo-lab"><span>${t('lab_alone')}</span>
      <input type="number" id="lab-alone" min="0" max="5" step="any" value="${fattoreAlone()}"></label>
    <p class="nota">${t('lab_alone_nota')}</p>
    <label class="spunta"><input type="checkbox" id="lab-confronto"${esperimento.confronto ? ' checked' : ''}> ${t('lab_confronto')}</label>
    <div class="azioni">
      <button class="primario" id="lab-avvia">${t('lab_avvia')}</button>
      <button id="lab-ripristina">${t('lab_ripristina')}</button>
    </div>
    <h3>${t('lab_scenari')}</h3>
    <div class="riga-scenari"><select id="lab-esempi">${opzioniScenari}</select><button id="lab-carica">${t('lab_carica')}</button></div>
    <div class="azioni">
      <button id="lab-apri">${t('lab_apri')}</button>
      <button id="lab-salva">${t('lab_salva')}</button>
      <button id="lab-python">${t('lab_python')}</button>
    </div>
    <p class="nota">${t('lab_python_nota')}</p>`;
  $('#lab-apophis').onclick = () => { chiudiLaboratorio(); apriApophis(); };
  $('#lab-kirkwood').onclick = () => { chiudiLaboratorio(); apriKirkwood(); };
  $('#lab-g710').onclick = () => { chiudiLaboratorio(); apriGliese710(); };
  $('#lab-p9').onclick = () => { chiudiLaboratorio(); apriPianetaNove(); };
  $('#lab-collasso').onclick = () => { chiudiLaboratorio(); apriCollasso(); };
  $('#lab-orizzonte').onclick = () => { chiudiLaboratorio(); apriOrizzonte(); };
  $('#lab-formazione').onclick = () => { chiudiLaboratorio(); apriFormazione(); };
  $('#lab-rel').value = e.relativita ?? '';
  $('#lab-rel').onchange = (ev) => { esperimento.effetti.relativita = ev.target.value || null; segnaEsperimento(); };
  $('#lab-j2').onchange = (ev) => { esperimento.effetti.schiacciamento = ev.target.checked; segnaEsperimento(); };
  $('#lab-maree').onchange = (ev) => { esperimento.effetti.maree = ev.target.checked; segnaEsperimento(); };
  $('#lab-confronto').onchange = (ev) => { esperimento.confronto = ev.target.checked; };
  $('#lab-stella').onchange = (ev) => {
    const m = Number(ev.target.value);
    if (!(m >= 0.1 && m <= massaStellaMax())) { avviso(t('errore_stella_non_valida')); ev.target.value = esperimento.stella?.massa_iniziale ?? 1; return; }
    esperimento.stella = m === 1 ? null : { massa_iniziale: m };
    segnaEsperimento();
  };
  $('#lab-alone').onchange = (ev) => {
    const f = Number(ev.target.value);
    if (ev.target.value === '' || !(f >= 0 && f <= 5)) { avviso(t('errore_fattore_alone_non_valido')); ev.target.value = fattoreAlone(); return; }
    esperimento.alone = f === 1 ? null : f;
    segnaEsperimento();
    caricaGalassia();
  };
  $('#laboratorio-contenuto').querySelectorAll('[data-togli]').forEach((b) => {
    b.onclick = () => { delete esperimento.modifiche[b.dataset.togli]; aggiornaLaboratorio(); segnaEsperimento(); aggiornaEsperimentoCorpo(true); };
  });
  $('#lab-avvia').onclick = () => avviaSimulazione(statoCorrente.data_utc, true);
  $('#lab-ripristina').onclick = () => {
    esperimento.effetti = { ...EFFETTI_BASE };
    esperimento.modifiche = {};
    esperimento.stella = null;
    esperimento.descrizione = null;
    const aloneCambiato = esperimento.alone !== null;
    esperimento.alone = null;
    if (aloneCambiato) caricaGalassia();
    aggiornaLaboratorio();
    segnaEsperimento();
    aggiornaEsperimentoCorpo(true);
    if (sim.attiva) avviaSimulazione(statoCorrente.data_utc, sim.inCorso);
  };
  $('#lab-carica').onclick = async () => {
    const voce = indiceScenari[Number($('#lab-esempi').value)];
    if (!voce) return;
    try {
      const r = await fetch(`scenari/${voce.file}`);
      applicaScenario(await r.json());
    } catch { avviso(t('errore_scenario_non_valido')); }
  };
  $('#lab-apri').onclick = () => $('#lab-file').click();
  $('#lab-salva').onclick = () => scarica('planetarium_scenario.json', JSON.stringify(scenarioCorrente(), null, 2), 'application/json');
  $('#lab-python').onclick = esportaPython;
}

// pulsante della barra evidenziato quando l'esperimento si discosta dalla fisica reale
function segnaEsperimento() {
  $('#btn-lab').classList.toggle('esperimento', esperimentoAttivo());
}

function apriLaboratorio() {
  if (modoMisura) chiudiMisura();
  $('#laboratorio').hidden = false;
  $('#btn-lab').classList.add('attivo');
  aggiornaLaboratorio();
}

function chiudiLaboratorio() {
  $('#laboratorio').hidden = true;
  $('#btn-lab').classList.remove('attivo');
}

function applicaScenario(sc) {
  if (!sc || sc.formato !== 'planetarium-scenario' || sc.versione !== 1) { avviso(t('errore_scenario_non_valido')); return; }
  esperimento.effetti = { ...EFFETTI_BASE, ...(sc.effetti ?? {}) };
  if (esperimento.effetti.relativita === undefined) esperimento.effetti.relativita = null;
  esperimento.modifiche = sc.modifiche ?? {};
  esperimento.stella = sc.stella?.massa_iniziale && sc.stella.massa_iniziale !== 1 ? { massa_iniziale: sc.stella.massa_iniziale } : null;
  esperimento.confronto = sc.confronto ?? true;
  const alone = sc.galassia?.fattore_alone;
  const nuovoAlone = typeof alone === 'number' && alone >= 0 && alone <= 5 && alone !== 1 ? alone : null;
  if (nuovoAlone !== esperimento.alone) { esperimento.alone = nuovoAlone; caricaGalassia(); }
  esperimento.descrizione = sc.titolo ? { titolo: sc.titolo, descrizione: sc.descrizione } : null;
  $('#chk-satelliti').checked = !!sc.satelliti;
  if (sc.velocita) {
    sim.verso = sc.velocita < 0 ? -1 : 1;
    const v = Math.abs(sc.velocita);
    const vicina = VELOCITA.reduce((a, b) => (Math.abs(Math.log(b[1] / v)) < Math.abs(Math.log(a[1] / v)) ? b : a));
    $('#velocita').value = String(vicina[1]);
  }
  aggiornaLaboratorio();
  segnaEsperimento();
  aggiornaEsperimentoCorpo(true);
  avviaSimulazione(sc.data_utc ?? statoCorrente.data_utc, false);
  if (sc.vista === 'galassia') vediGalassia();
}

function scarica(nome, testo, tipo) {
  const url = URL.createObjectURL(new Blob([testo], { type: tipo }));
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function esportaPython() {
  avviso(t('lab_python_in_corso'));
  try {
    const r = await richiesta('esporta_python', { scenario: scenarioCorrente(), lingua: linguaCorrente() });
    scarica(r.nome_file, JSON.stringify(r.notebook, null, 1), 'application/x-ipynb+json');
  } catch (e) {
    avviso(messaggioErrore(e));
  }
}

// Sezione "Esperimento" del pannello del corpo: costruita solo quando cambia il corpo
// selezionato o dopo un'applicazione, cosi' non si cancella mentre si scrive.
function campoNumero(id, etichetta, valore, extra = '') {
  return `<label class="campo-esp"><span>${etichetta}</span><input type="number" step="any" id="${id}" value="${valore}" data-originale="${valore}"${extra}></label>`;
}

function aggiornaEsperimentoCorpo(forza = false) {
  const contenitore = $('#pannello .esperimento-corpo');
  const id = scena?.selezionato;
  if (!contenitore || !id) return;
  if (!forza && contenitore.dataset.id === id) return;
  contenitore.dataset.id = id;
  const c = perId.get(id);
  const m = esperimento.modifiche[id] ?? {};
  const s = statoCorrente?.corpi.find((x) => x.id === id);
  let orbita = '';
  if (c.padre && (s?.orbita || m.orbita)) {
    const o = s?.orbita;
    const inUA = c.padre === 'sole';
    const aKm = m.orbita?.a_km ?? o?.a_km;
    const a = aKm === undefined ? '' : inUA ? +(aKm / UA_KM).toFixed(7) : +aKm.toFixed(1);
    const e = m.orbita?.e ?? (o ? +o.e.toFixed(6) : '');
    const i = m.orbita?.i_gradi ?? (o ? +o.i_gradi.toFixed(5) : '');
    const piano = o?.piano ?? (c.padre === 'sole' || id === 'luna' ? 'eclittica' : `equatore_${c.padre}`);
    orbita = `
      <p class="nota">${t('esp_orbita_attorno', { p: t(`attorno_${c.padre}`), piano: testoPiano(piano) })}</p>
      ${campoNumero('esp-a', `${t('orb_a')} (${inUA ? t('ua') : 'km'})`, a, ' min="0"')}
      ${campoNumero('esp-e', t('orb_e'), e, ' min="0" max="0.99"')}
      ${campoNumero('esp-i', `${t('orb_i')} (°)`, i, ' min="0" max="180"')}`;
  }
  contenitore.innerHTML = `
    <h3>${t('esp_titolo')}</h3>
    <div class="campi-esp">
      ${campoNumero('esp-massa', `${t('esp_massa')} ×`, m.massa ?? 1, ' min="0"')}
      ${campoNumero('esp-raggio', `${t('esp_raggio')} ×`, m.raggio ?? 1, ' min="0.001"')}
      ${orbita}
    </div>
    <div class="azioni">
      <button class="primario" id="esp-applica">${t('esp_applica')}</button>
      ${esperimento.modifiche[id] ? `<button id="esp-togli">${t('esp_togli')}</button>` : ''}
    </div>
    <p class="nota">${t('esp_nota')}</p>`;
  $('#esp-applica').onclick = () => applicaEsperimentoCorpo(id);
  if ($('#esp-togli')) {
    $('#esp-togli').onclick = () => {
      delete esperimento.modifiche[id];
      dopoModifica(id);
    };
  }
}

function applicaEsperimentoCorpo(id) {
  const c = perId.get(id);
  const leggi = (sel) => {
    const el = $(sel);
    if (!el) return { valore: undefined, cambiato: false };
    const v = el.value.trim() === '' ? NaN : Number(el.value);
    return { valore: v, cambiato: el.value !== el.dataset.originale };
  };
  const m = {};
  const massa = leggi('#esp-massa');
  const raggio = leggi('#esp-raggio');
  if (!(massa.valore >= 0 && massa.valore <= 1e6) || !(raggio.valore >= 0.001 && raggio.valore <= 1000)) { avviso(t('errore_modifica_non_valida')); return; }
  if (massa.valore !== 1) m.massa = massa.valore;
  if (raggio.valore !== 1) m.raggio = raggio.valore;
  const prima = esperimento.modifiche[id]?.orbita ?? {};
  const orbita = {};
  const a = leggi('#esp-a');
  const e = leggi('#esp-e');
  const i = leggi('#esp-i');
  // un elemento orbitale entra nell'esperimento solo se cambiato o gia' modificato
  if (a.cambiato || prima.a_km !== undefined) {
    if (!(a.valore > 0)) { avviso(t('errore_modifica_non_valida')); return; }
    orbita.a_km = c.padre === 'sole' ? a.valore * UA_KM : a.valore;
  }
  if (e.cambiato || prima.e !== undefined) {
    if (!(e.valore >= 0 && e.valore <= 0.99)) { avviso(t('errore_modifica_non_valida')); return; }
    orbita.e = e.valore;
  }
  if (i.cambiato || prima.i_gradi !== undefined) {
    if (!(i.valore >= 0 && i.valore <= 180)) { avviso(t('errore_modifica_non_valida')); return; }
    orbita.i_gradi = i.valore;
  }
  if (Object.keys(orbita).length) m.orbita = orbita;
  if (Object.keys(m).length) esperimento.modifiche[id] = m; else delete esperimento.modifiche[id];
  dopoModifica(id);
}

function dopoModifica(id) {
  esperimento.descrizione = null;
  segnaEsperimento();
  if (!$('#laboratorio').hidden) aggiornaLaboratorio();
  // riparte dalla data mostrata; in pausa se la simulazione non era in corso
  avviaSimulazione(statoCorrente.data_utc, sim.inCorso);
  const contenitore = $('#pannello .esperimento-corpo');
  if (contenitore) contenitore.dataset.id = '';
  setTimeout(() => aggiornaEsperimentoCorpo(true), 0);
  scena.selezionato = id;
}

function testoPiano(piano) {
  if (piano === 'cielo') return t('piano_cielo');
  return piano === 'eclittica' ? t('piano_eclittica') : t('piano_equatore', { p: nomeDi(piano.replace('equatore_', '')) });
}

// ---------- pannello del corpo selezionato ----------
function riga(etichetta, valore, fonte = '') {
  return `<tr><th>${etichetta}</th><td>${valore}</td>${fonte ? `<td class="fonte">${fonte}</td>` : '<td></td>'}</tr>`;
}

function distanza(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
}

function seleziona(id) {
  if (modoMisura) { sceltaMisura(id); return; }
  scena.selezionato = id;
  aggiornaPannello();
}

function aggiornaPannello() {
  const id = scena?.selezionato;
  const pannello = $('#pannello');
  // un pannello nascosto va ridisegnato quando si riapre
  if (pannello.hidden) pannello.dataset.id = '';
  if (!id || !statoCorrente) { pannello.hidden = true; return; }
  if (id.startsWith('stella:')) { pannelloStella(Number(id.slice(7))); return; }
  if (id.startsWith('gaia:')) { pannelloStella(Number(id.slice(5)), true); return; }
  if (id === 'galassia:centro') { pannelloGalassia(); return; }
  if (id.startsWith('gruppo:')) { pannelloGruppo(id); return; }
  if (id === 'cosmo:universo') { pannelloCosmo(); return; }
  if (id.startsWith('pc:')) { pannelloPiccolo(id); return; }
  if (id.startsWith('bn:')) { pannelloBucoNero(id); return; }
  if (id.startsWith('neb:')) { pannelloNebulosa(id); return; }
  if (id.startsWith('eso:')) { pannelloEsterno(id); return; }
  const c = perId.get(id);
  const s = statoCorrente.corpi.find((x) => x.id === id);
  if (!s) {
    pannello.dataset.id = '';
    const assorbito = statoCorrente.eventi?.find((e) => e.assorbito === id);
    const motivo = assorbito?.tipo === 'inglobato' ? t('corpo_inglobato')
      : assorbito ? t('corpo_assorbito', { b: nomeDi(assorbito.corpo) }) : t('solo_con_satelliti');
    pannello.innerHTML = `<header><h2>${nomeDi(id)}</h2><button class="chiudi" aria-label="${t('chiudi')}">×</button></header><p class="nota">${motivo}</p>`;
    pannello.hidden = false;
    pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; };
    return;
  }
  const sole = statoCorrente.corpi.find((x) => x.id === 'sole');
  const terra = statoCorrente.corpi.find((x) => x.id === 'terra');
  const d = c.derivati;
  const f = c.fonti;
  let righe = '';
  righe += riga(t('gm'), `${numero(c.gm, 9)} km³/s²`, f.gm);
  if (c.gm_sistema) righe += riga(t('gm_sistema'), `${numero(c.gm_sistema, 9)} km³/s²`, f.gm);
  righe += riga(t('massa'), `${numero(d.massa_kg, 5)} kg`, t('derivato_gm'));
  if (c.tipo === 'satellite') {
    righe += riga(t('raggio_medio'), `${numero(c.r_medio, 5)} km`, f.raggi);
  } else {
    righe += riga(t('raggio_eq'), `${intero(c.r_eq)} km`, f.raggi);
    righe += riga(t('raggio_pol'), `${intero(c.r_pol)} km`, f.raggi);
    righe += riga(t('schiacciamento'), numero(d.schiacciamento, 3), t('derivato'));
  }
  righe += riga(t('gravita'), `${numero(d.gravita_superficiale_m_s2, 4)} m/s²`, t('derivato'));
  righe += riga(t('fuga'), `${numero(d.velocita_fuga_km_s, 4)} km/s`, t('derivato'));
  righe += riga(t('densita'), `${intero(d.densita_kg_m3)} kg/m³`, t('derivato'));
  if (c.rot_h) {
    const ore = Math.abs(c.rot_h);
    righe += riga(t('rotazione'), `${numero(ore, 6)} h${c.rot_h < 0 ? ` (${t('retrograda')})` : ''}`, f.rotazione);
  }
  let esperimentoRighe = '';
  if (s.modificato && s.gm !== undefined) {
    const gm = s.gm;
    const r = s.raggio_km;
    const g = gm / (r * r) * 1000;
    esperimentoRighe += riga(t('gm'), `${numero(gm, 9)} km³/s²`, t('esp_ricavato'));
    esperimentoRighe += riga(t('massa'), `${numero(gm * 1e9 / G_SI, 5)} kg`, t('esp_ricavato'));
    esperimentoRighe += riga(t(c.tipo === 'satellite' ? 'raggio_medio' : 'raggio_eq'), `${numero(r, 6)} km`, t('esp_ricavato'));
    esperimentoRighe += riga(t('gravita'), `${numero(g, 4)} m/s²`, t('derivato'));
    esperimentoRighe += riga(t('fuga'), `${numero(Math.sqrt(2 * gm / r), 4)} km/s`, t('derivato'));
    esperimentoRighe += riga(t('densita'), `${intero(gm * 1e9 / G_SI / (4 / 3 * Math.PI * (r * 1000) ** 3))} kg/m³`, t('derivato'));
  }
  let orbitaRighe = '';
  if (s.orbita) {
    const o = s.orbita;
    const inUA = c.padre === 'sole';
    orbitaRighe += riga(t('orb_a'), inUA ? `${numero(o.a_km / UA_KM, 7)} ${t('ua')}` : `${numero(o.a_km, 7)} km`, t('orb_osculante'));
    orbitaRighe += riga(t('orb_e'), numero(o.e, 5), t('orb_osculante'));
    orbitaRighe += riga(t('orb_i'), `${numero(o.i_gradi, 5)}°`, testoPiano(o.piano));
    orbitaRighe += riga(t('orb_periodo'), o.periodo_g > 730 ? `${numero(o.periodo_g / 365.25, 6)} ${t('u_anno_pl')}` : `${numero(o.periodo_g, 6)} ${t('u_giorno_pl')}`, t('orb_kepler'));
  } else if (c.padre && statoCorrente.corpi.some((x) => x.id === c.padre)) {
    orbitaRighe += riga(t('orb_a'), t('orb_non_legata'));
  }
  const rif = statoCorrente.riferimento?.find((x) => x.id === id);
  if (rif) orbitaRighe += riga(t('dist_riferimento'), `${numero(distanza(s.pos_km, rif.pos_km), 6)} km`, t('lab_confronto_breve'));
  let stellaRighe = '';
  const st = statoCorrente.stella;
  if (id === 'sole' && st) {
    const RSOLE_UA = 695700 / UA_KM;
    stellaRighe += riga(t('stella_eta'), etaLeggibile(st.eta_anni), nomeModello());
    stellaRighe += riga(t('stella_fase'), t(`fase_${st.fase}`), nomeModello());
    stellaRighe += riga(t('stella_massa_iniziale'), `${numero(st.massa_iniziale, 4)} M☉`, st.massa_iniziale === 1 ? t('stella_sole') : t('esp_ricavato'));
    stellaRighe += riga(t('stella_massa'), `${numero(st.massa, 5)} M☉`, nomeModello());
    stellaRighe += riga(t('stella_luminosita'), `${numero(st.luminosita, 4)} L☉`, nomeModello());
    stellaRighe += riga(t('stella_teff'), `${intero(st.teff)} K`, nomeModello());
    stellaRighe += riga(t('stella_raggio'), `${numero(st.raggio, 4)} R☉ (${numero(st.raggio * RSOLE_UA, 3)} ${t('ua')})`, nomeModello());
    if (st.fine_sequenza_principale && st.eta_anni < st.fine_sequenza_principale) {
      stellaRighe += riga(t('stella_resta_sp'), etaLeggibile(st.fine_sequenza_principale - st.eta_anni), nomeModello());
    }
    const za = st.zona_abitabile;
    stellaRighe += za
      ? riga(t('za_conservativa'), `${numero(za.conservativa_ua[0], 3)} – ${numero(za.conservativa_ua[1], 3)} ${t('ua')}`, za.fonte)
        + riga(t('za_ottimistica'), `${numero(za.ottimistica_ua[0], 3)} – ${numero(za.ottimistica_ua[1], 3)} ${t('ua')}`, za.fonte)
      : riga(t('zona_abitabile'), t('za_fuori_validita'), 'Kopparapu et al. 2014');
  }
  // durante la simulazione le posizioni vengono dal calcolo, non da DE440
  const fontePos = statoCorrente.regime ? t('fonte_simulazione') : f.posizione;
  let posizione = '';
  if (id !== 'sole' && sole) posizione += riga(t('dist_sole'), `${numero(distanza(s.pos_km, sole.pos_km) / UA_KM, 7)} ${t('ua')}`, fontePos);
  if (id !== 'terra' && terra) posizione += riga(t('dist_terra'), `${numero(distanza(s.pos_km, terra.pos_km), 9)} km`, fontePos);
  if (c.tipo === 'satellite') {
    const pp = statoCorrente.corpi.find((x) => x.id === c.padre);
    if (pp) posizione += riga(t('dist_pianeta', { p: nomeDi(c.padre) }), `${numero(distanza(s.pos_km, pp.pos_km), 7)} km`, fontePos);
  }
  if (id !== 'sole' && sole) {
    const vr = [0, 1, 2].map((i) => s.vel_km_s[i] - sole.vel_km_s[i]);
    posizione += riga(t('velocita_elio'), `${numero(Math.hypot(...vr), 5)} km/s`, fontePos);
  }
  const natura = s.modificato
    ? `<span class="natura modificato">${t('natura_modificato')}</span>`
    : `<span class="natura misurato">${t('natura_misurato')}</span>`;
  // la parte dei dati si ridisegna; la sezione dell'esperimento resta finche' non cambia il corpo
  let dati = pannello.querySelector('.dati-corpo');
  if (!dati || pannello.dataset.id !== id) {
    pannello.innerHTML = '<div class="dati-corpo"></div><section class="esperimento-corpo"></section>';
    pannello.dataset.id = id;
    dati = pannello.querySelector('.dati-corpo');
  }
  dati.innerHTML = `
    <header>
      <span class="punto grande" style="background:${c.colore}"></span>
      <div><h2>${nomeDi(id)}</h2><p class="tipo">${t(`tipo_${c.tipo}`)} · ${natura}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button>
    </header>
    ${(s.baricentro ?? c.baricentro) ? `<p class="nota">${t('nota_baricentro')}</p>` : ''}
    ${c.solo_simulazione ? `<p class="nota">${t('nota_satellite', { sol: c.soluzione })}</p>` : ''}
    <h3>${t('sezione_fisica')}</h3>
    <table>${righe}</table>
    ${stellaRighe ? `<h3>${t('sezione_stella')}</h3><table>${stellaRighe}</table><p class="nota">${t('nota_stella')}</p>` : ''}
    ${esperimentoRighe ? `<h3>${t('sezione_esperimento')}</h3><table>${esperimentoRighe}</table>` : ''}
    ${orbitaRighe ? `<h3>${t('sezione_orbita', { p: t(`attorno_${c.padre}`) })}</h3><table>${orbitaRighe}</table>` : ''}
    <h3>${t('sezione_posizione')}</h3>
    <table>${posizione}</table>
    <h3>${t('sezione_superficie')}</h3>
    ${c.mappa
      ? `<p class="nota"><span class="natura ${c.mappa.natura}">${t(`mappa_${c.mappa.natura}`)}</span> ${t(`mappa_${c.mappa.natura}_testo`)}<br>${t('fonte')}: ${c.mappa.fonte}${c.mappa.anelli ? `<br>${t('anelli')}: ${c.mappa.anelli.fonte}` : ''}</p>`
      : `<p class="nota">${t('mappa_assente')}</p>`}
    <button class="primario" id="pannello-centra">${t('centra')}</button>`;
  pannello.hidden = false;
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; };
  $('#pannello-centra').onclick = () => scena.centra(id);
  aggiornaEsperimentoCorpo();
}


// ---------- stelle del vicinato ----------
const FONTI_STELLA = { gcns: 'Gaia EDR3 · GCNS', hyg: 'Hipparcos · HYG v4.1', archivio_esopianeti: 'NASA Exoplanet Archive', gaia_dr3: 'Gaia DR3' };
const ANNO_LUCE_PER_PC = PARSEC_KM / ANNO_LUCE_KM;

function testoMassaPianeta(p) {
  if (p.massa_terre === null) return t('nd');
  const tipo = p.tipo_massa === 'Msini' ? ` (${t('massa_minima')})` : '';
  return `${numero(p.massa_terre, 4)}${tipo}`;
}

function testoRiferimento(rif) {
  if (!rif) return '';
  return rif.url ? `<a href="${rif.url}" target="_blank" rel="noopener">${rif.testo}</a>` : rif.testo;
}

function tabellaPianeti(sistema) {
  const righe = sistema.pianeti.map((p) => `<tr><td>${p.nome}</td><td>${p.periodo_g ? numero(p.periodo_g, 6) : t('nd')}</td><td>${p.a_ua ? numero(p.a_ua, 4) : t('nd')}</td><td>${testoMassaPianeta(p)}</td><td>${p.raggio_terre ? numero(p.raggio_terre, 3) : t('nd')}</td><td>${p.scoperta ? intero(p.scoperta) : t('nd')}</td></tr>`).join('');
  const riferimenti = [...new Map(sistema.pianeti.filter((p) => p.riferimento).map((p) => [p.riferimento.testo, p.riferimento])).values()];
  return `<table class="dati compatta">
      <tr><th>${t('col_pianeta')}</th><th>${t('col_periodo')}</th><th>a (${t('ua')})</th><th>${t('col_massa_terre')}</th><th>${t('col_raggio_terre')}</th><th>${t('col_scoperta')}</th></tr>
      ${righe}</table>
    <p class="nota">${t('fonte')}: NASA Exoplanet Archive, ${t('tabella_pscomppars')}. ${t('riferimenti_periodi')}: ${riferimenti.map(testoRiferimento).join('; ')}</p>`;
}

async function pannelloStella(i, gaia = false) {
  const pannello = $('#pannello');
  const id = gaia ? `gaia:${i}` : `stella:${i}`;
  const schede = gaia ? schedeGaia : schedeStelle;
  const [campoStella, locale] = scena.campoDi(id);
  if (pannello.dataset.id === id) return;
  pannello.dataset.id = id;
  pannello.hidden = false;
  const testa = () => `<header>
      <span class="punto grande" style="background:${campoStella?.coloreCss(locale) ?? '#fff'}"></span>
      <div><h2>${nomeDi(id)}</h2><p class="tipo">${t(gaia ? 'tipo_stella_galassia' : 'tipo_stella_vicinato')}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>`;
  const chiudi = () => { pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; }; };
  let s = schede.get(i);
  if (!s) {
    pannello.innerHTML = `${testa()}<p class="nota">${t('caricamento')}</p>`;
    chiudi();
    try { s = await richiesta(gaia ? 'stella_gaia' : 'stella', { indice: i }); } catch (e) {
      if (scena.selezionato === id) { pannello.innerHTML = `${testa()}<p class="nota">${messaggioErrore(e)}</p>`; chiudi(); }
      return;
    }
    schede.set(i, s);
    if (scena.selezionato !== id) return;
  }
  const fonte = FONTI_STELLA[s.fonte];
  let ident = '';
  if (s.gaia_dr3) ident += riga('Gaia DR3', s.gaia_dr3);
  if (s.hip) ident += riga('HIP', s.hip);
  if (s.hd) ident += riga('HD', s.hd);
  if (s.gliese) ident += riga('Gliese', s.gliese);
  let dist = riga(t('st_distanza'), `${numero(s.distanza_pc, 6)} pc · ${numero(s.distanza_pc * ANNO_LUCE_PER_PC, 6)} ${t('anni_luce')}`, fonte);
  if (s.parallasse_mas !== undefined && s.parallasse_mas !== null) {
    dist += riga(t('st_parallasse'), `${numero(s.parallasse_mas, 7)} ± ${numero(s.parallasse_errore_mas, 2)} mas`, fonte);
  }
  if (s.pmra_mas_anno !== undefined && s.pmra_mas_anno !== null) {
    dist += riga(t('st_moto_proprio'), `${numero(Math.hypot(s.pmra_mas_anno, s.pmdec_mas_anno), 5)} mas/${t('u_anno')} (μα* ${numero(s.pmra_mas_anno, 5)}, μδ ${numero(s.pmdec_mas_anno, 5)})`, fonte);
  }
  if (s.vr_km_s !== undefined && s.vr_km_s !== null) dist += riga(t('st_vr'), `${numero(s.vr_km_s, 4)} km/s`, s.vr_fonte === 'hyg' ? FONTI_STELLA.hyg : fonte);
  if (s.moto) {
    const v = Math.hypot(...s.vel_pc_anno) * PARSEC_KM / (365.25 * 86400);
    dist += riga(t('st_velocita'), `${numero(v, 4)} km/s`, s.vr_misurata ? t('derivato') : t('st_senza_vr'));
  } else {
    dist += riga(t('st_velocita'), t('st_senza_moto'));
  }
  let foto = '';
  if (s.magnitudine !== null) foto += riga(t('st_mag'), `${numero(s.magnitudine, 4)} (${s.banda})`, fonte);
  if (s.magnitudine_assoluta !== null) foto += riga(t('st_mag_ass'), `${numero(s.magnitudine_assoluta, 4)} (${s.banda})`, t('derivato'));
  if (s.bp_rp !== null) foto += riga('BP − RP', numero(s.bp_rp, 4), fonte);
  if (s.teff_k !== null) foto += riga(t('st_teff'), `${intero(s.teff_k)} K`, s.fonte === 'archivio_esopianeti' ? 'NASA Exoplanet Archive' : t(temperaturaColore === 'mamajek' ? 'teff_dal_colore' : 'teff_dal_colore_rel'));
  if (s.tipo_spettrale) foto += riga(t('st_tipo_spettrale'), s.tipo_spettrale, 'HYG v4.1');
  if (s.prob_nana_bianca !== undefined && s.prob_nana_bianca !== null && s.prob_nana_bianca > 0.5) {
    foto += riga(t('st_nana_bianca'), `p = ${numero(s.prob_nana_bianca, 3)}`, 'GCNS');
  }
  let pianeti = '';
  if (s.sistema) {
    const st = s.sistema.stella;
    let righeSt = '';
    if (st.massa) righeSt += riga(t('stella_massa'), `${numero(st.massa, 4)} M☉`, 'NASA Exoplanet Archive');
    if (st.raggio) righeSt += riga(t('stella_raggio'), `${numero(st.raggio, 4)} R☉`, 'NASA Exoplanet Archive');
    if (st.teff_k) righeSt += riga(t('stella_teff'), `${intero(st.teff_k)} K`, 'NASA Exoplanet Archive');
    if (st.eta_gyr) righeSt += riga(t('stella_eta'), `${numero(st.eta_gyr, 3)} ${t('u_miliardo_pl')}`, 'NASA Exoplanet Archive');
    pianeti = `<h3>${t('sezione_pianeti', { n: s.sistema.pianeti.length })}</h3>
      ${righeSt ? `<table>${righeSt}</table>` : ''}
      ${tabellaPianeti(s.sistema)}
      <button class="primario" id="pannello-apri-sistema">${t('apri_sistema')}</button>`;
  }
  pannello.innerHTML = `${testa()}
    <p class="tipo"><span class="natura misurato">${t('natura_misurato')}</span> ${fonte}</p>
    ${ident ? `<h3>${t('sezione_identificativi')}</h3><table>${ident}</table>` : ''}
    <h3>${t('sezione_distanza_moto')}</h3><table>${dist}</table>
    <h3>${t('sezione_fotometria')}</h3><table>${foto}</table>
    ${pianeti}
    <p class="nota">${t(gaia ? 'nota_stella_galassia' : 'nota_stella_vicinato')}</p>
    <button id="pannello-centra">${t('vai_stella')}</button>`;
  chiudi();
  $('#pannello-centra').onclick = () => scena.centra(id);
  if ($('#pannello-apri-sistema')) $('#pannello-apri-sistema').onclick = () => apriSistema(s.sistema.nome);
}

// ---------- sistemi extrasolari ----------
function colorePianeta(c) {
  // colore di disegno secondo il raggio: roccioso, intermedio, gigante (nessuna mappa misurata)
  const r = c.archivio?.raggio_terre;
  if (!r) return '#b8b8c0';
  return r < 1.6 ? '#c2a68a' : r < 4 ? '#8fb7cf' : '#d8bd8e';
}

function apriSistema(nome) {
  if (modoMisura) chiudiMisura();
  if (!flusso) return;
  sim.preparazione = true;
  scena.azzeraScie();
  const data = statoCorrente?.data_utc ?? null;
  flusso.invia('velocita', { giorni_al_secondo: velocitaScelta() });
  flusso.invia('avvia', { data_utc: data, sistema_esterno: nome, riprendi: false });
  sim.inCorso = false;
  aggiornaPulsanti();
}

function rimuoviEsterni() {
  if (!esterno) return;
  scena.rimuoviCorpi((id) => id.startsWith('eso:'));
  for (const id of [...perId.keys()]) if (id.startsWith('eso:')) perId.delete(id);
  scena.idLuce = 'sole';
  campo?.nascondi(null);
  esterno = null;
  $('#btn-ritorno').hidden = true;
  preparaRicerca();
}

function entraSistema(m) {
  if (esterno?.nome === m.sistema_esterno) { scena.azzeraScie(); return; }
  rimuoviEsterni();
  const indice = indiceSistema.get(m.sistema_esterno);
  esterno = { nome: m.sistema_esterno, catalogo: m.catalogo, indice, scheda: schedeStelle.get(indice) ?? null };
  if (!esterno.scheda && indice !== undefined) {
    richiesta('stella', { indice }).then((s) => { schedeStelle.set(indice, s); if (esterno?.indice === indice) esterno.scheda = s; }).catch(() => {});
  }
  const voci = m.catalogo.map((c) => ({
    ...c, r_pol: c.r_eq,
    colore: c.tipo === 'stella' ? (indice !== undefined && campo ? campo.coloreCss(indice) : '#fff4ea') : colorePianeta(c),
  }));
  for (const c of voci) perId.set(c.id, c);
  scena.creaCorpi(voci, nomeDi);
  scena.idLuce = voci[0].id;
  campo?.nascondi(indice ?? null);
  scena.impostaStella(null);
  // inquadratura: tutto il sistema, fino a tre volte l'orbita piu' larga
  const aMax = Math.max(...voci.slice(1).map((c) => c.archivio?.a_ua ?? 0), 0.02);
  centraDopo = [voci[0].id, Math.max(aMax * UA_KM * 3, voci[0].r_eq * 8)];
  scena.selezionato = voci[0].id;
  $('#btn-ritorno').hidden = false;
  if (modoMisura) chiudiMisura();
  preparaRicerca();
}

async function tornaAlSistemaSolare() {
  // si torna alla data raggiunta, se e' dentro l'intervallo di DE440; altrimenti ad adesso
  const iv = infoMotore.intervallo;
  const jd = statoCorrente?.jd_tdb;
  const data = jd >= iv.jd_tdb_inizio && jd <= iv.jd_tdb_fine ? statoCorrente.data_utc : null;
  fermaSimulazione();
  rimuoviEsterni();
  scena.selezionato = null;
  $('#pannello').hidden = true;
  $('#pannello').dataset.id = '';
  await vaiAllaData(data);
  scena.centra('sole', true, 9e8);
}

// il Sistema Solare visto da circa 80 UA: tutti i pianeti fino a Nettuno nell'inquadratura
async function vediSistemaSolare() {
  if (esterno) { await tornaAlSistemaSolare(); }
  scena.selezionato = null;
  $('#pannello').hidden = true;
  $('#pannello').dataset.id = '';
  scena.centra('sole', true, 1.2e10);
}

function pannelloEsterno(id) {
  const pannello = $('#pannello');
  const c = perId.get(id);
  const s = statoCorrente?.corpi.find((x) => x.id === id);
  if (!c || !s || !esterno) { pannello.hidden = true; return; }
  const stella = statoCorrente.corpi.find((x) => x.id === esterno.catalogo[0].id);
  const sch = esterno.scheda;
  let righe = '';
  let orbita = '';
  if (c.tipo === 'stella') {
    const st = sch?.sistema?.stella ?? {};
    if (st.massa) righe += riga(t('stella_massa'), `${numero(st.massa, 4)} M☉`, 'NASA Exoplanet Archive');
    if (st.raggio) righe += riga(t('stella_raggio'), `${numero(st.raggio, 4)} R☉`, 'NASA Exoplanet Archive');
    if (st.teff_k) righe += riga(t('stella_teff'), `${intero(st.teff_k)} K`, 'NASA Exoplanet Archive');
    if (st.eta_gyr) righe += riga(t('stella_eta'), `${numero(st.eta_gyr, 3)} ${t('u_miliardo_pl')}`, 'NASA Exoplanet Archive');
    if (sch) righe += riga(t('st_distanza'), `${numero(sch.distanza_pc, 6)} pc · ${numero(sch.distanza_pc * ANNO_LUCE_PER_PC, 6)} ${t('anni_luce')}`, FONTI_STELLA[sch.fonte]);
  } else {
    const p = c.archivio;
    if (p.periodo_g) righe += riga(t('orb_periodo'), `${numero(p.periodo_g, 8)} ${t('u_giorno_pl')}`, 'NASA Exoplanet Archive');
    if (p.a_ua) righe += riga(t('orb_a'), `${numero(p.a_ua, 5)} ${t('ua')}`, 'NASA Exoplanet Archive');
    if (p.e !== null) righe += riga(t('orb_e'), numero(p.e, 4), 'NASA Exoplanet Archive');
    if (p.i_gradi !== null) righe += riga(t('orb_i'), `${numero(p.i_gradi, 5)}°`, t('piano_cielo'));
    righe += riga(t('col_massa_terre'), p.massa_terre !== null ? testoMassaPianeta(p) : t('massa_assente'), 'NASA Exoplanet Archive');
    if (p.raggio_terre) righe += riga(t('col_raggio_terre'), numero(p.raggio_terre, 4), 'NASA Exoplanet Archive');
    if (p.scoperta) righe += riga(t('col_scoperta'), `${intero(p.scoperta)}${p.metodo ? ` · ${p.metodo}` : ''}`, 'NASA Exoplanet Archive');
    if (p.riferimento) righe += riga(t('riferimento'), testoRiferimento(p.riferimento));
    if (s.orbita) {
      const o = s.orbita;
      orbita += riga(t('orb_a'), `${numero(o.a_km / UA_KM, 7)} ${t('ua')}`, t('orb_osculante'));
      orbita += riga(t('orb_e'), numero(o.e, 5), t('orb_osculante'));
      orbita += riga(t('orb_i'), `${numero(o.i_gradi, 5)}°`, testoPiano(o.piano));
      orbita += riga(t('orb_periodo'), `${numero(o.periodo_g, 7)} ${t('u_giorno_pl')}`, t('orb_kepler'));
    }
    if (stella) {
      orbita += riga(t('dist_stella'), `${numero(distanza(s.pos_km, stella.pos_km) / UA_KM, 7)} ${t('ua')}`, t('fonte_simulazione'));
      const vr = [0, 1, 2].map((k) => s.vel_km_s[k] - stella.vel_km_s[k]);
      orbita += riga(t('velocita_stella'), `${numero(Math.hypot(...vr), 5)} km/s`, t('fonte_simulazione'));
    }
  }
  pannello.dataset.id = id;
  pannello.innerHTML = `
    <header>
      <span class="punto grande" style="background:${c.colore}"></span>
      <div><h2>${nomeDi(id)}</h2><p class="tipo">${t(`tipo_${c.tipo}`)} · ${esterno.nome} · <span class="natura misurato">${t('natura_misurato')}</span></p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button>
    </header>
    <h3>${t(c.tipo === 'stella' ? 'sezione_stella' : 'sezione_archivio')}</h3>
    <table>${righe}</table>
    ${orbita ? `<h3>${t('sezione_simulazione')}</h3><table>${orbita}</table>` : ''}
    ${c.tipo === 'stella' && statoCorrente.esclusi?.length ? `<p class="nota">${t('pianeti_esclusi', { elenco: statoCorrente.esclusi.join(', ') })}</p>` : ''}
    <p class="nota">${t('nota_sistema_esterno')}</p>
    <button class="primario" id="pannello-centra">${t('centra')}</button>`;
  pannello.hidden = false;
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
  $('#pannello-centra').onclick = () => scena.centra(id);
}

// ---------- caricamento del vicinato ----------
async function caricaVicinato() {
  try {
    const [v, binario] = await Promise.all([
      richiesta('vicinato'),
      fetch('/api/stelle.bin').then((r) => { if (!r.ok) throw new Error('stelle'); return r.arrayBuffer(); }),
    ]);
    const nomi = new Map(v.nomi);
    sistemiStelle = new Map(v.sistemi.map(([i, nome]) => [i, nome]));
    indiceSistema = new Map(v.sistemi.map(([i, nome]) => [nome, i]));
    // una stella con pianeti senza nome proprio prende il nome del sistema
    for (const [i, nome] of sistemiStelle) if (!nomi.has(i)) nomi.set(i, nome);
    coloriStelle = v.colori;
    campo = scena.creaCampo(new Float32Array(binario), v.colori, { nomi, sistemi: sistemiStelle, nomeSole: () => t('corpo_sole') });
    campo.impostaMagLimite(Number($('#mag-limite').value));
    aggiornaTempoGalattico();
    preparaRicerca();
  } catch {
    avviso(t('errore_vicinato'));
  }
  caricaGalassia();
}

// ---------- Galassia ----------
// Modello McMillan 2017 (galpy) per la vista da lontano e l'orbita del Sole; stelle Gaia DR3
// a livelli di dettaglio, caricati quando la telecamera si allontana o il limite di
// magnitudine si alza; limite di validita' del moto rettilineo delle stelle misurate.
let galassia = null;             // ultimo messaggio galassia
let livelliGaia = [];            // livelli del catalogo Gaia DR3 con lo stato di caricamento
let attesaGalassia = null;
const JD_EPOCA_CATALOGHI = 2457389.0; // 2016,0: epoca delle posizioni Gaia

function fattoreAlone() { return esperimento.alone ?? 1; }

function limiteMoto() { return galassia?.limite_moto?.limite_anni ?? null; }

async function caricaGalassia() {
  clearTimeout(attesaGalassia);
  const f = fattoreAlone();
  try {
    const [d, binario] = await Promise.all([
      richiesta('galassia', { fattore_alone: f }),
      scena.modello ? null : fetch('/api/galassia.bin').then((r) => { if (!r.ok) throw new Error('galassia'); return r.arrayBuffer(); }),
    ]);
    if (f !== fattoreAlone()) return;          // il fattore e' cambiato nel frattempo
    galassia = d;
    if (!scena.modello) {
      scena.modello = new ModelloGalassia(scena, new Float32Array(binario), d, () => t('centro_galattico'));
      caricaGruppo();
      if ($('#chk-bracci').checked) mostraBracci(true);
    } else scena.modello.imposta(d);
    if (d.gaia_dr3 && !livelliGaia.length) livelliGaia = d.gaia_dr3.livelli.map((l) => ({ ...l, stato: null }));
    aggiornaTempoGalattico();
    preparaRicerca();
    if (scena.selezionato === 'galassia:centro') { $('#pannello').dataset.id = ''; aggiornaPannello(); }
    // il limite del moto si calcola una volta (circa un minuto); il catalogo Gaia puo' essere
    // ancora in preparazione al primo avvio
    if (d.limite_moto_in_calcolo) attesaGalassia = setTimeout(caricaGalassia, 5000);
    else if (!d.gaia_dr3) attesaGalassia = setTimeout(controllaGaia, 30000);
  } catch (e) {
    avviso(t('errore_galassia'));
  }
}

async function controllaGaia() {
  try {
    const info = await richiesta('info');
    const stato = info.dati.mancanti?.['gaia_dr3_g12.npz'];
    if (stato === 'in_corso') { attesaGalassia = setTimeout(controllaGaia, 30000); return; }
    if (stato === undefined) caricaGalassia();
  } catch { /* nuovo tentativo al prossimo avvio */ }
}

// livelli necessari: il primo sempre; gli altri da lontano o con un limite di magnitudine alto
function livelliNecessari() {
  if (!scena?.campo) return 0;
  const tel = scena.campo._telecamera();
  const dpc = Math.hypot(...tel) / PARSEC_KM;
  const mag = Number($('#mag-limite').value);
  return 1 + (dpc > 100 || mag >= 9 ? 1 : 0) + (dpc > 300 || mag >= 10.5 ? 1 : 0);
}

async function controllaLivelli() {
  if (!coloriStelle) return;
  const n = livelliNecessari();
  const l = livelliGaia.slice(0, n).find((x) => x.stato === null);
  if (!l || livelliGaia.some((x) => x.stato === 'caricamento')) return;
  l.stato = 'caricamento';
  try {
    const r = await fetch(l.binario);
    if (!r.ok) throw new Error('gaia');
    const c = scena.aggiungiCampoGaia(new Float32Array(await r.arrayBuffer()), coloriStelle,
      { base: l.inizio, nomeAnonimo: (k) => nomeDi(`gaia:${k}`) });
    c.impostaMagLimite(Number($('#mag-limite').value));
    l.campo = c;
    l.stato = 'fatto';
    aggiornaTempoGalattico();
    if (scena.selezionato === 'galassia:centro') { $('#pannello').dataset.id = ''; aggiornaPannello(); }
  } catch {
    l.stato = 'errore';
  }
}

// tempo dall'epoca dei cataloghi: moto delle stelle, rotazione della Galassia, orbita del Sole
function tempoGalatticoAnni() {
  return statoCorrente ? (statoCorrente.jd_tdb - (galassia?.jd_epoca ?? JD_EPOCA_CATALOGHI)) / 365.25 : 0;
}

function aggiornaTempoGalattico() {
  if (!statoCorrente || !scena) return;
  const dt = tempoGalatticoAnni();
  aggiornaOraGruppoCosmo(dt);
  const limite = limiteMoto();
  const spente = limite !== null && Math.abs(dt) > limite;
  scena.impostaTempoGalattico(dt, spente);
  const iv = infoMotore?.intervallo;
  const sistemaSolare = !esterno && !statoCorrente.regime?.match(/secolare|sistema/)
    && (!iv || (statoCorrente.jd_tdb >= iv.jd_tdb_inizio && statoCorrente.jd_tdb <= iv.jd_tdb_fine));
  scena.piccoli?.impostaTempo(statoCorrente.jd_tdb, sistemaSolare);
  scena.incontro?.impostaTempo(statoCorrente.jd_tdb, sistemaSolare);
  const el = $('#avviso-galassia');
  el.hidden = !spente;
  if (spente) el.textContent = t('stelle_spente', { limite: durataAnni(limite) });
}

// righe che dipendono dalla data simulata nei pannelli del Gruppo Locale e dell'universo
function aggiornaOraGruppoCosmo(dt) {
  const gyr = dt / 1e9;
  const g = $('#gl-ora');
  if (g && gruppo) {
    const durata = gruppo.parametri.durata_gyr;
    g.textContent = dt < 0 ? t('gl_ora_passato') : gyr > durata ? t('gl_ora_oltre', { d: intero(durata) }) : t('gl_ora', { t: gyr < 0.001 ? '0' : numero(gyr, 4) });
    const cur = $('#gl-cursore');
    if (cur) {
      const x = 34 + Math.min(Math.max(gyr, 0), 10) / 10 * (300 - 34 - 8);
      cur.setAttribute('x1', x); cur.setAttribute('x2', x);
    }
  }
  const c = $('#co-ora');
  if (c && cosmo) {
    const e = cosmo.modello;
    const eta = e.eta_gyr + gyr;
    const k = e.t_gyr.findIndex((x) => x >= eta);
    const a = k > 0 ? e.a[k - 1] + (e.a[k] - e.a[k - 1]) * (eta - e.t_gyr[k - 1]) / (e.t_gyr[k] - e.t_gyr[k - 1]) : null;
    c.textContent = t('co_ora', { eta: numero(eta, 5), a: a === null ? t('nd') : numero(a, 4) });
    const cur = $('#co-cursore');
    if (cur) {
      const tMax = e.t_gyr[e.t_gyr.length - 1];
      const x = 34 + Math.min(Math.max(eta, 0), tMax) / tMax * (300 - 34 - 8);
      cur.setAttribute('x1', x); cur.setAttribute('x2', x);
    }
  }
}

// ---------- asteroidi e comete (elementi orbitali del JPL) ----------
const GRUPPI_PICCOLI = ['maggiori', 'fascia', 'comete_principali', 'comete', 'numerati', 'non_numerati'];
let piccoli = null;               // messaggio piccoli_corpi
let attesaPiccoli = null;
let caricamentoPiccoli = 0;       // numero dell'ultima richiesta del binario
const schedePiccoli = new Map();  // indice -> scheda dal motore
const titoliRicerca = new Map();  // titolo -> indice, dai risultati della ricerca

function sceltaPiccoli() {
  try {
    const s = JSON.parse(localStorage.getItem('planetarium.piccoli') ?? 'null');
    if (s && Array.isArray(s.gruppi)) return { gruppi: s.gruppi.filter((g) => GRUPPI_PICCOLI.includes(g)), orbite: s.orbite !== false };
  } catch { /* memoria non disponibile */ }
  return { gruppi: ['maggiori', 'comete_principali'], orbite: true };
}

function salvaPiccoli(s) {
  try { localStorage.setItem('planetarium.piccoli', JSON.stringify(s)); } catch { /* memoria non disponibile */ }
}

async function caricaPiccoli() {
  clearTimeout(attesaPiccoli);
  try {
    const d = await richiesta('piccoli_corpi');
    if (!d.disponibile) {
      piccoli = d;
      aggiornaRiquadroPiccoli();
      attesaPiccoli = setTimeout(caricaPiccoli, 10000);
      return;
    }
    piccoli = d;
    if (!scena.piccoli) {
      scena.piccoli = new PiccoliCorpi(scena, d);
      scena.piccoli.mostraOrbite = sceltaPiccoli().orbite;
    }
    aggiornaTempoGalattico();
    aggiornaRiquadroPiccoli();
    await caricaGruppiPiccoli();
  } catch {
    // motore senza il catalogo o irraggiungibile: lo si dice, e si riprova
    if (!scena.piccoli) { piccoli = { disponibile: false, stato: 'errore' }; aggiornaRiquadroPiccoli(); }
    attesaPiccoli = setTimeout(caricaPiccoli, 15000);
  }
}

async function caricaGruppiPiccoli() {
  if (!scena?.piccoli) return;
  const { gruppi } = sceltaPiccoli();
  const numero = ++caricamentoPiccoli;
  $('#pc-stato').textContent = gruppi.length ? t('caricamento') : '';
  try {
    let righe = new Float32Array(0);
    if (gruppi.length) {
      const r = await fetch(`${piccoli.binario}${gruppi.join(',')}`);
      if (!r.ok) throw new Error('piccoli');
      righe = new Float32Array(await r.arrayBuffer());
    }
    if (numero !== caricamentoPiccoli) return;
    scena.piccoli.impostaDati(righe);
    $('#pc-stato').textContent = gruppi.length ? t('pc_mostrati', { n: intero(righe.length / 8) }) : '';
  } catch {
    if (numero === caricamentoPiccoli) $('#pc-stato').textContent = t('errore_piccoli');
  }
}

function aggiornaRiquadroPiccoli() {
  const el = $('#piccoli-contenuto');
  if (!el) return;
  if (!piccoli) { el.innerHTML = `<p class="nota">${t('caricamento')}</p>`; return; }
  if (!piccoli.disponibile) {
    el.innerHTML = `<p class="nota">${t(piccoli.stato === 'in_corso' ? 'pc_in_preparazione' : piccoli.stato === 'errore' ? 'errore_piccoli' : 'pc_non_disponibili')}</p>`;
    return;
  }
  const s = sceltaPiccoli();
  const fascia = piccoli.definizioni.fascia;
  const mag = piccoli.definizioni.maggiori;
  const definizioni = {
    maggiori: t('pc_def_maggiori', { a1: numero(mag.interni_a_max, 2), h1: numero(mag.interni_H_max, 2), a2: numero(mag.esterni_a_min, 2), h2: numero(mag.esterni_H_max, 2) }),
    fascia: t('pc_def_fascia', { a1: numero(fascia.a_min, 2), a2: numero(fascia.a_max, 2), q: numero(fascia.q_min, 4) }),
    comete_principali: t('pc_def_comete_principali'),
    comete: t('pc_def_comete'),
    numerati: t('pc_def_numerati'),
    non_numerati: t('pc_def_non_numerati'),
  };
  el.innerHTML = `
    <p class="nota">${t('pc_intro')}</p>
    ${GRUPPI_PICCOLI.map((g) => `<label class="scelta-piccoli" title="${definizioni[g]}">
      <input type="checkbox" data-gruppo="${g}"${s.gruppi.includes(g) ? ' checked' : ''}>
      <span>${t(`pc_gruppo_${g}`)}</span><span class="conta">${intero(piccoli.gruppi[g])}</span></label>`).join('')}
    <label class="scelta-piccoli"><input type="checkbox" id="pc-orbite"${s.orbite ? ' checked' : ''}> <span>${t('pc_orbite')}</span></label>
    <p id="pc-stato" class="nota"></p>
    <p class="nota">${t('pc_nota', { n: intero(piccoli.totale) })}</p>
    <h3>${t('esperimenti')}</h3>
    <div class="ap-comandi"><button type="button" id="pc-apophis">${t('ap_bottone')}</button><button type="button" id="pc-kirkwood">${t('kw_bottone')}</button></div>`;
  $('#pc-apophis').onclick = apriApophis;
  $('#pc-kirkwood').onclick = apriKirkwood;
  el.querySelectorAll('input[data-gruppo]').forEach((c) => {
    c.onchange = () => {
      const gruppi = [...el.querySelectorAll('input[data-gruppo]:checked')].map((x) => x.dataset.gruppo);
      salvaPiccoli({ ...sceltaPiccoli(), gruppi });
      caricaGruppiPiccoli();
    };
  });
  $('#pc-orbite').onchange = (e) => {
    salvaPiccoli({ ...sceltaPiccoli(), orbite: e.target.checked });
    if (scena.piccoli) scena.piccoli.mostraOrbite = e.target.checked;
  };
  if (scena?.piccoli) $('#pc-stato').textContent = s.gruppi.length ? t('pc_mostrati', { n: intero(scena.piccoli.righe.length / 8) }) : '';
}

function apriPiccoli() {
  $('#piccoli').hidden = !$('#piccoli').hidden;
  aggiornaRiquadroPiccoli();
}

// scheda di un corpo, chiesta al motore una volta
async function schedaPiccolo(indice) {
  if (schedePiccoli.has(indice)) return schedePiccoli.get(indice);
  const d = await richiesta('piccoli_corpi', { indice });
  schedePiccoli.set(indice, d.corpo);
  return d.corpo;
}

// mostra un corpo: lo seleziona, ne disegna l'orbita e, se chiesto, lo inquadra
async function vediPiccolo(id, centra = false) {
  const indice = Number(id.slice(3));
  try {
    if (esterno) await tornaAlSistemaSolare();
    const s = await schedaPiccolo(indice);
    if (!scena.piccoli) return;
    if (scena.piccoli.scelto?.indice !== indice) scena.piccoli.impostaScelto(indice, s, s.titolo);
    scena.selezionato = id;
    $('#pannello').dataset.id = '';
    aggiornaPannello();
    if (centra) scena.centra(id);
  } catch {
    avviso(t('errore_piccoli'));
  }
}

function pannelloPiccolo(id) {
  const pannello = $('#pannello');
  const indice = Number(id.slice(3));
  const s = schedePiccoli.get(indice);
  if (!s) { vediPiccolo(id); return; }
  if (scena.piccoli && scena.piccoli.scelto?.indice !== indice) scena.piccoli.impostaScelto(indice, s, s.titolo);
  if (pannello.dataset.id !== id) {
    pannello.dataset.id = id;
    pannello.hidden = false;
    const colore = s.classe === 'cometa' ? COLORI_PICCOLI.cometa : s.gruppi.includes('maggiori') ? COLORI_PICCOLI.maggiore : COLORI_PICCOLI.numerato;
    const classe = s.classe === 'cometa' ? t(s.numerato ? 'pc_cometa_numerata' : 'pc_cometa_non_numerata', { n: s.numero })
      : t(s.numerato ? 'pc_asteroide_numerato' : 'pc_asteroide_non_numerato', { n: intero(s.numero ?? 0) });
    const ua = (x, c = 5) => (x === null ? t('nd') : `${numero(x, c)} ${t('u_ua')}`);
    const fonte = 'JPL SSD';
    pannello.innerHTML = `<header>
        <span class="punto grande" style="background:${colore}"></span>
        <div><h2>${s.titolo}</h2><p class="tipo">${classe}</p></div>
        <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>
      <p class="tipo"><span class="natura indicativa">${t('natura_modello')}</span> ${t('pc_modello_breve')}</p>
      <p class="nota">${t('pc_numerato_' + (s.numerato ? 'si' : 'no'))}${s.gruppi.length ? ` · ${t('pc_nei_gruppi')}: ${s.gruppi.map((g) => t(`pc_gruppo_${g}`)).join(', ')}` : ''}</p>
      <p id="pc-ora" class="nota"></p>
      <h3>${t('pc_elementi')}</h3>
      <table>
        ${riga(t('pc_a'), ua(s.a_ua), fonte)}
        ${riga(t('pc_e'), numero(s.e, 6), fonte)}
        ${riga(t('pc_q'), ua(s.q_ua), fonte)}
        ${s.Q_ua !== null ? riga(t('pc_Q'), ua(s.Q_ua), t('derivato')) : ''}
        ${riga(t('pc_i'), `${numero(s.i_gradi, 6)}°`, fonte)}
        ${riga(t('pc_nodo'), `${numero(s.nodo_gradi, 6)}°`, fonte)}
        ${riga(t('pc_peri'), `${numero(s.peri_gradi, 6)}°`, fonte)}
        ${s.periodo_anni !== null ? riga(t('pc_periodo'), `${numero(s.periodo_anni, 5)} ${t('u_anno_pl')}`, t('derivato')) : riga(t('pc_periodo'), t(s.e === 1 ? 'pc_parabolica' : 'pc_iperbolica'), '')}
        ${riga(t('pc_tp'), s.tp_data, fonte)}
        ${riga(t('pc_epoca'), s.epoca_data, fonte)}
        ${s.H !== null ? riga(t('pc_H'), numero(s.H, 3), fonte) : ''}
      </table>
      <p class="nota">${t('pc_nota_modello', { data: s.epoca_data })} ${t('fonte')}: ${s.fonte}.</p>
      ${s.classe !== 'cometa' && s.numero === NUMERO_APOPHIS ? `<h3>${t('ap_titolo')}</h3><div id="ap-esperimento"></div>` : ''}`;
    pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
    if ($('#ap-esperimento')) {
      disegnaApophis();
      if (!apophis.dati) calcolaApophis(0);
    }
  }
  // distanze all'istante della scena
  const sole = statoCorrente.corpi.find((x) => x.id === 'sole')?.pos_km;
  const terra = statoCorrente.corpi.find((x) => x.id === 'terra')?.pos_km;
  const el = $('#pc-ora');
  if (!el || !sole) return;
  const rad = Math.PI / 180;
  const p = kepleriana(s.q_ua, s.e, s.i_gradi * rad, s.nodo_gradi * rad, s.peri_gradi * rad, statoCorrente.jd_tdb - (s.mjd_rif + 2400000.5) - s.tp_rif_giorni);
  const km = p.map((x, k) => sole[k] + x * 149597870.7);
  const dSole = Math.hypot(...p);
  // dentro la finestra dell'incontro la posizione viene dal calcolo a N corpi
  const pe = scena.piccoli?.esterna?.indice === indice ? scena.piccoli.esterna.fn() : null;
  const geo = pe ? scena.incontro.geocentrica() : null;
  if (pe && geo) {
    el.textContent = t('ap_ora', { s: numero(Math.hypot(...pe), 4), km: intero(Math.round(Math.hypot(...geo))) });
    return;
  }
  el.textContent = t('pc_ora', { s: numero(dSole, 4), t: terra ? numero(distanza(km, terra) / 149597870.7, 4) : t('nd') })
    + (scena.piccoli?.attivo === false ? ` · ${t('pc_spenti')}` : '');
}

// ---------- Gliese 710 nella nube di Oort ----------
let g710 = null;
let attesaG710 = null;

async function apriGliese710() {
  $('#g710').hidden = false;
  const el = $('#g710-contenuto');
  clearTimeout(attesaG710);
  if (!g710) {
    el.innerHTML = `<p class="nota">${t('caricamento')}</p>`;
    try {
      const d = await richiesta('gliese710');
      if (d.in_corso) {
        el.innerHTML = `<p class="nota">${t('g7_in_corso')}</p>`;
        if (!$('#g710').hidden) attesaG710 = setTimeout(apriGliese710, 5000);
        return;
      }
      g710 = d;
    } catch (e) {
      el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
      return;
    }
  }
  disegnaGliese710();
}

function intervallo(v, c, u = '') {
  return `${numero(v[1], c)}${u} <span class="nota">(${numero(v[0], c)} · ${numero(v[2], c)})</span>`;
}

// istogramma delle distanze al perielio delle estrazioni, con gli intervalli pubblicati
function istogrammaG710(inc, rif, conf) {
  const W = 760; const H = 220;
  const x0 = 48; const x1 = W - 12; const y0 = 16; const y1 = H - 34;
  const h = inc.istogramma_dph;
  const lo = Math.min(h.bordi_pc[0], conf.dph_pc[1], rif.dph_pc[1]) - 0.002;
  const hi = Math.max(h.bordi_pc[h.bordi_pc.length - 1], rif.dph_pc[2]) + 0.002;
  const X = (d) => x0 + (d - lo) / (hi - lo) * (x1 - x0);
  const massimo = Math.max(...h.conteggi);
  const Y = (c) => y1 - c / massimo * (y1 - y0);
  const barre = h.conteggi.map((c, i) => `<rect x="${X(h.bordi_pc[i]).toFixed(1)}" y="${Y(c).toFixed(1)}" width="${(X(h.bordi_pc[i + 1]) - X(h.bordi_pc[i])).toFixed(1)}" height="${(y1 - Y(c)).toFixed(1)}" class="g7-barra"/>`).join('');
  const banda = (v, cl, testo, riga) => `<rect x="${X(v[1])}" y="${y0}" width="${X(v[2]) - X(v[1])}" height="${y1 - y0}" class="${cl}"/>
    <line x1="${X(v[0])}" x2="${X(v[0])}" y1="${y0}" y2="${y1}" class="${cl}-l"/>
    <text x="${X(v[0])}" y="${y0 + 12 + 13 * riga}" text-anchor="middle" class="${cl}-t">${testo}</text>`;
  const tacche = [];
  for (let d = Math.ceil(lo * 200) / 200; d <= hi; d += 0.005) {
    tacche.push(`<line x1="${X(d)}" x2="${X(d)}" y1="${y1}" y2="${y1 + 5}" class="kw-asse"/><text x="${X(d)}" y="${y1 + 18}" text-anchor="middle">${numero(d, 3)}</text>`);
  }
  return `<svg class="kw-grafico" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t('g7_istogramma')}">
    ${banda(conf.dph_pc, 'g7-conf', 'de la Fuente Marcos', 1)}
    ${banda(rif.dph_pc, 'g7-rif', 'Bailer-Jones', 0)}
    ${barre}
    <line x1="${x0}" x2="${x1}" y1="${y1}" y2="${y1}" class="kw-asse"/>
    ${tacche.join('')}
    <text x="${(x0 + x1) / 2}" y="${H - 2}" text-anchor="middle">${t('g7_asse_dph')}</text>
  </svg>`;
}

// comete al perielio della stella nel piano della sua traiettoria, colorate per variazione del perielio
function disegnaPianoG710(tela, c) {
  const ctx = tela.getContext('2d');
  const pr = window.devicePixelRatio || 1;
  const W = tela.clientWidth; const H = tela.clientHeight;
  tela.width = W * pr; tela.height = H * pr;
  ctx.scale(pr, pr);
  const R = 50;                                      // migliaia di UA dal Sole, ai bordi
  const s = Math.min(W, H) / (2 * R);
  const X = (x) => W / 2 + x * s;
  const Y = (y) => H / 2 - y * s;
  ctx.fillStyle = '#05070d';
  ctx.fillRect(0, 0, W, H);
  const colore = (v) => {
    const f = Math.min(1, Math.max(0, (Math.log10(v) + 4) / 4));   // da 0,0001 a 1
    return `hsl(${220 - 220 * f}, 90%, ${45 + 15 * f}%)`;
  };
  const ordine = c.piano_variazione.map((v, i) => [v, i]).sort((a, b) => a[0] - b[0]);
  for (const [v, i] of ordine) {
    const [x, y] = c.piano_comete_kua[i];
    ctx.fillStyle = colore(Math.max(v, 1e-4));
    ctx.fillRect(X(x) - 1, Y(y) - 1, v > 0.3 ? 3 : 2, v > 0.3 ? 3 : 2);
  }
  // traiettoria della stella: retta lungo l'asse x, alla distanza del perielio
  const ys = c.piano_stella_kua[1];
  ctx.strokeStyle = '#ffb46b';
  ctx.setLineDash([6, 4]);
  ctx.beginPath(); ctx.moveTo(0, Y(ys)); ctx.lineTo(W, Y(ys)); ctx.stroke();
  ctx.setLineDash([]);
  // Sole e stella sopra le comete, con un bordo scuro per staccarli dalla nube
  ctx.lineWidth = 2;
  ctx.strokeStyle = '#000';
  ctx.fillStyle = '#ffb46b';
  ctx.beginPath(); ctx.arc(X(c.piano_stella_kua[0]), Y(ys), 6, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
  ctx.fillStyle = '#ffffff';
  ctx.beginPath(); ctx.arc(X(0), Y(0), 6, 0, 2 * Math.PI); ctx.fill(); ctx.stroke();
  ctx.lineWidth = 1;
  ctx.font = '600 12px system-ui, sans-serif';
  ctx.fillStyle = '#ffffff';
  ctx.fillText(t('g7_sole'), X(0) + 7, Y(0) - 6);
  ctx.fillStyle = '#ffb46b';
  ctx.fillText('Gliese 710 →', X(c.piano_stella_kua[0]) + 7, Y(ys) + 16);
  // scala: 10 mila UA
  ctx.strokeStyle = '#9aa3b5'; ctx.fillStyle = '#9aa3b5';
  ctx.beginPath(); ctx.moveTo(12, H - 14); ctx.lineTo(12 + 10 * s, H - 14); ctx.stroke();
  ctx.fillText(t('g7_scala', { n: intero(10000) }), 12, H - 20);
}

function disegnaGliese710() {
  const d = g710;
  const el = $('#g710-contenuto');
  const i = d.incontro;
  const r = d.riferimento;
  const f = d.confronto;
  const c = d.comete;
  const PC_UA = 206264.80624709636;
  const perc = (x) => `${numero(x * 100, 2)}%`;
  el.innerHTML = `
    <p>${t('g7_intro')}</p>
    <h3>${t('g7_incontro')}</h3>
    <table class="dati">
      <tr><th></th><th>${t('g7_dph')}</th><th>${t('g7_tph')}</th><th>${t('g7_vph')}</th></tr>
      <tr><td>${t('g7_planetarium', { n: intero(i.estrazioni) })}</td><td>${intervallo(i.dph_pc, 3, ' pc')}<br>${intero(Math.round(i.dph_pc[1] * PC_UA))} ${t('u_ua')}</td><td>${intervallo(i.tph_kanni, 4)}</td><td>${intervallo(i.vph_km_s, 4, ' km/s')}</td></tr>
      <tr><td>${t('g7_lineare')}</td><td>${numero(i.lineare.dph_pc, 3)} pc</td><td>${numero(i.lineare.tph_kanni, 4)}</td><td></td></tr>
      <tr><td>Bailer-Jones 2022</td><td>${numero(r.dph_pc[0], 3)} pc <span class="nota">(${numero(r.dph_pc[1], 3)} · ${numero(r.dph_pc[2], 3)})</span></td><td>${numero(r.tph_kanni[0], 5)} <span class="nota">(${numero(r.tph_kanni[1], 5)} · ${numero(r.tph_kanni[2], 5)})</span></td><td>${numero(r.vph_km_s[0], 4)} km/s</td></tr>
      <tr><td>de la Fuente Marcos 2022</td><td>${numero(f.dph_pc[0], 2)} pc <span class="nota">(${numero(f.dph_pc[1], 2)} · ${numero(f.dph_pc[2], 2)})</span></td><td>${numero(f.tph_kanni[0], 3)} <span class="nota">(${numero(f.tph_kanni[1], 3)} · ${numero(f.tph_kanni[2], 3)})</span></td><td></td></tr>
    </table>
    <p class="nota">${t('g7_nota_tabella', { d: numero(i.distanza_oggi_pc, 4) })}</p>
    ${istogrammaG710(i, r, f)}
    <p class="nota">${t('g7_nota_confronto')}</p>
    <h3>${t('g7_comete')}</h3>
    <p>${t('g7_comete_intro', { n: intero(c.comete), a1: intero(c.nube.a_min_ua), a2: intero(c.nube.a_max_ua), q: intero(c.nube.q_min_ua) })}</p>
    <canvas id="g710-piano" class="g7-piano"></canvas>
    <p class="nota">${t('g7_legenda_piano')}</p>
    <table class="dati">
      <tr><td>${t('g7_variazione_mediana')}</td><td>${perc(c.variazione_q[0])} · ${perc(c.variazione_q[1])} · ${perc(c.variazione_q[2])}</td></tr>
      <tr><td>${t('g7_fra_pianeti', { q: intero(c.nube.q_pianeti_ua) })}</td><td>${intero(c.entrano_fra_pianeti)} ${t('g7_su', { n: intero(c.comete) })}</td></tr>
      <tr><td>${t('g7_dentro_giove', { q: intero(c.nube.q_visibile_ua) })}</td><td>${intero(c.entrano_dentro_giove)} ${t('g7_su', { n: intero(c.comete) })}</td></tr>
      <tr><td>${t('g7_non_legate')}</td><td>${intero(c.non_legate)}</td></tr>
      <tr><td>${t('g7_q_minimo')}</td><td>${numero(c.q_minimo_dopo_ua, 3)} ${t('u_ua')}</td></tr>
      <tr><td>${t('g7_nettuno')}</td><td>${numero(c.nettuno_dv_km_s * 1000, 2)} m/s (${numero(c.nettuno_dv_relativa, 2)} ${t('g7_della_velocita')})</td></tr>
    </table>
    <p class="nota">${t('g7_nota_comete')} ${t('fonte')}: ${d.stella.fonte_stato}; ${t('g7_massa')}: ${numero(d.stella.massa_msole, 2)} M☉, ${d.stella.fonte_massa}; ${r.fonte}; ${f.fonte}.</p>`;
  disegnaPianoG710($('#g710-piano'), c);
}

// ---------- esperimenti sugli asteroidi: Apophis nel 2029 e lacune di Kirkwood ----------
const NUMERO_APOPHIS = 99942;
const apophis = { base: null, dati: null, inCorso: false, spinta: 0 };
let kirkwood = null;

// ---------- esperimento: dalla stella al buco nero ----------
const sceltaCollasso = { massa: 25, motore: 'rapid' };
let collasso = null;          // risposta del motore per la massa scelta
let curvaCollasso = null;     // massa del residuo per tutte le tracce della griglia
let animCollasso = null;
let richiestaCollasso = 0;

function massaDaCursore(x) { return Math.round(9 * (massaStellaMax() / 9) ** (x / 1000) * 10) / 10; }
function cursoreDaMassa(m) { return Math.round(1000 * Math.log(m / 9) / Math.log(massaStellaMax() / 9)); }

async function apriCollasso() {
  $('#collasso').hidden = false;
  const el = $('#collasso-contenuto');
  if (!collasso) el.innerHTML = `<p class="nota">${t('caricamento')}</p>`;
  await caricaCollasso();
}

async function caricaCollasso() {
  const el = $('#collasso-contenuto');
  const n = ++richiestaCollasso;
  try {
    const d = await richiesta('collasso', { massa: sceltaCollasso.massa, motore: sceltaCollasso.motore, curva: !curvaCollasso });
    if (n !== richiestaCollasso) return;
    if (d.curva) curvaCollasso = d.curva;
    collasso = d;
    disegnaCollasso();
  } catch (e) {
    el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
  }
}

function etaCollasso(anni) {
  return anni >= 1e6 ? `${numero(anni / 1e6, 4)} ${t('cl_milioni_anni')}` : `${intero(Math.round(anni))} ${t('u_anni')}`;
}

// diagramma di Hertzsprung e Russell: temperatura decrescente verso destra
function hrCollasso(d) {
  const W = 360; const H = 300; const x0 = 44; const x1 = W - 10; const y0 = 12; const y1 = H - 34;
  const tr = d.traccia;
  const lt = tr.log_Teff; const ll = tr.log_L;
  const tMin = Math.min(...lt) - 0.05; const tMax = Math.max(...lt) + 0.05;
  const lMin = Math.min(...ll) - 0.1; const lMax = Math.max(...ll) + 0.1;
  const X = (v) => x1 - (v - tMin) / (tMax - tMin) * (x1 - x0);
  const Y = (v) => y1 - (v - lMin) / (lMax - lMin) * (y1 - y0);
  const percorso = lt.map((v, i) => `${i ? 'L' : 'M'}${X(v).toFixed(1)},${Y(ll[i]).toFixed(1)}`).join('');
  const tacche = [];
  for (const T of [2000, 3000, 5000, 10000, 20000, 50000, 100000, 200000]) {
    const v = Math.log10(T);
    if (v >= tMin && v <= tMax) tacche.push(`<line x1="${X(v)}" x2="${X(v)}" y1="${y1}" y2="${y1 + 5}" class="kw-asse"/><text x="${X(v)}" y="${y1 + 16}" text-anchor="middle">${intero(T)}</text>`);
  }
  for (let v = Math.ceil(lMin * 2) / 2; v <= lMax; v += 0.5) tacche.push(`<line x1="${x0}" x2="${x1}" y1="${Y(v)}" y2="${Y(v)}" class="kw-griglia"/><text x="${x0 - 6}" y="${Y(v) + 4}" text-anchor="end">${numero(v, 2)}</text>`);
  return `<svg class="cl-hr" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t('cl_hr')}">
    ${tacche.join('')}
    <path d="${percorso}" class="cl-traccia"/>
    <path id="cl-fatto" d="" class="cl-fatto"/>
    <circle id="cl-punto" r="5" class="cl-punto"/>
    <text x="${(x0 + x1) / 2}" y="${H - 2}" text-anchor="middle">${t('cl_asse_teff')}</text>
    <text x="12" y="${(y0 + y1) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(y0 + y1) / 2})">${t('cl_asse_l')}</text>
  </svg>`;
}

function aggiornaHrCollasso(a) {
  const d = collasso;
  const svg = $('#collasso-contenuto .cl-hr');
  if (!svg || !d) return;
  const tr = d.traccia;
  const lt = tr.log_Teff; const ll = tr.log_L;
  const tMin = Math.min(...lt) - 0.05; const tMax = Math.max(...lt) + 0.05;
  const lMin = Math.min(...ll) - 0.1; const lMax = Math.max(...ll) + 0.1;
  const X = (v) => 350 - (v - tMin) / (tMax - tMin) * 306;
  const Y = (v) => 266 - (v - lMin) / (lMax - lMin) * 254;
  const k = Math.round(a.k);
  $('#cl-fatto').setAttribute('d', lt.slice(0, k + 1).map((v, i) => `${i ? 'L' : 'M'}${X(v).toFixed(1)},${Y(ll[i]).toFixed(1)}`).join(''));
  $('#cl-punto').setAttribute('cx', X(a.valore('log_Teff')).toFixed(1));
  $('#cl-punto').setAttribute('cy', Y(a.valore('log_L')).toFixed(1));
}

// massa del residuo in funzione della massa iniziale (asse logaritmico), due prescrizioni
function curvaResidui(c, massa) {
  const W = 760; const H = 260; const x0 = 50; const x1 = W - 12; const y0 = 14; const y1 = H - 34;
  const mMax = Math.max(...c.punti.flatMap((p) => [p.rapid.m_rem, p.delayed.m_rem])) * 1.08;
  const X = (m) => x0 + Math.log(m / c.massa_min) / Math.log(c.massa_max / c.massa_min) * (x1 - x0);
  const Y = (v) => y1 - v / mMax * (y1 - y0);
  const linea = (k) => c.punti.map((p, i) => `${i ? 'L' : 'M'}${X(p.massa_iniziale).toFixed(1)},${Y(p[k].m_rem).toFixed(1)}`).join('');
  const tacche = [9, 15, 20, 30, 50, 100, 200, 300].filter((m) => m <= massaStellaMax()).map((m) => `<line x1="${X(m)}" x2="${X(m)}" y1="${y1}" y2="${y1 + 5}" class="kw-asse"/><text x="${X(m)}" y="${y1 + 18}" text-anchor="middle">${m}</text>`);
  for (let v = 0; v <= mMax; v += 5) tacche.push(`<line x1="${x0}" x2="${x1}" y1="${Y(v)}" y2="${Y(v)}" class="kw-griglia"/><text x="${x0 - 6}" y="${Y(v) + 4}" text-anchor="end">${v}</text>`);
  return `<svg class="cl-curva" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t('cl_curva')}">
    ${tacche.join('')}
    <line x1="${x0}" x2="${x1}" y1="${Y(c.m_ns_max)}" y2="${Y(c.m_ns_max)}" class="cl-soglia"/>
    <text x="${x1}" y="${Y(c.m_ns_max) - 4}" text-anchor="end" class="cl-soglia-t">${t('cl_soglia_ns', { m: numero(c.m_ns_max, 2) })}</text>
    <path d="${linea('rapid')}" class="cl-rapid"/>
    <path d="${linea('delayed')}" class="cl-delayed"/>
    <line x1="${X(massa)}" x2="${X(massa)}" y1="${y0}" y2="${y1}" class="cl-scelta"/>
    <text x="${(x0 + x1) / 2}" y="${H - 2}" text-anchor="middle">${t('cl_asse_massa_iniziale')}</text>
    <text x="12" y="${(y0 + y1) / 2}" text-anchor="middle" transform="rotate(-90 12 ${(y0 + y1) / 2})">${t('cl_asse_residuo')}</text>
  </svg>`;
}

function righeResiduo(r, finale) {
  const tipo = t(`cl_tipo_${r.tipo}`);
  let righe = `<tr><th>${t('cl_residuo')}</th><td><strong>${tipo}</strong>, ${numero(r.m_rem, 3)} M☉</td></tr>`;
  if (r.raggio_schwarzschild_km) righe += `<tr><th>${t('bn_schwarzschild')}</th><td>${numero(r.raggio_schwarzschild_km, 3)} km</td></tr>`;
  righe += `<tr><th>${t('cl_proto')}</th><td>${numero(r.m_proto, 2)} M☉</td></tr>`;
  righe += `<tr><th>${t('cl_ricaduta')}</th><td>${numero(r.m_fb, 3)} M☉${r.f_fb !== null ? ` (${t('cl_frazione', { f: numero(r.f_fb, 3) })})` : ''}</td></tr>`;
  righe += `<tr><th>${t('cl_espulsa')}</th><td>${r.espulsa > 0.005 ? `${numero(r.espulsa, 3)} M☉` : t('cl_nessuna_esplosione')}</td></tr>`;
  righe += `<tr><th>${t('cl_massa_finale')}</th><td>${numero(finale.massa, 4)} M☉ · ${t('cl_nucleo_co')} ${numero(finale.nucleo_co, 4)} M☉</td></tr>`;
  return righe;
}

function disegnaCollasso() {
  const d = collasso;
  const el = $('#collasso-contenuto');
  animCollasso?.ferma();
  const altro = d.motore === 'rapid' ? 'delayed' : 'rapid';
  el.innerHTML = `
    <p>${t('cl_intro')}</p>
    <div class="cl-comandi">
      <label>${t('cl_massa_iniziale')} <input type="range" id="cl-massa" min="0" max="1000" value="${cursoreDaMassa(sceltaCollasso.massa)}"> <strong id="cl-massa-v">${numero(sceltaCollasso.massa, 4)} M☉</strong></label>
      <label>${t('cl_motore')} <select id="cl-motore">${['rapid', 'delayed'].map((k) => `<option value="${k}"${k === d.motore ? ' selected' : ''}>${t(`cl_motore_${k}`)}</option>`).join('')}</select></label>
      <button type="button" id="cl-play">${t('cl_avvia')}</button>
    </div>
    <input type="range" id="cl-tempo" class="cl-tempo" min="0" max="${d.traccia.eta_anni.length - 1}" step="1" value="0" aria-label="${t('cl_tempo')}">
    <div class="cl-vista">
      <canvas id="cl-stella" class="cl-stella"></canvas>
      ${hrCollasso(d)}
    </div>
    <table class="dati cl-stato" id="cl-stato"></table>
    <div id="cl-esito" class="cl-esito" hidden>
      <h3>${t('cl_esito')}</h3>
      <table class="dati">${righeResiduo(d.residuo, d.finale)}</table>
      <p class="nota">${t('cl_altro_motore', { m: t(`cl_motore_${altro}`), tipo: t(`cl_tipo_${d.residui_altro_motore.tipo}`), r: numero(d.residui_altro_motore.m_rem, 3) })}</p>
    </div>
    <p class="nota">${t('cl_nota_disegno')}</p>
    <h3>${t('cl_curva')}</h3>
    ${curvaCollasso ? curvaResidui(curvaCollasso, sceltaCollasso.massa) : ''}
    <p class="nota"><span class="cl-chiave rapid"></span> ${t('cl_motore_rapid')} · <span class="cl-chiave delayed"></span> ${t('cl_motore_delayed')}. ${t('cl_nota_curva', { inc: (curvaCollasso?.incomplete ?? []).map((m) => numero(m, 2)).join(', ') })}</p>
    <p class="nota">${t('cl_nota_metodo')} ${t('fonte')}: ${d.fonte_mist}; ${d.fonte_residuo}.</p>`;
  animCollasso = new AnimazioneCollasso($('#cl-stella'), aggiornaStatoCollasso);
  animCollasso.imposta(d);
  aggiornaStatoCollasso(animCollasso);
  const cursore = $('#cl-massa');
  cursore.oninput = () => { $('#cl-massa-v').textContent = `${numero(massaDaCursore(Number(cursore.value)), 4)} M☉`; };
  cursore.onchange = () => { sceltaCollasso.massa = massaDaCursore(Number(cursore.value)); caricaCollasso(); };
  $('#cl-motore').onchange = (e) => { sceltaCollasso.motore = e.target.value; caricaCollasso(); };
  $('#cl-play').onclick = () => {
    if (animCollasso.inCorso) animCollasso.ferma(); else animCollasso.avvia();
    $('#cl-play').textContent = t(animCollasso.inCorso ? 'cl_pausa' : 'cl_avvia');
  };
  $('#cl-tempo').oninput = (e) => { animCollasso.ferma(); $('#cl-play').textContent = t('cl_avvia'); animCollasso.vai(Number(e.target.value)); };
}

function aggiornaStatoCollasso(a) {
  const d = collasso;
  if (!d || !$('#cl-stato')) return;
  const k = Math.round(a.k);
  const tr = d.traccia;
  $('#cl-tempo').value = String(k);
  const fine = a.collasso > 0;
  const stadio = fine ? t('cl_stadio_collasso') : `${t(`cl_stadio_${tr.stadio[k]}`)}${tr.wolf_rayet[k] ? ` · ${t('cl_wolf_rayet')}` : ''}`;
  $('#cl-stato').innerHTML = `
    <tr><th>${t('cl_eta')}</th><td>${etaCollasso(a.valore('eta_anni'))}</td><th>${t('cl_stadio')}</th><td>${stadio}</td></tr>
    <tr><th>${t('cl_massa')}</th><td>${numero(a.valore('massa'), 4)} M☉</td><th>${t('cl_raggio')}</th><td>${numero(10 ** a.valore('log_R'), 3)} R☉</td></tr>
    <tr><th>${t('cl_luminosita')}</th><td>${intero(Number((10 ** a.valore('log_L')).toPrecision(3)))} L☉</td><th>${t('cl_teff')}</th><td>${intero(Math.round(10 ** a.valore('log_Teff')))} K</td></tr>
    <tr><th>${t('cl_nucleo_he')}</th><td>${numero(a.valore('nucleo_he'), 3)} M☉</td><th>${t('cl_nucleo_co')}</th><td>${numero(a.valore('nucleo_co'), 3)} M☉</td></tr>`;
  $('#cl-esito').hidden = a.collasso < 1;
  if (!a.inCorso && $('#cl-play')) $('#cl-play').textContent = t('cl_avvia');
  aggiornaHrCollasso(a);
}

// ---------- dalla nebulosa alle stelle (versione illustrativa) ----------
const sceltaFormazione = { massa: 1e4, temperatura: 15, densita: 1e3, efficienza: 0.1, durata: 1e10, motore: 'rapid', seme: 1 };
let formazione = null;
let animFormazione = null;
let richiestaFormazione = 0;

const duePiu = (x) => Number(x.toPrecision(2));
const FO_MASSA = [2, 5];        // log10 della massa della nube (M☉)
const FO_DENSITA = [1, 5];      // log10 della densita' di H2 (cm^-3)
const daCursoreFo = (x, [a, b]) => duePiu(10 ** (a + (b - a) * x / 1000));
const aCursoreFo = (v, [a, b]) => Math.round((Math.log10(v) - a) / (b - a) * 1000);

async function apriFormazione() {
  $('#formazione').hidden = false;
  if (!formazione) $('#formazione-contenuto').innerHTML = `<p class="nota">${t('caricamento')}</p>`;
  await caricaFormazione();
}

function chiudiFormazione() {
  $('#formazione').hidden = true;
  animFormazione?.ferma();
}

async function caricaFormazione() {
  const n = ++richiestaFormazione;
  try {
    const d = await richiesta('formazione', { ...sceltaFormazione });
    if (n !== richiestaFormazione) return;
    formazione = d;
    disegnaFormazione();
  } catch (e) {
    $('#formazione-contenuto').innerHTML = `<p>${messaggioErrore(e)}</p>`;
  }
}

function tempoFormazione(anni) {
  if (anni >= 1e9) return `${numero(anni / 1e9, 3)} ${t('fo_miliardi_anni')}`;
  if (anni >= 1e6) return `${numero(anni / 1e6, 3)} ${t('cl_milioni_anni')}`;
  return `${intero(Math.round(anni))} ${t('u_anni')}`;
}

function disegnaFormazione() {
  const d = formazione;
  const el = $('#formazione-contenuto');
  animFormazione?.ferma();
  const nb = d.nube;
  const s = sceltaFormazione;
  el.innerHTML = `
    <p>${t('fo_intro')}</p>
    <div class="cl-comandi">
      <label>${t('fo_massa')} <input type="range" id="fo-massa" min="0" max="1000" value="${aCursoreFo(s.massa, FO_MASSA)}"> <strong id="fo-massa-v">${intero(s.massa)} M☉</strong></label>
      <label>${t('fo_temperatura')} <input type="range" id="fo-temp" min="10" max="100" step="1" value="${s.temperatura}"> <strong id="fo-temp-v">${intero(s.temperatura)} K</strong></label>
      <label>${t('fo_densita')} <input type="range" id="fo-dens" min="0" max="1000" value="${aCursoreFo(s.densita, FO_DENSITA)}"> <strong id="fo-dens-v">${intero(s.densita)} cm⁻³</strong></label>
      <label>${t('fo_efficienza')} <input type="range" id="fo-eff" min="1" max="30" step="1" value="${Math.round(s.efficienza * 100)}"> <strong id="fo-eff-v">${intero(Math.round(s.efficienza * 100))}%</strong></label>
      <label>${t('fo_durata')} <select id="fo-durata">${[1e7, 1e8, 1e9, 1e10].map((x) => `<option value="${x}"${x === s.durata ? ' selected' : ''}>${tempoFormazione(x)}</option>`).join('')}</select></label>
      <label>${t('cl_motore')} <select id="fo-motore">${['rapid', 'delayed'].map((k) => `<option value="${k}"${k === s.motore ? ' selected' : ''}>${t(`cl_motore_${k}`)}</option>`).join('')}</select></label>
      <button type="button" id="fo-seme">${t('fo_nuova_estrazione')}</button>
      <button type="button" id="fo-play"${nb.stabile ? ' disabled' : ''}>${t('cl_avvia')}</button>
    </div>
    <input type="range" id="fo-tempo" class="cl-tempo" min="0" max="${Math.max(0, d.tempi.length - 1)}" step="any" value="0" aria-label="${t('fo_tempo')}"${nb.stabile ? ' disabled' : ''}>
    <div class="cl-vista">
      <canvas id="fo-nube" class="cl-stella"></canvas>
      <canvas id="fo-hr" class="fo-hr" role="img" aria-label="${t('cl_hr')}"></canvas>
    </div>
    <table class="dati cl-stato" id="fo-stato"></table>
    <p class="nota fo-legenda"><span class="fo-segno nb"></span> ${t('fo_leg_nana')} · <span class="fo-segno ns"></span> ${t('cl_tipo_stella_di_neutroni')} · <span class="fo-segno bh"></span> ${t('cl_tipo_buco_nero')} · <span class="fo-segno nc"></span> ${t('fo_leg_non_calcolato')} · <span class="fo-segno gas"></span> ${t('fo_leg_gas')}</p>
    <h3>${t('fo_nube')}</h3>
    <table class="dati">
      ${riga(t('fo_raggio'), `${numero(nb.raggio_pc, 3)} pc`, d.fonti.kauffmann)}
      ${riga(t('fo_rho'), `${numero(nb.rho_kg_m3, 3)} kg/m³`, d.fonti.kauffmann)}
      ${riga(t('fo_massa_jeans'), `${numero(nb.massa_jeans, 3)} M☉`, d.fonti.jeans)}
      ${riga(t('fo_numero_jeans'), numero(nb.numero_jeans, 3), d.fonti.jeans)}
      ${riga(t('fo_tff'), tempoFormazione(nb.t_ff_anni), d.fonti.jeans)}
      ${nb.stabile ? '' : `
      ${riga(t('fo_n_stelle'), `${intero(d.n_stelle)} · ${numero(d.massa_stelle, 4)} M☉`, `${d.fonti.kroupa}; ${d.fonti.evans}`)}
      ${riga(t('fo_massa_massima'), `${numero(d.massa_massima, 3)} M☉`, `${d.fonti.kroupa}; ${d.fonti.figer}`)}
      ${riga(t('fo_massicce'), intero(d.n_massicce), d.fonti.fryer)}
      ${riga(t('fo_campione'), t('fo_campione_valore', { n: intero(d.n_animazione), m: numero(d.m_animazione, 2) }), '')}`}
    </table>
    ${nb.stabile ? `<p class="fo-avviso">${t('fo_stabile', { m: numero(nb.massa_jeans, 3) })}</p>` : ''}
    <p class="nota">${t('fo_nota_calcolato')}</p>
    <p class="nota">${t('fo_nota_illustrativo')}</p>
    <p class="nota">${t('fonte')}: ${Object.values(d.fonti).join('; ')}.</p>`;
  animFormazione = new AnimazioneFormazione($('#fo-nube'), $('#fo-hr'),
    { asseTeff: t('cl_asse_teff'), asseL: t('cl_asse_l'), lingua: linguaCorrente() }, aggiornaStatoFormazione);
  animFormazione.imposta(d);
  aggiornaStatoFormazione(animFormazione);
  const cursori = [
    ['#fo-massa', (v) => daCursoreFo(v, FO_MASSA), (x) => `${intero(x)} M☉`, 'massa'],
    ['#fo-temp', (v) => v, (x) => `${intero(x)} K`, 'temperatura'],
    ['#fo-dens', (v) => daCursoreFo(v, FO_DENSITA), (x) => `${intero(x)} cm⁻³`, 'densita'],
    ['#fo-eff', (v) => v / 100, (x) => `${intero(Math.round(x * 100))}%`, 'efficienza'],
  ];
  for (const [sel, valore, testo, chiave] of cursori) {
    const c = $(sel);
    c.oninput = () => { $(`${sel}-v`).textContent = testo(valore(Number(c.value))); };
    c.onchange = () => { sceltaFormazione[chiave] = valore(Number(c.value)); caricaFormazione(); };
  }
  $('#fo-durata').onchange = (e) => { sceltaFormazione.durata = Number(e.target.value); caricaFormazione(); };
  $('#fo-motore').onchange = (e) => { sceltaFormazione.motore = e.target.value; caricaFormazione(); };
  $('#fo-seme').onclick = () => { sceltaFormazione.seme += 1; caricaFormazione(); };
  $('#fo-play').onclick = () => {
    if (animFormazione.inCorso) animFormazione.ferma(); else animFormazione.avvia();
    $('#fo-play').textContent = t(animFormazione.inCorso ? 'cl_pausa' : 'cl_avvia');
  };
  $('#fo-tempo').oninput = (e) => { animFormazione.ferma(); $('#fo-play').textContent = t('cl_avvia'); animFormazione.vai(Number(e.target.value)); };
}

function aggiornaStatoFormazione(a) {
  const d = formazione;
  if (!d || !$('#fo-stato')) return;
  if (d.nube.stabile) { $('#fo-stato').innerHTML = ''; return; }
  $('#fo-tempo').value = String(a.k);
  const tempo = a.tempo();
  const k = Math.min(d.tempi.length - 1, Math.max(0, Math.floor(a.k + 1e-9)));
  const c = (nome) => intero(d.conti[nome][k]);
  const x = tempo / d.nube.t_ff_anni;
  const nube = x < 1 ? `${numero(d.nube.raggio_pc * d.caduta.r[Math.min(200, Math.round(x * 200))], 3)} pc` : t('fo_gas_non_simulato');
  $('#fo-stato').innerHTML = `
    <tr><th>${t('fo_tempo_trascorso')}</th><td>${tempoFormazione(tempo)} (${numero(x, 3)} t<sub>ff</sub>)</td><th>${t('fo_raggio_nube')}</th><td>${nube}</td></tr>
    <tr><th>${t('fo_nate')}</th><td>${c('nate')} · ${numero(d.conti.massa_nata[k], 4)} M☉</td><th>${t('fo_pre_sequenza')}</th><td>${c('pre_sequenza')}</td></tr>
    <tr><th>${t('fo_sequenza')}</th><td>${c('sequenza')}</td><th>${t('fo_giganti')}</th><td>${c('giganti')}</td></tr>
    <tr><th>${t('fo_nane_bianche')}</th><td>${c('nane_bianche')}</td><th>${t('fo_supernove')}</th><td>${c('supernove')}</td></tr>
    <tr><th>${t('fo_stelle_neutroni')}</th><td>${c('stelle_di_neutroni')}</td><th>${t('fo_buchi_neri')}</th><td>${c('buchi_neri')}</td></tr>
    <tr><th>${t('fo_non_calcolato')}</th><td>${c('non_calcolato')}</td><th>${t('fo_massa_residui')}</th><td>${numero(d.conti.massa_residui[k], 4)} M☉</td></tr>`;
  if (!a.inCorso && $('#fo-play')) $('#fo-play').textContent = t('cl_avvia');
}

// ---------- buchi neri misurati ----------
let buchiNeri = null;

async function caricaBuchiNeri() {
  try {
    buchiNeri = await richiesta('buchi_neri');
    if (!scena.buchiNeri) scena.buchiNeri = new BuchiNeri(scena, buchiNeri);
    preparaRicerca();
  } catch {
    // senza l'elenco la scena resta com'e'
  }
}

function conErrori(v, cifre, unita = '') {
  const [x, meno, piu] = v;
  const e = meno === piu ? `± ${numero(meno, 2)}` : `+${numero(piu, 2)} −${numero(meno, 2)}`;
  return `${numero(x, cifre)} ${e}${unita}`;
}

function pannelloBucoNero(id) {
  const pannello = $('#pannello');
  if (pannello.dataset.id === id) return;
  const b = scena.buchiNeri?.perId.get(id.slice(3));
  if (!b) { pannello.hidden = true; return; }
  pannello.dataset.id = id;
  pannello.hidden = false;
  const rs = b.raggio_schwarzschild_km;
  const massa = b.massa[0] >= 1e5
    ? `${numero(b.massa[0] / 1e6, 4)} ± ${numero(b.massa[1] / 1e6, 2)} ${t('bn_milioni_masse')}`
    : `${conErrori(b.massa, 3)} M☉`;
  const dist = b.distanza[0] >= 1000
    ? `${conErrori(b.distanza.map((x) => x / 1000), 3, ' kpc')}`
    : `${conErrori(b.distanza, 4, ' pc')}`;
  let righe = riga(t('bn_massa'), massa + (b.nota_massa ? `<br><span class="nota">${t('bn_nota_massa_sgra')}</span>` : ''), b.fonte_massa);
  righe += riga(t('bn_distanza'), `${dist}<br><span class="nota">${intero(Math.round(b.distanza[0] * ANNO_LUCE_PER_PC))} ${t('anni_luce')} · ${t(`bn_metodo_${b.metodo}`)}</span>`, b.fonte_distanza);
  righe += riga(t('bn_schwarzschild'), rs > 1e6 ? `${intero(Math.round(rs))} km (${numero(rs / UA_KM, 3)} ${t('u_ua')})` : `${numero(rs, 3)} km`, t('bn_formula_rs'));
  if (b.compagna) righe += riga(t('bn_compagna'), `${t(`bn_stella_${b.compagna.tipo}`)}${b.compagna.massa ? `, ${numero(b.compagna.massa[0], 3)} ± ${numero(b.compagna.massa[1], 2)} M☉` : ''}`, b.fonte_massa);
  if (b.periodo_giorni) righe += riga(t('bn_periodo'), b.periodo_giorni > 1000 ? `${intero(Math.round(b.periodo_giorni))} ${t('u_giorni')} (${numero(b.periodo_giorni / 365.25, 3)} ${t('u_anni')})` : `${numero(b.periodo_giorni, 5)} ${t('u_giorni')}`, b.fonte_massa);
  righe += riga(t('bn_posizione'), `α ${numero(b.ra, 8)}° · δ ${numero(b.dec, 8)}°`, b.fonte_posizione);
  pannello.innerHTML = `<header>
      <span class="punto grande" style="background:${COLORE_BUCO_NERO}"></span>
      <div><h2>${b.nome}</h2><p class="tipo">${t(`bn_classe_${b.classe}`)}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>
    <table class="dati">${righe}</table>
    <p class="nota">${t(`bn_nota_${b.classe}`)}${b.id === 'sgra' ? ` ${t('bn_nota_centro')}` : ''}</p>`;
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
}

// ---------- nebulose (cataloghi pubblicati) ----------
let attesaNebulose = null;
const TIPI_NEBULOSE = ['emissione', 'riflessione', 'oscura', 'planetaria', 'resto_supernova', 'diffusa'];

function preferenzaNebulose() {
  try { return localStorage.getItem('planetarium.nebulose') || 'tutte'; } catch { return 'tutte'; }
}

async function caricaNebulose() {
  clearTimeout(attesaNebulose);
  try {
    const d = await richiesta('nebulose');
    if (!scena.nebulose) {
      scena.nebulose = new Nebulose(scena, d);
      scena.nebulose.imposta($('#sel-nebulose').value);
      scena.nebulose.aggiornaNomi(nomeDi);
    }
    preparaRicerca();
  } catch {
    // il catalogo si scarica dopo l'avvio: si riprova finche' non c'e'
    attesaNebulose = setTimeout(caricaNebulose, 15000);
  }
}

function nomeNebulosa(i) {
  const n = scena?.nebulose?.voce(i);
  if (!n) return t('nebulosa');
  return n.comune ? t(`neb_nome_${n.comune}`) : n.nome;
}

function distanzaNebulosa(n) {
  const d = n.dist_pc;
  const kpc = d >= 1000;
  const f = (x) => (kpc ? numero(x / 1000, 3) : numero(x, 3));
  const u = kpc ? 'kpc' : 'pc';
  let e = '';
  if (n.dist_meno != null && n.dist_piu != null) {
    e = Math.abs(n.dist_meno - n.dist_piu) < 1e-9 * Math.max(1, d) ? ` ± ${f(n.dist_meno)}` : ` +${f(n.dist_piu)} −${f(n.dist_meno)}`;
  }
  return `${f(d)}${e} ${u}<br><span class="nota">${intero(Math.round(d * ANNO_LUCE_PER_PC))} ${t('anni_luce')}</span>`;
}

function metodoNebulosa(n, fonti) {
  const m = n.metodo;
  if (m.startsWith('kuhn:')) return [t('neb_metodo_kuhn', { a: m.slice(5) }), fonti.kuhn];
  if (m.startsWith('hyg:')) return [t('neb_metodo_hyg', { s: m.slice(4) }), fonti.hyg];
  if (m === 'gaia_edr3') return [t('neb_metodo_gaia'), fonti.chornay];
  if (m === 'ranasinghe') return [t('neb_metodo_ranasinghe'), fonti.ranasinghe];
  if (m === 'openngc_parallasse') return [t('neb_metodo_openngc'), fonti.openngc];
  return [t('neb_metodo_wise', { m }), fonti.wise];
}

function angoloNebulosa(arcmin) {
  return arcmin >= 1 ? `${numero(arcmin, 3)}′` : `${numero(arcmin * 60, 3)}″`;
}

function pannelloNebulosa(id) {
  const pannello = $('#pannello');
  if (pannello.dataset.id === id) return;
  const neb = scena.nebulose;
  const n = neb?.voce(Number(id.slice(4)));
  if (!n) { pannello.hidden = true; return; }
  pannello.dataset.id = id;
  pannello.hidden = false;
  const fonti = neb.fonti;
  // cataloghi aperti: la fonte e' indicata per voce; cataloghi protetti: dipende dal tipo
  const aperta = Boolean(n.catalogo);
  const catalogo = aperta ? fonti[n.catalogo] : { emissione: fonti.wise, riflessione: fonti.magakian, oscura: fonti.lynds,
    planetaria: `${fonti.hash}; ${fonti.chornay}`, resto_supernova: fonti.green }[n.tipo];
  let righe = riga(t('neb_catalogo'), n.nome + (n.alias ? `<br><span class="nota">${n.alias}</span>` : ''), catalogo);
  if (n.con_distanza) {
    const [metodo, fonte] = metodoNebulosa(n, fonti);
    righe += riga(t('neb_distanza'), `${distanzaNebulosa(n)}<br><span class="nota">${metodo}</span>`, fonte);
  } else {
    righe += riga(t('neb_distanza'), t('neb_dist_non_misurata'), '');
  }
  if (n.raggio_arcmin != null) {
    righe += riga(t('neb_raggio_angolare'), angoloNebulosa(n.raggio_arcmin), catalogo);
    if (n.raggio_pc != null) righe += riga(t('neb_raggio_fisico'), `${numero(n.raggio_pc, 3)} pc (${numero(n.raggio_pc * ANNO_LUCE_PER_PC, 3)} ${t('anni_luce')})`, t('neb_raggio_formula'));
  }
  if (aperta && n.catalogo === 'openngc') righe += riga(t('neb_tipo_openngc'), n.classe, catalogo);
  if (!aperta && n.tipo === 'emissione') righe += riga(t('neb_classe'), t(`neb_classe_${n.classe}`), fonti.wise);
  if (!aperta && n.tipo === 'oscura' && n.classe) righe += riga(t('neb_opacita'), t('neb_opacita_valore', { o: n.classe }), fonti.lynds);
  if (!aperta && n.tipo === 'planetaria') righe += riga(t('neb_stato'), t(`neb_stato_${n.classe}`), fonti.hash);
  if (n.tipo === 'resto_supernova') {
    const forma = n.classe.replace('?', '');
    const testo = ['S', 'C', 'F'].includes(forma)
      ? `${t(`neb_forma_${forma}`)}${n.classe.includes('?') ? ` (${t('neb_incerto')})` : ''}` : t('neb_incerto');
    righe += riga(t('neb_forma'), testo, aperta ? fonti.ranasinghe : fonti.green);
    if (n.eta_kanni != null) righe += riga(t('neb_eta'), n.eta_kanni >= 1 ? `${numero(n.eta_kanni, 3)} ${t('neb_migliaia_anni')}` : `${intero(Math.round(n.eta_kanni * 1000))} ${t('u_anni')}`, fonti.ranasinghe);
    if (n.tipo_sn) righe += riga(t('neb_tipo_sn'), n.tipo_sn, fonti.ranasinghe);
  }
  if (!aperta && n.tipo === 'riflessione' && n.classe) righe += riga(t('neb_classe'), n.classe, fonti.magakian);
  righe += riga(t('bn_posizione'), `α ${numero(n.ra, 7)}° · δ ${numero(n.dec, 7)}°`, catalogo);
  pannello.innerHTML = `<header>
      <span class="punto grande" style="background:${COLORI_NEBULOSE[n.tipo]}"></span>
      <div><h2>${nomeNebulosa(n.i)}</h2><p class="tipo">${t(`neb_tipo_${n.tipo}`)}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>
    <table class="dati">${righe}</table>
    <p class="nota">${t(`neb_nota_${n.tipo}`)} ${n.con_distanza ? '' : t('neb_nota_cielo')} ${t('neb_nota_colori')}</p>`;
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
}

// ---------- Pianeta Nove: ipotesi e misura dell'allineamento sul catalogo JPL ----------
const COLORI_P9 = { prima: '#7fb0ff', dopo: '#ff8ad8', pianeta: '#ff6b5a' };
let p9 = null;
let p9InScena = false;

async function apriPianetaNove() {
  $('#p9').hidden = false;
  const el = $('#p9-contenuto');
  if (!p9) {
    el.innerHTML = `<p class="nota">${t('caricamento')}</p>`;
    try {
      p9 = await richiesta('pianeta_nove');
    } catch (e) {
      el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
      return;
    }
  }
  disegnaPianetaNove();
}

// grafico polare della longitudine del perielio: 0 gradi a destra, verso antiorario
function polareP9(d) {
  const W = 380; const c = W / 2; const R = 140;
  const P = (gradi, r) => [c + r * Math.cos(gradi * Math.PI / 180), c - r * Math.sin(gradi * Math.PI / 180)];
  const bb = d.batygin_brown_2016;
  const [a1, a2] = [bb.varpi_gradi - bb.varpi_errore, bb.varpi_gradi + bb.varpi_errore];
  const [x1, y1] = P(a1, R); const [x2, y2] = P(a2, R);
  const settore = `<path d="M${c},${c}L${x1.toFixed(1)},${y1.toFixed(1)}A${R},${R} 0 0 0 ${x2.toFixed(1)},${y2.toFixed(1)}Z" class="p9-settore"/>`;
  const tacche = [0, 90, 180, 270].map((g) => {
    const [x, y] = P(g, R); const [xt, yt] = P(g, R + 18);
    return `<line x1="${c}" y1="${c}" x2="${x}" y2="${y}" class="kw-griglia"/><text x="${xt}" y="${yt + 4}" text-anchor="middle">${g}°</text>`;
  }).join('');
  const m = d.pianeta_nove.massima_verosimiglianza;
  const [xp, yp] = P(m.varpi_gradi, R + 4);
  const [xl, yl] = P(m.varpi_gradi, R * 0.55);
  const punti = d.oggetti.map((o) => {
    const [x, y] = P(o.varpi_gradi, o.gruppo === 'prima' ? R : R * 0.84);
    return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.5" fill="${COLORI_P9[o.gruppo]}"><title>${o.titolo}: ${Math.round(o.varpi_gradi)}°</title></circle>`;
  }).join('');
  const frecce = ['prima', 'dopo'].map((g) => {
    const s = d.statistiche[g];
    if (!s?.varpi_R) return '';
    const [x, y] = P(s.varpi_medio_gradi, s.varpi_R * R);
    return `<line x1="${c}" y1="${c}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" stroke="${COLORI_P9[g]}" stroke-width="3" marker-end="url(#p9-punta-${g})"/>`;
  }).join('');
  const punte = ['prima', 'dopo'].map((g) => `<marker id="p9-punta-${g}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0L10,5L0,10Z" fill="${COLORI_P9[g]}"/></marker>`).join('');
  return `<svg class="p9-polare" viewBox="0 0 ${W} ${W}" role="img" aria-label="${t('p9_grafico')}">
    <defs>${punte}</defs>
    ${settore}
    <circle cx="${c}" cy="${c}" r="${R}" class="p9-cerchio"/><circle cx="${c}" cy="${c}" r="${R * 0.84}" class="p9-cerchio"/>
    ${tacche}
    <line x1="${c}" y1="${c}" x2="${xp.toFixed(1)}" y2="${yp.toFixed(1)}" class="p9-pianeta"/>
    <text x="${xl.toFixed(1)}" y="${(yl - 6).toFixed(1)}" text-anchor="middle" class="p9-pianeta-t">${t('p9_pianeta')}</text>
    ${punti}${frecce}
  </svg>`;
}

function disegnaPianetaNove() {
  const d = p9;
  const el = $('#p9-contenuto');
  const fisso = (x, cifre) => x.toFixed(cifre).replace('.', linguaCorrente() === 'it' ? ',' : '.');
  const gradi = (x) => `${Math.round(x)}°`;
  const stima = (v, u) => `${numero(v[0], 3)}${u} <span class="nota">(${numero(v[1], 3)} · ${numero(v[2], 3)})</span>`;
  const s = d.pianeta_nove.stima;
  const m = d.pianeta_nove.massima_verosimiglianza;
  const st = d.statistiche;
  const prob = (p) => (p < 0.001 ? (linguaCorrente() === 'it' ? '< 0,001' : '< 0.001') : fisso(p, 3));
  const riga = (g) => {
    const x = st[g];
    if (!x || x.n < 2) return `<tr><td>${t(`p9_${g}`)}</td><td>${intero(x?.n ?? 0)}</td><td colspan="6"></td></tr>`;
    return `<tr><td><span class="p9-chiave" style="background:${COLORI_P9[g] ?? '#9aa3b5'}"></span> ${t(`p9_${g}`)}</td><td>${intero(x.n)}</td><td>${fisso(x.varpi_R, 3)} <span class="nota">(${fisso(x.varpi_R_caso_mediana, 3)})</span></td><td>${gradi(x.varpi_medio_gradi)}</td><td>${prob(x.varpi_p)}</td><td>${fisso(x.poli_P, 3)} <span class="nota">(${fisso(x.poli_P_caso_mediana, 3)})</span></td><td>${gradi(x.nodo_medio_gradi)}</td><td>${prob(x.poli_p)}</td></tr>`;
  };
  const n1 = d.oggetti.filter((o) => o.gruppo === 'prima').length;
  const dopo = st.dopo;
  el.innerHTML = `
    <p>${t('p9_intro')}</p>
    <h3>${t('p9_ipotesi')}</h3>
    <table class="dati">
      <tr><th></th><th>${t('p9_massa')}</th><th>${t('p9_semiasse')}</th><th>${t('p9_perielio')}</th><th>${t('p9_inclinazione')}</th><th>e</th><th>ϖ</th><th>Ω</th></tr>
      <tr><td>${t('p9_stima')}</td><td>${stima(s.massa_terre, ' M⊕')}</td><td>${stima(s.a_ua, ` ${t('u_ua')}`)}</td><td>${stima(s.q_ua, ` ${t('u_ua')}`)}</td><td>${stima(s.i_gradi, '°')}</td><td></td><td></td><td></td></tr>
      <tr><td>${t('p9_verosimiglianza')}</td><td>${numero(m.massa_terre, 2)} M⊕</td><td>${intero(m.a_ua)} ${t('u_ua')}</td><td>${intero(Math.round(m.a_ua * (1 - m.e)))} ${t('u_ua')}</td><td>${gradi(m.i_gradi)}</td><td>${fisso(m.e, 2)}</td><td>${gradi(m.varpi_gradi)}</td><td>${gradi(m.nodo_gradi)}</td></tr>
    </table>
    <p class="nota">${t('p9_nota_ipotesi')}</p>
    <div class="ap-comandi"><button type="button" id="p9-scena">${t(p9InScena ? 'p9_togli' : 'p9_mostra')}</button></div>
    <p class="nota">${t('p9_nota_scena')}</p>
    <h3>${t('p9_misura')}</h3>
    <p>${t('p9_metodo', { n: intero(d.oggetti.length), n1: intero(n1), n2: intero(d.oggetti.length - n1), a1: intero(d.selezione.a_min), a2: intero(d.selezione.a_max), q: intero(d.selezione.q_min), anno: d.anno_divisione, c: intero(d.campioni_caso) })}</p>
    ${polareP9(d)}
    <p class="nota">${t('p9_legenda')}</p>
    <table class="dati">
      <tr><th>${t('p9_campione')}</th><th>${t('p9_oggetti')}</th><th>${t('p9_R')}</th><th>${t('p9_varpi_medio')}</th><th>p</th><th>${t('p9_P')}</th><th>${t('p9_nodo_medio')}</th><th>p</th></tr>
      ${riga('tutti')}${riga('prima')}${riga('dopo')}
    </table>
    <p class="nota">${t('p9_nota_tabella')}</p>
    <p>${t('p9_lettura')}${dopo?.n >= 2 ? ` ${t('p9_lettura_dopo', { d: Math.round(Math.abs(dopo.distanza_da_pianeta_nove_gradi)), n: intero(dopo.n) })}` : ''}</p>
    <h3>${t('p9_elenco')}</h3>
    <table class="dati">
      <tr><th>${t('p9_oggetto')}</th><th>${t('p9_anno')}</th><th>a</th><th>q</th><th>i</th><th>ϖ</th></tr>
      ${d.oggetti.map((o) => `<tr><td><span class="p9-chiave" style="background:${COLORI_P9[o.gruppo]}"></span> <button type="button" class="p9-oggetto" data-indice="${o.indice}">${o.titolo}</button>${o.epoca_catalogo ? '' : ' *'}</td><td>${o.anno ?? '—'}</td><td>${intero(Math.round(o.a_ua))} ${t('u_ua')}</td><td>${fisso(o.q_ua, 1)} ${t('u_ua')}</td><td>${fisso(o.i_gradi, 1)}°</td><td>${gradi(o.varpi_gradi)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('p9_nota_oggetti', { k: intero(d.fuori_epoca) })} ${t('fonte')}: ${d.fonte_dati}; ${d.batygin_brown_2016.fonte}; ${d.pianeta_nove.fonte}; ${d.napier.fonte}.</p>`;
  $('#p9-scena').onclick = () => { if (p9InScena) togliPianetaNove(); else mostraPianetaNove(); };
  for (const b of el.querySelectorAll('.p9-oggetto')) {
    b.onclick = () => { $('#p9').hidden = true; vediPiccolo(`pc:${b.dataset.indice}`, true); };
  }
}

async function mostraPianetaNove() {
  if (!scena.piccoli || !p9) { avviso(t('errore_piccoli')); return; }
  $('#p9').hidden = true;
  await vediSistemaSolare();
  scena.piccoli.impostaIpotesi(p9.oggetti, p9.pianeta_nove.massima_verosimiglianza, COLORI_P9, t('p9_etichetta'));
  p9InScena = true;
  // da circa 1200 UA: dentro la dissolvenza del catalogo, con l'orbita del Pianeta Nove intera
  scena.centra('sole', true, 1200 * UA_KM);
}

function togliPianetaNove() {
  scena.piccoli?.togliIpotesi();
  p9InScena = false;
  if (p9 && !$('#p9').hidden) disegnaPianetaNove();
}

function ilsUtc(iso) { return iso ? iso.replace('T', ' ').replace('Z', '').slice(0, 19) : t('nd'); }

// passaggio con la spinta scelta; la prima volta anche quello senza spinta (linea grigia)
async function calcolaApophis(spinta) {
  if (apophis.inCorso) return;
  if (!Number.isFinite(spinta) || Math.abs(spinta) > 100) { avviso(t('errore_spinta_non_valida')); return; }
  apophis.inCorso = true;
  apophis.spinta = spinta;
  disegnaApophis();
  try {
    const d = await richiesta('apophis', { spinta_mm_s: spinta });
    if (!apophis.base) apophis.base = spinta ? (await richiesta('apophis', { spinta_mm_s: 0 })).risultato : d.risultato;
    apophis.dati = d;
    if (!scena.incontro) scena.incontro = new IncontroApophis(scena, schedePiccoli.get(d.indice)?.titolo ?? d.corpo);
    scena.incontro.imposta(d, apophis.base);
    if (d.indice !== null) scena.piccoli?.impostaEsterna(d.indice, () => scena.incontro.eliocentrica());
    aggiornaTempoGalattico();
  } catch (e) {
    avviso(messaggioErrore(e));
  } finally {
    apophis.inCorso = false;
    disegnaApophis();
  }
}

function disegnaApophis() {
  const el = $('#ap-esperimento');
  if (!el) return;
  const d = apophis.dati;
  const rTerra = d?.r_terra_km ?? 6378.1366;
  const km = (x) => `${intero(Math.round(x))} km`;
  const raggi = (x) => `${numero(x / rTerra, 3)} R⊕`;
  let html = `<p class="nota">${t('ap_intro')}</p>
    <div class="ap-comandi">
      <label>${t('ap_spinta')} <input type="number" id="ap-spinta" min="-100" max="100" step="0.1" value="${apophis.spinta}"> mm/s</label>
      <button type="button" id="ap-calcola" class="primario"${apophis.inCorso ? ' disabled' : ''}>${t('ap_calcola')}</button>
    </div>
    <div class="ap-comandi">
      <button type="button" id="ap-dart"${apophis.inCorso ? ' disabled' : ''}>${t('ap_dart', { v: numero(d?.dart_mm_s ?? 2.7, 3) })}</button>
      <button type="button" id="ap-zero"${apophis.inCorso ? ' disabled' : ''}>${t('ap_senza')}</button>
      <button type="button" id="ap-vai"${d ? '' : ' disabled'}>${t('ap_vai')}</button>
    </div>`;
  if (apophis.inCorso) html += `<p class="nota">${t('ap_in_corso')}</p>`;
  if (d) {
    const r = d.risultato;
    const b = d.senza_spinta;
    const j = d.riferimento;
    const jkm = j.distanza_ua * 149597870.7;
    html += `<table class="dati compatta">
      <tr><th></th><th>${t('ap_distanza')}</th><th>${t('ap_istante')}</th><th>${t('ap_velocita')}</th></tr>
      <tr><td>${t('ap_jpl')}</td><td>${km(jkm)}<br>${raggi(jkm)}</td><td>${j.data_tdb} TDB</td><td>${numero(j.v_rel_km_s, 4)} km/s</td></tr>
      <tr><td>${t('ap_senza_spinta')}</td><td>${km(b.distanza_min_km)}<br>${raggi(b.distanza_min_km)}</td><td>${ilsUtc(b.data_utc_min)} UTC</td><td>${numero(b.v_rel_km_s, 4)} km/s</td></tr>
      ${r.spinta_mm_s ? `<tr><td>${t('ap_con_spinta', { v: conSegno(r.spinta_mm_s, 3) })}</td><td>${km(r.distanza_min_km)}<br>${raggi(r.distanza_min_km)}</td><td>${ilsUtc(r.data_utc_min)} UTC</td><td>${numero(r.v_rel_km_s, 4)} km/s</td></tr>` : ''}
    </table>`;
    if (r.spinta_mm_s) {
      const dd = r.distanza_min_km - b.distanza_min_km;
      const dt = (r.jd_tdb_min - b.jd_tdb_min) * 86400;
      html += `<p>${t('ap_differenza', { d: `${dd >= 0 ? '+' : '−'}${intero(Math.round(Math.abs(dd)))}`, s: `${dt >= 0 ? '+' : '−'}${intero(Math.round(Math.abs(dt)))}` })}</p>`;
    }
    if (r.impatto) html += `<p><span class="esito ko">${t('ap_impatto')}</span></p>`;
    html += `<p class="nota">${t('ap_legenda')}</p>
      <p class="nota">${t('ap_nota')} ${t('fonte')}: ${d.fonte_stato}; ${j.fonte}; ${t('ap_fonte_dart')}.</p>`;
  }
  el.innerHTML = html;
  const valore = () => Number(String($('#ap-spinta').value).replace(',', '.'));
  $('#ap-calcola').onclick = () => calcolaApophis(valore());
  $('#ap-spinta').onkeydown = (e) => { if (e.key === 'Enter') calcolaApophis(valore()); };
  $('#ap-dart').onclick = () => calcolaApophis(d?.dart_mm_s ?? 2.7);
  $('#ap-zero').onclick = () => calcolaApophis(0);
  $('#ap-vai').onclick = vaiAlPassaggio;
}

// porta la scena all'istante della distanza minima, con la Terra al centro
async function vaiAlPassaggio() {
  const r = apophis.dati?.risultato;
  if (!r?.data_utc_min) return;
  const id = scena.selezionato;
  await vaiAllaData(`${r.data_utc_min.slice(0, 16)}:00Z`);
  scena.selezionato = id;
  scena.centra('terra', true, 4e5);
}

// Apophis dal riquadro di asteroidi e comete: lo trova nel catalogo e apre il suo pannello
async function apriApophis() {
  try {
    const trovati = (await richiesta('piccoli_corpi', { cerca: String(NUMERO_APOPHIS) })).risultati;
    const indice = trovati.find((x) => x.titolo.startsWith(`${NUMERO_APOPHIS} `))?.indice ?? trovati[0]?.indice;
    if (indice === undefined) { avviso(t('errore_piccoli')); return; }
    await vediPiccolo(`pc:${indice}`, true);
  } catch {
    avviso(t('errore_piccoli'));
  }
}

async function apriKirkwood() {
  $('#kirkwood').hidden = false;
  const el = $('#kirkwood-contenuto');
  if (!kirkwood) {
    el.innerHTML = `<p class="nota">${t('caricamento')}</p>`;
    try {
      kirkwood = await richiesta('kirkwood');
    } catch (e) {
      el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
      return;
    }
  }
  disegnaKirkwood(false);
}

// istogramma dei semiassi con le risonanze di moto medio con Giove
function disegnaKirkwood(log) {
  const k = kirkwood;
  const el = $('#kirkwood-contenuto');
  const W = 860; const H = 320;
  const x0 = 56; const x1 = W - 12; const y0 = 30; const y1 = H - 34;
  const [a0, a1] = k.bordi;
  const X = (a) => x0 + (a - a0) / (a1 - a0) * (x1 - x0);
  const massimo = Math.max(...k.conteggi);
  const Y = (c) => y1 - (log ? Math.log10(1 + c) / Math.log10(1 + massimo) : c / massimo) * (y1 - y0);
  let tracciato = `M${X(a0).toFixed(1)},${y1}`;
  k.conteggi.forEach((c, i) => {
    const y = Y(c).toFixed(1);
    tracciato += `L${X(a0 + i * k.passo_ua).toFixed(1)},${y}L${X(a0 + (i + 1) * k.passo_ua).toFixed(1)},${y}`;
  });
  tracciato += `L${X(a1).toFixed(1)},${y1}Z`;
  const tacche = [];
  for (let a = a0; a <= a1 + 1e-9; a += 0.5) {
    tacche.push(`<line x1="${X(a)}" x2="${X(a)}" y1="${y1}" y2="${y1 + 5}" class="kw-asse"/><text x="${X(a)}" y="${y1 + 18}" text-anchor="middle">${numero(a, 2)}</text>`);
  }
  const valori = log ? [1, 10, 100, 1000, 10000].filter((v) => v <= massimo) : [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(f * massimo));
  for (const v of valori) {
    tacche.push(`<line x1="${x0 - 5}" x2="${x1}" y1="${Y(v)}" y2="${Y(v)}" class="kw-griglia"/><text x="${x0 - 8}" y="${Y(v) + 4}" text-anchor="end">${intero(v)}</text>`);
  }
  const linee = k.risonanze.map((r, i) => {
    const x = X(r.a_prevista_ua);
    const yt = y0 - 8 - (i % 2) * 12 + 12;
    return `<line x1="${x}" x2="${x}" y1="${y0 + 6}" y2="${y1}" class="kw-${r.tipo}"/><text x="${x}" y="${yt}" text-anchor="middle" class="kw-${r.tipo}-t">${r.p}:${r.q}</text>`;
  }).join('');
  // quattro decimali: il passo dell'istogramma e' 0,005 UA
  const fisso = (x) => x.toFixed(4).replace('.', linguaCorrente() === 'it' ? ',' : '.');
  const ua = (x) => `${fisso(x)} ${t('u_ua')}`;
  el.innerHTML = `
    <p>${t('kw_intro')}</p>
    <label class="spunta"><input type="checkbox" id="kw-log"${log ? ' checked' : ''}> <span>${t('kw_log')}</span></label>
    <svg class="kw-grafico" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t('kw_titolo')}">
      <path d="${tracciato}" class="kw-barre"/>
      ${tacche.join('')}
      <line x1="${x0}" x2="${x1}" y1="${y1}" y2="${y1}" class="kw-asse"/>
      ${linee}
      <text x="${(x0 + x1) / 2}" y="${H - 2}" text-anchor="middle">${t('kw_asse_x')}</text>
      <text x="14" y="${(y0 + y1) / 2}" text-anchor="middle" transform="rotate(-90 14 ${(y0 + y1) / 2})">${t('kw_asse_y', { p: numero(k.passo_ua, 3) })}</text>
    </svg>
    <p class="nota"><span class="kw-chiave lacuna"></span> ${t('kw_chiave_lacuna')} · <span class="kw-chiave gruppo"></span> ${t('kw_chiave_gruppo')}</p>
    <table class="dati">
      <tr><th>${t('kw_risonanza')}</th><th>${t('kw_tipo')}</th><th>${t('kw_prevista')}</th><th>${t('kw_misurata')}</th><th>${t('col_scarto')}</th><th>${t('kw_conteggio')}</th></tr>
      ${k.risonanze.map((r) => `<tr><td>${r.p}:${r.q}</td><td>${t(`kw_${r.tipo}`)}</td><td>${ua(r.a_prevista_ua)}</td><td>${ua(r.a_misurata_ua)}</td><td>${Math.abs(r.scarto_ua) < 5e-5 ? '' : r.scarto_ua < 0 ? '−' : '+'}${fisso(Math.abs(r.scarto_ua))} ${t('u_ua')}</td><td>${intero(r.conteggio)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('kw_nota', { n: intero(k.asteroidi), h: intero(k.hilda), tr: intero(k.troiani), aj: numero(k.a_giove_ua, 9) })} ${t('fonte')}: ${t('kw_fonte_dati')}; ${k.fonte_giove}.</p>`;
  $('#kw-log').onchange = (e) => disegnaKirkwood(e.target.checked);
}

// ---------- bracci e barra della Galassia (a scelta) ----------
function preferenzaBracci() {
  try { return localStorage.getItem('planetarium.bracci') === '1'; } catch { return false; }
}

async function mostraBracci(attivi) {
  try { localStorage.setItem('planetarium.bracci', attivi ? '1' : '0'); } catch { /* memoria non disponibile */ }
  const m = scena?.modello;
  if (!m || !galassia) return;
  if (attivi && !m.struttura) {
    // un solo caricamento anche con chiamate ravvicinate
    if (!m.caricamentoStruttura) {
      m.caricamentoStruttura = fetch(galassia.struttura.campione)
        .then((r) => { if (!r.ok) throw new Error('struttura'); return r.arrayBuffer(); })
        .then((buf) => { if (!m.struttura) m.impostaStruttura(new Float32Array(buf), galassia.struttura); });
    }
    try {
      await m.caricamentoStruttura;
    } catch {
      m.caricamentoStruttura = null;
      avviso(t('errore_galassia'));
      return;
    }
  }
  m.mostraStruttura = attivi;
  if (scena.selezionato === 'galassia:centro') { $('#pannello').dataset.id = ''; aggiornaPannello(); }
}

function curvaRotazioneSvg(c) {
  const L = 300; const H = 170; const m = { s: 38, d: 8, a: 8, b: 26 };
  const xMax = 30; const yMax = 320;
  const x = (r) => m.s + (r / xMax) * (L - m.s - m.d);
  const y = (v) => H - m.b - (v / yMax) * (H - m.a - m.b);
  const linea = (vs, colore, spessore = 1.4) => `<polyline fill="none" stroke="${colore}" stroke-width="${spessore}" points="${c.R_kpc.map((r, k) => `${x(r).toFixed(1)},${y(vs[k]).toFixed(1)}`).join(' ')}"/>`;
  const assi = [0, 10, 20, 30].map((r) => `<text x="${x(r)}" y="${H - 8}" text-anchor="middle">${r}</text>`).join('')
    + [0, 100, 200, 300].map((v) => `<text x="${m.s - 4}" y="${y(v) + 4}" text-anchor="end">${v}</text><line x1="${m.s}" x2="${L - m.d}" y1="${y(v)}" y2="${y(v)}" stroke="rgba(255,255,255,0.08)"/>`).join('');
  return `<svg class="curva" viewBox="0 0 ${L} ${H}" role="img" aria-label="${t('gal_curva')}">
    ${assi}
    <line x1="${x(c.R0_kpc)}" x2="${x(c.R0_kpc)}" y1="${y(0)}" y2="${y(yMax)}" stroke="#ffe28a" stroke-dasharray="3 3"/>
    ${linea(c.componenti_km_s.dischi_e_gas, '#8fb7cf')}${linea(c.componenti_km_s.bulge, '#d8bd8e')}${linea(c.componenti_km_s.alone, '#b48ae0')}
    ${linea(c.totale_km_s, '#ffffff', 2)}
    <text x="${m.s + 4}" y="${m.a + 8}" class="unita">km/s</text><text x="${(x(20) + x(30)) / 2}" y="${H - 8}" text-anchor="middle" class="unita">R (kpc)</text>
  </svg>
  <p class="legenda"><span style="color:#fff">■</span> ${t('gal_totale')} · <span style="color:#8fb7cf">■</span> ${t('gal_dischi')} · <span style="color:#d8bd8e">■</span> ${t('gal_bulge')} · <span style="color:#b48ae0">■</span> ${t('gal_alone')} · <span style="color:#ffe28a">┆</span> ${t('gal_sole')}</p>`;
}

function pannelloGalassia() {
  const pannello = $('#pannello');
  if (pannello.dataset.id === 'galassia:centro') return;
  pannello.dataset.id = 'galassia:centro';
  pannello.hidden = false;
  const d = galassia;
  const testa = `<header>
      <span class="punto grande" style="background:#ffb46b"></span>
      <div><h2>${t('centro_galattico')}</h2><p class="tipo">${t('tipo_galassia')}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>`;
  if (!d) {
    pannello.innerHTML = `${testa}<p class="nota">${t('caricamento')}</p>`;
  } else {
    const o = d.orbita;
    const vc = d.curva.vc_sole_km_s;
    const periodo = 2 * Math.PI * d.R0_kpc * 3.0856775814913673e16 / vc / (365.25 * 86400);
    const lim = d.limite_moto;
    const fonte = 'McMillan 2017 · galpy';
    pannello.innerHTML = `${testa}
      <p class="tipo"><span class="natura indicativa">${t('natura_modello')}</span> ${fonte}${d.curva.fattore_alone !== 1 ? ` · <span class="natura modificato">${t('natura_modificato')}</span>` : ''}</p>
      <h3>${t('gal_curva')}</h3>
      ${curvaRotazioneSvg(d.curva)}
      <h3>${t('gal_sole_titolo')}</h3>
      <table>
        ${riga(t('gal_R0'), `${numero(d.R0_kpc, 3)} kpc`, 'McMillan 2017')}
        ${riga(t('gal_z0'), `${numero(d.z_sole_kpc * 1000, 3)} pc`, 'Bennett & Bovy 2019')}
        ${riga(t('gal_moto_solare'), `(${d.moto_solare_km_s.map((v) => numero(v, 4)).join('; ')}) km/s`, 'Schönrich et al. 2010')}
        ${riga(t('gal_vc'), `${numero(vc, 4)} km/s`, t('derivato'))}
        ${riga(t('gal_v_sole'), `${numero(o.v_sole_km_s, 4)} km/s`, t('derivato'))}
        ${riga(t('gal_periodo_circolare'), etaLeggibile(periodo), '2π R0 / vc')}
        ${riga(t('gal_periodo_azimutale'), o.periodo_azimutale_anni ? etaLeggibile(o.periodo_azimutale_anni) : t('nd'), t('gal_orbita_integrata'))}
        ${riga(t('gal_periodo_radiale'), o.periodo_radiale_anni ? etaLeggibile(o.periodo_radiale_anni) : t('nd'), t('gal_orbita_integrata'))}
        ${riga(t('gal_raggi'), `${numero(o.R_min_kpc, 4)} · ${numero(o.R_max_kpc, 4)} kpc`, t('gal_orbita_integrata'))}
        ${riga(t('gal_zmax'), `${numero(o.z_max_kpc * 1000, 3)} pc`, t('gal_orbita_integrata'))}
        ${riga(t('gal_legata'), t(o.legata ? 'si' : 'no'), t('gal_orbita_integrata'))}
      </table>
      <h3>${t('gal_materia_oscura')}</h3>
      <table>
        ${riga(t('gal_fattore_alone'), numero(d.curva.fattore_alone, 3), t('gal_dal_laboratorio'))}
        ${riga(t('gal_rho_dm'), `${numero(d.rho_dm_locale_msun_pc3, 4)} M☉/pc³`, t('derivato'))}
      </table>
      <h3>${t('gal_struttura_titolo')}</h3>
      <table>
        ${riga(t('gal_bracci'), t($('#chk-bracci').checked ? 'gal_mostrati' : 'gal_nascosti'), 'Reid et al. 2019')}
        ${riga(t('gal_omega_bracci'), `${numero(d.struttura.omega_bracci_km_s_kpc[0], 3)} ± ${numero(d.struttura.omega_bracci_km_s_kpc[1], 2)} km/s/kpc`, 'Dias et al. 2019')}
        ${riga(t('gal_barra_angolo'), `${numero(d.struttura.barra.angolo_gradi, 3)}°`, 'Wegg et al. 2015')}
        ${riga(t('gal_omega_barra'), `${numero(d.struttura.omega_barra_km_s_kpc[0], 3)} ± ${numero(d.struttura.omega_barra_km_s_kpc[1], 2)} km/s/kpc`, 'Portail et al. 2017')}
        ${riga(t('gal_struttura_limite'), `± ${durataAnni(d.struttura.bracci_anni)} · ± ${durataAnni(d.struttura.barra_anni)}`, t('gal_struttura_criterio', { g: intero(d.struttura.incertezza_angolo_gradi) }))}
      </table>
      <p class="nota">${t('nota_struttura', { e: intero(d.struttura.estensione_bracci_gradi) })}</p>
      <h3>${t('gal_stelle_titolo')}</h3>
      <table>
        ${riga(t('gal_limite_moto'), lim ? `± ${durataAnni(lim.limite_anni)}` : t('gal_in_calcolo'), t('derivato'))}
        ${riga(t('gal_gaia'), d.gaia_dr3 ? `${intero(d.gaia_dr3.n)} (${livelliGaia.filter((l) => l.stato === 'fatto').length}/${livelliGaia.length} ${t('gal_livelli')})` : t('gal_gaia_in_preparazione'), 'Gaia DR3')}
      </table>
      <p class="nota">${t('nota_galassia', { soglia: lim ? numero(lim.criterio.errore_relativo * 100, 2) : '1', p: lim ? lim.criterio.percentile : 95, n: lim ? intero(lim.stelle) : '2000' })}</p>
      <button id="pannello-centra">${t('vai_galassia')}</button>`;
    $('#pannello-centra').onclick = vediGalassia;
  }
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
}

// la Galassia vista da sopra il piano, a circa 25 kpc dal centro
function vediGalassia() {
  if (!scena.modello) return;
  scena.selezionato = 'galassia:centro';
  aggiornaPannello();
  scena.centra('galassia:centro', true, 8e17);
}

// ---------- Gruppo Locale ----------
// Realizzazioni Monte Carlo di Sawala e colleghi (2025): probabilita' di fusione con Andromeda,
// tempi, traiettorie. Il calcolo dura qualche minuto e si fa una volta per insieme e variante.
let gruppo = null;               // ultimo messaggio gruppo_locale
const sceltaGruppo = { insieme: 'mw_m31_m33_lmc', variante: 'gaia_dr3' };
let attesaGruppo = null;

async function caricaGruppo() {
  clearTimeout(attesaGruppo);
  if (!scena?.modello) { attesaGruppo = setTimeout(caricaGruppo, 3000); return; }
  const { insieme, variante } = sceltaGruppo;
  try {
    const d = await richiesta('gruppo_locale', { insieme, variante });
    if (insieme !== sceltaGruppo.insieme || variante !== sceltaGruppo.variante) return;
    gruppo = d;
    if (d.in_calcolo) {
      attesaGruppo = setTimeout(caricaGruppo, 5000);
    } else {
      const r = await fetch(d.binario);
      if (!r.ok) throw new Error('gruppo');
      const binario = new Float32Array(await r.arrayBuffer());
      if (!scena.gruppo) scena.gruppo = new GruppoLocale(scena, d, binario, nomeDi);
      else scena.gruppo.imposta(d, binario);
      aggiornaTempoGalattico();
      preparaRicerca();
    }
    if (scena.selezionato?.startsWith('gruppo:')) { $('#pannello').dataset.id = ''; aggiornaPannello(); }
  } catch {
    avviso(t('errore_gruppo'));
  }
}

function distanzaDaModulo(dmod) { return 10 ** (dmod / 5 + 1); }  // parsec

function sopravvivenzaSvg(c, dtGyr) {
  const L = 300; const H = 164; const m = { s: 34, d: 8, a: 8, b: 40 };
  const xMax = 10;
  const x = (g) => m.s + (g / xMax) * (L - m.s - m.d);
  const y = (f) => H - m.b - f * (H - m.a - m.b);
  const n = c.sopravvivenza.length;
  const punti = c.sopravvivenza.map((f, k) => `${x(k * xMax / (n - 1)).toFixed(1)},${y(f).toFixed(1)}`).join(' ');
  const assi = [0, 2, 4, 6, 8, 10].map((g) => `<text x="${x(g)}" y="${H - m.b + 14}" text-anchor="middle">${g}</text>`).join('')
    + [0, 0.5, 1].map((f) => `<text x="${m.s - 4}" y="${y(f) + 4}" text-anchor="end">${intero(f * 100)}%</text><line x1="${m.s}" x2="${L - m.d}" y1="${y(f)}" y2="${y(f)}" stroke="rgba(255,255,255,0.08)"/>`).join('');
  const ora = Math.min(Math.max(dtGyr, 0), xMax);
  return `<svg class="curva" viewBox="0 0 ${L} ${H}" role="img" aria-label="${t('gl_sopravvivenza')}">
    ${assi}
    <polyline fill="none" stroke="#ff9ec7" stroke-width="2" points="${punti}"/>
    <line id="gl-cursore" x1="${x(ora)}" x2="${x(ora)}" y1="${y(0)}" y2="${y(1)}" stroke="#ffe28a" stroke-dasharray="3 3"/>
    <text x="${(m.s + L - m.d) / 2}" y="${H - 6}" text-anchor="middle" class="unita">${t('gl_asse_gyr')}</text>
  </svg>`;
}

// ---------- Esperimento «L'orizzonte degli eventi» ----------
let datiOrizzonte = null;
let vistaOrizzonte = null;
const sceltaOrizzonte = { massa: 21.2, preset: 'cygx1', x: 30, sonda: 3 };
const B_CRITICO_ORIZZONTE = Math.sqrt(27);

// distanza dell'osservatore e della sonda in raggi di Schwarzschild, cursori in scala logaritmica
const OR_X = [1.2, 500];
const OR_SONDA = [1, 100];
const OR_MASSA = [0.5, 10.5];          // logaritmo della massa in masse solari
function daCursoreLog(s, [a, b]) { return a * (b / a) ** (s / 1000); }
function cursoreLog(v, [a, b]) { return Math.round(1000 * Math.log(v / a) / Math.log(b / a)); }

async function apriOrizzonte() {
  $('#orizzonte').hidden = false;
  const el = $('#orizzonte-contenuto');
  if (!datiOrizzonte) {
    el.innerHTML = `<p class="nota">${t('caricamento')}</p>`;
    try {
      datiOrizzonte = await richiesta('orizzonte');
    } catch (e) {
      el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
      return;
    }
  }
  disegnaOrizzonte();
}

function chiudiOrizzonte() {
  $('#orizzonte').hidden = true;
  vistaOrizzonte?.ferma();
}

function lunghezzaOrizzonte(km) {
  return km < 1e7 ? `${numero(km, 4)} km` : `${numero(km / 149597870.7, 4)} ${t('u_ua')}`;
}

function tempoOrizzonte(s) {
  if (s <= 0) return '0';
  if (s < 1e-3) return `${numero(s * 1e6, 3)} µs`;
  if (s < 1) return `${numero(s * 1e3, 3)} ms`;
  if (s < 120) return `${numero(s, 3)} s`;
  if (s < 7200) return `${numero(s / 60, 3)} min`;
  if (s < 172800) return `${numero(s / 3600, 3)} h`;
  if (s < 2 * 365.25 * 86400) return `${numero(s / 86400, 3)} ${t('u_giorni')}`;
  return `${numero(s / (365.25 * 86400), 3)} ${t('u_anni')}`;
}

// diametro angolare dell'ombra visto da un osservatore fermo a x raggi di Schwarzschild
// (r_c = 2x in unita' di M): sin(alfa) = b_c sqrt(1 - 2/r_c) / r_c, oltre la sfera dei fotoni
// l'ombra occupa piu' di meta' cielo
function ombraVista(x) {
  const rc = 2 * x;
  const s = Math.min(1, B_CRITICO_ORIZZONTE * Math.sqrt(1 - 2 / rc) / rc);
  const a = Math.asin(s);
  return 2 * (rc >= 3 ? a : Math.PI - a) * 180 / Math.PI;
}

function disegnaOrizzonte() {
  const d = datiOrizzonte;
  const el = $('#orizzonte-contenuto');
  const opzioni = d.masse.map((m) => `<option value="${m.id}"${m.id === sceltaOrizzonte.preset ? ' selected' : ''}>${m.nome} (${numero(m.massa, 3)} M☉)</option>`).join('');
  el.innerHTML = `
    <p>${t('or_intro')}</p>
    <div class="or-vista">
      <div class="or-quadro">
        <canvas id="or-canvas" class="or-canvas" aria-label="${t('or_titolo')}"></canvas>
        <p class="nota">${t('or_trascina')}</p>
      </div>
      <div class="or-comandi">
        <label>${t('or_massa')} <select id="or-preset">${opzioni}<option value=""${sceltaOrizzonte.preset ? '' : ' selected'}>${t('or_massa_libera')}</option></select></label>
        <label class="or-riga">${t('or_massa_cursore')} <input type="range" id="or-massa" min="0" max="1000" value="${Math.round((Math.log10(sceltaOrizzonte.massa) - OR_MASSA[0]) / (OR_MASSA[1] - OR_MASSA[0]) * 1000)}"> <span id="or-massa-v"></span></label>
        <label class="or-riga">${t('or_distanza')} <input type="range" id="or-x" min="0" max="1000" value="${cursoreLog(sceltaOrizzonte.x, OR_X)}"> <span id="or-x-v"></span></label>
        <label class="or-riga">${t('or_inclinazione')} <input type="range" id="or-inc" min="1" max="179" value="80"> <span id="or-inc-v"></span></label>
        <label class="spunta"><input type="checkbox" id="or-disco" checked> ${t('or_disco')}</label>
        <label class="or-riga">${t('or_raggio_disco')} <input type="range" id="or-rest" min="8" max="60" value="24"> <span id="or-rest-v"></span></label>
        <label class="spunta"><input type="checkbox" id="or-doppler" checked> ${t('or_doppler')}</label>
        <label class="spunta"><input type="checkbox" id="or-griglia" checked> ${t('or_griglia')}</label>
        <label class="or-riga">${t('or_esposizione')} <input type="range" id="or-esp" min="0" max="1000" value="260"></label>
        <div class="ap-comandi"><button type="button" id="or-avvicina">${t('or_avvicinati')}</button><button type="button" id="or-iniziale">${t('or_ripristina')}</button></div>
        <h3>${t('or_scale_titolo')}</h3>
        <table class="dati" id="or-scale"></table>
        <h3>${t('or_sonda_titolo')}</h3>
        <p class="nota">${t('or_sonda_testo')}</p>
        <label class="or-riga">${t('or_sonda_r')} <input type="range" id="or-sonda" min="0" max="1000" value="${cursoreLog(sceltaOrizzonte.sonda, OR_SONDA)}"> <span id="or-sonda-v"></span></label>
        <table class="dati" id="or-sonda-tab"></table>
      </div>
    </div>
    <h3>${t('or_eht_titolo')}</h3>
    <p>${t('or_eht_testo')}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('or_col_massa')}</th><th>${t('or_col_distanza')}</th><th>${t('or_col_ombra')}</th><th>${t('or_col_anello')}</th></tr>
      ${d.ombre.map((o) => `<tr><td>${o.nome}</td><td>${numero(o.massa, 4)} ± ${numero(o.massa_errore, 2)} M☉</td><td>${numero(o.distanza_pc / 1e6, 4)} ± ${numero(o.distanza_errore_pc / 1e6, 2)} Mpc</td><td>${numero(o.ombra_microarcsec, 4)} ± ${numero(o.ombra_errore, 2)} µas</td><td>${numero(o.anello_microarcsec, 3)} ± ${numero(o.anello_errore, 2)} µas</td></tr>`).join('')}
    </table>
    <p class="nota">${t('or_nota_eht')}</p>
    <p class="nota">${t('or_nota_colori')}</p>
    <p class="nota">${t('fonte')}: ${d.fonte_geometria}; ${d.fonte_ombra}; ${d.ombre.map((o) => o.fonte).join('; ')}; ${t('or_disco')}: ${d.fonte_disco}; ${t('or_stelle')}: ${d.fonte_stelle}.</p>`;
  try {
    vistaOrizzonte = new VistaOrizzonte($('#or-canvas'), d);
  } catch (e) {
    $('#or-canvas').replaceWith(Object.assign(document.createElement('p'), { textContent: t('or_webgl_assente') }));
    vistaOrizzonte = null;
  }
  const leggi = () => ({
    rc: 2 * sceltaOrizzonte.x,
    inclinazione: Number($('#or-inc').value),
    disco: $('#or-disco').checked,
    rEsterno: Number($('#or-rest').value),
    doppler: $('#or-doppler').checked,
    griglia: $('#or-griglia').checked,
    esposizione: 0.3 * 100 ** (Number($('#or-esp').value) / 1000),
  });
  const aggiorna = () => {
    aggiornaTestiOrizzonte();
    vistaOrizzonte?.imposta(leggi());
  };
  $('#or-preset').onchange = (ev) => {
    const m = d.masse.find((x) => x.id === ev.target.value);
    sceltaOrizzonte.preset = ev.target.value;
    if (m) {
      sceltaOrizzonte.massa = m.massa;
      $('#or-massa').value = Math.round((Math.log10(m.massa) - OR_MASSA[0]) / (OR_MASSA[1] - OR_MASSA[0]) * 1000);
    }
    aggiornaTestiOrizzonte();
  };
  $('#or-massa').oninput = (ev) => {
    sceltaOrizzonte.massa = 10 ** (OR_MASSA[0] + Number(ev.target.value) / 1000 * (OR_MASSA[1] - OR_MASSA[0]));
    sceltaOrizzonte.preset = '';
    $('#or-preset').value = '';
    aggiornaTestiOrizzonte();
  };
  $('#or-x').oninput = (ev) => { vistaOrizzonte?.ferma(); sceltaOrizzonte.x = daCursoreLog(Number(ev.target.value), OR_X); aggiorna(); };
  $('#or-sonda').oninput = (ev) => { sceltaOrizzonte.sonda = daCursoreLog(Number(ev.target.value), OR_SONDA); aggiornaTestiOrizzonte(); };
  for (const id of ['or-inc', 'or-rest', 'or-esp']) $(`#${id}`).oninput = aggiorna;
  for (const id of ['or-disco', 'or-doppler', 'or-griglia']) $(`#${id}`).onchange = aggiorna;
  $('#or-avvicina').onclick = () => {
    if (!vistaOrizzonte) return;
    if (vistaOrizzonte.inMoto) { vistaOrizzonte.ferma(); vistaOrizzonte.disegna(1); $('#or-avvicina').textContent = t('or_avvicinati'); return; }
    $('#or-avvicina').textContent = t('or_ferma');
    // da dove si e' fino all'ultima orbita circolare stabile (3 raggi di Schwarzschild): li' l'ombra
    // copre 90 gradi e l'anello di luce resta nel campo; sulla sfera dei fotoni coprirebbe meta' del cielo
    vistaOrizzonte.avvicina(6, 12000, (rc) => {
      sceltaOrizzonte.x = rc / 2;
      $('#or-x').value = cursoreLog(sceltaOrizzonte.x, OR_X);
      aggiornaTestiOrizzonte();
    }, () => { $('#or-avvicina').textContent = t('or_avvicinati'); });
  };
  $('#or-iniziale').onclick = () => {
    vistaOrizzonte?.ferma();
    $('#or-avvicina').textContent = t('or_avvicinati');
    sceltaOrizzonte.x = 30;
    $('#or-x').value = cursoreLog(30, OR_X);
    $('#or-inc').value = 80;
    if (vistaOrizzonte) { vistaOrizzonte.p.azimut = 0; vistaOrizzonte.p.zoom = 1; }
    aggiorna();
  };
  // trascinare per girare intorno al buco nero, rotella per lo zoom
  const cv = $('#or-canvas');
  if (vistaOrizzonte && cv) {
    let prima = null;
    cv.onpointerdown = (ev) => { prima = [ev.clientX, ev.clientY]; cv.setPointerCapture(ev.pointerId); };
    cv.onpointerup = () => { prima = null; };
    cv.onpointermove = (ev) => {
      if (!prima) return;
      const dx = ev.clientX - prima[0]; const dy = ev.clientY - prima[1];
      prima = [ev.clientX, ev.clientY];
      const inc = Math.min(179, Math.max(1, Number($('#or-inc').value) - dy * 0.3));
      $('#or-inc').value = Math.round(inc);
      vistaOrizzonte.p.azimut -= dx * 0.3;
      vistaOrizzonte.p.inclinazione = inc;
      aggiornaTestiOrizzonte();
      vistaOrizzonte.richiedi();
    };
    cv.onwheel = (ev) => {
      ev.preventDefault();
      vistaOrizzonte.p.zoom = Math.min(50, Math.max(0.2, vistaOrizzonte.p.zoom * Math.exp(-ev.deltaY * 0.001)));
      vistaOrizzonte.richiedi();
    };
  }
  aggiorna();
}

function aggiornaTestiOrizzonte() {
  if (!$('#or-scale')) return;
  const m = sceltaOrizzonte.massa; const x = sceltaOrizzonte.x;
  const g = grandezze(m, x);
  $('#or-massa-v').textContent = `${numero(m, 3)} M☉`;
  $('#or-x-v').textContent = `${numero(x, 3)} rₛ`;
  $('#or-inc-v').textContent = `${$('#or-inc').value}°`;
  $('#or-rest-v').textContent = `${numero(Number($('#or-rest').value) / 2, 3)} rₛ`;
  const rs = g.rs_km;
  $('#or-scale').innerHTML = `
    <tr><td>${t('or_rs')}</td><td>1 rₛ</td><td>${lunghezzaOrizzonte(rs)}</td></tr>
    <tr><td>${t('or_sfera_fotoni')}</td><td>1,5 rₛ</td><td>${lunghezzaOrizzonte(1.5 * rs)}</td></tr>
    <tr><td>${t('or_isco')}</td><td>3 rₛ</td><td>${lunghezzaOrizzonte(3 * rs)}</td></tr>
    <tr><td>${t('or_raggio_ombra')}</td><td>${numero(B_CRITICO_ORIZZONTE / 2, 4)} rₛ</td><td>${lunghezzaOrizzonte(B_CRITICO_ORIZZONTE / 2 * rs)}</td></tr>
    <tr><td>${t('or_osservatore')}</td><td>${numero(x, 3)} rₛ</td><td>${lunghezzaOrizzonte(x * rs)}</td></tr>
    <tr><td>${t('or_ombra_vista')}</td><td colspan="2">${numero(ombraVista(x), 3)}°</td></tr>`;
  const xs = sceltaOrizzonte.sonda;
  const s = grandezze(m, xs);
  $('#or-sonda-v').textContent = `${numero(xs, 3)} rₛ (${lunghezzaOrizzonte(xs * rs)})`;
  $('#or-sonda-tab').innerHTML = `
    <tr><td>${t('or_orologio')}</td><td>${xs > 1 ? `${numero(s.orologio, 4)} (${t('or_orologio_secondi', { s: numero(s.orologio * 3600, 4) })})` : t('or_orologio_fermo')}</td></tr>
    <tr><td>${t('or_marea')}</td><td>${numero(s.marea_m_s2, 3)} m/s² (${numero(s.marea_m_s2 / 9.80665, 3)} g)</td></tr>
    <tr><td>${t('or_caduta')}</td><td>${tempoOrizzonte(s.caduta_orizzonte_s)}</td></tr>
    <tr><td>${t('or_caduta_centro')}</td><td>${tempoOrizzonte(s.caduta_centro_s)}</td></tr>`;
}

function conSegno(x, c) { return `${x < 0 ? '−' : ''}${numero(Math.abs(x), c)}`; }

function percentoIntero(p) { return `${numero(p * 100, 3)}%`; }

function pannelloGruppo(id) {
  const pannello = $('#pannello');
  if (pannello.dataset.id === id) return;
  pannello.dataset.id = id;
  pannello.hidden = false;
  const g = id.slice(7);
  const testa = `<header>
      <span class="punto grande" style="background:${COLORI_GRUPPO[g] ?? '#ff9ec7'}"></span>
      <div><h2>${nomeDi(id)}</h2><p class="tipo">${t('tipo_gruppo')}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>`;
  const d = gruppo;
  if (!d) { pannello.innerHTML = `${testa}<p class="nota">${t('caricamento')}</p>`; }
  else {
    const scelte = `<div class="scelte-gruppo">
        <label>${t('gl_insieme')} <select id="gl-insieme">${d.insiemi.map((k) => `<option value="${k}"${k === sceltaGruppo.insieme ? ' selected' : ''}>${t(`gl_insieme_${k}`)}</option>`).join('')}</select></label>
        <label>${t('gl_variante')} <select id="gl-variante">${d.varianti.map((k) => `<option value="${k}"${k === sceltaGruppo.variante ? ' selected' : ''}>${t(`gl_variante_${k}`)}</option>`).join('')}</select></label>
      </div>`;
    let risultato = `<p class="nota">${t('gl_in_calcolo')}</p>`;
    const r = d.risultato;
    if (r) {
      const c = r.coppie['MW-M31'];
      const rif = d.riferimento[sceltaGruppo.variante]?.[sceltaGruppo.insieme];
      const altre = Object.entries(r.coppie).filter(([k]) => k !== 'MW-M31');
      risultato = `
        <table>
          ${riga(t('gl_p10'), `<strong>${percentoIntero(c.probabilita_10_gyr)}</strong>`, rif !== undefined ? t('gl_sawala', { p: rif }) : '')}
          ${riga(t('gl_p5'), percentoIntero(c.probabilita_5_gyr), t('derivato'))}
          ${riga(t('gl_tempo_mediano'), c.tempo_mediano_gyr ? `${numero(c.tempo_mediano_gyr, 3)} ${t('u_miliardo_pl')}` : t('nd'), c.tempo_16_gyr ? t('gl_intervallo', { a: numero(c.tempo_16_gyr, 3), b: numero(c.tempo_84_gyr, 3) }) : '')}
          ${riga(t('gl_tempo_centrale'), c.tempo_piu_probabile_gyr ? `${numero(c.tempo_piu_probabile_gyr, 3)} ${t('u_miliardo_pl')}` : t('gl_nessuna_fusione'), t('gl_valori_centrali'))}
          ${riga(t('gl_dmin'), `${numero(r.distanza_minima_mw_m31_mediana_kpc, 3)} kpc`, t('gl_mediana'))}
          ${riga(t('gl_campioni'), intero(r.campioni), t('gl_mostrate', { n: intero(d.parametri.realizzazioni_mostrate) }))}
        </table>
        <h3>${t('gl_sopravvivenza')}</h3>
        ${sopravvivenzaSvg(c, Math.max(0, tempoGalatticoAnni() / 1e9))}
        <p class="legenda">${t('gl_legenda_sopravvivenza')}</p>
        ${altre.length ? `<h3>${t('gl_altre_coppie')}</h3><table>${altre.map(([k, v]) => riga(k.split('-').map((x) => nomeDi(`gruppo:${x}`)).join(' + '), percentoIntero(v.probabilita_10_gyr), v.tempo_mediano_gyr ? t('gl_mediana_gyr', { t: numero(v.tempo_mediano_gyr, 3) }) : '')).join('')}</table>` : ''}`;
    }
    const oss = r ? r.galassie.filter((x) => x !== 'MW') : [];
    const osservazioni = oss.map((x) => {
      const o = d.osservazioni[x];
      const f = d.fonti[x];
      const pm = x === 'M31' && sceltaGruppo.variante === 'hst_gaia_dr2' ? { pmra: [49, 11], pmdec: [-38, 11] } : o;
      return `<tr class="${x === g ? 'evidenziata' : ''}"><th colspan="3">${nomeDi(`gruppo:${x}`)}</th></tr>
        ${riga(t('gl_distanza'), `${numero(distanzaDaModulo(o.dmod[0]) / 1000, 4)} kpc (μ = ${numero(o.dmod[0], 5)} ± ${numero(o.dmod[1], 2)})`, f.dmod)}
        ${riga(t('gl_moto_proprio'), `${conSegno(pm.pmra[0], 4)} ± ${numero(pm.pmra[1], 3)} · ${conSegno(pm.pmdec[0], 4)} ± ${numero(pm.pmdec[1], 3)} μas/${t('u_anno')}`, x === 'M31' ? d.fonte_variante : f.pm)}
        ${riga(t('gl_vr'), `${conSegno(o.vr[0], 4)} ± ${numero(o.vr[1], 2)} km/s`, f.vr)}
        ${riga(t('gl_m200'), `${numero(o.m[0] / 100, 3)} ± ${numero(o.m[1] / 100, 2)} × 10¹² M☉`, 'Sawala et al. 2025')}`;
    }).join('');
    const mw = d.osservazioni.MW;
    pannello.innerHTML = `${testa}
      <p class="tipo"><span class="natura indicativa">${t('natura_modello')}</span> Sawala et al. 2025 · ${t('gl_realizzazioni')}</p>
      ${scelte}
      <p id="gl-ora" class="nota"></p>
      ${risultato}
      <h3>${t('gl_osservazioni')}</h3>
      <table>${riga(t('gl_m200_mw'), `${numero(mw.m[0] / 100, 3)} ± ${numero(mw.m[1] / 100, 2)} × 10¹² M☉`, 'Sawala et al. 2025')}${osservazioni}</table>
      <p class="nota">${t('nota_gruppo', { s: numero(d.parametri.troncamento_sigma, 2), e: intero(d.parametri.ammorbidimento_kpc), f: intero(d.parametri.soglia_fusione_kpc), p: intero(d.parametri.passo_gyr * 1000) })}</p>
      <button id="pannello-centra">${t('vai_gruppo')}</button>`;
    $('#gl-insieme').onchange = (e) => { sceltaGruppo.insieme = e.target.value; gruppo = { ...gruppo, risultato: null }; pannello.dataset.id = ''; aggiornaPannello(); caricaGruppo(); };
    $('#gl-variante').onchange = (e) => { sceltaGruppo.variante = e.target.value; gruppo = { ...gruppo, risultato: null }; pannello.dataset.id = ''; aggiornaPannello(); caricaGruppo(); };
    $('#pannello-centra').onclick = vediGruppo;
    aggiornaTempoGalattico();
  }
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
}

// il Gruppo Locale visto da circa 1,6 milioni di parsec, puntando a meta' fra Via Lattea e Andromeda
function vediGruppo() {
  if (!scena.modello) return;
  if (!scena.selezionato?.startsWith('gruppo:')) { scena.selezionato = 'gruppo:centro'; aggiornaPannello(); }
  scena.centra(scena.gruppo ? 'gruppo:centro' : 'galassia:centro', true, 5e19);
}

// ---------- cosmologia ----------
let cosmo = null;                 // ultimo messaggio cosmologia
let modelloCosmo = 'planck18';

async function caricaCosmo() {
  const nome = modelloCosmo;
  try {
    const d = await richiesta('cosmologia', { modello: nome });
    if (nome !== modelloCosmo) return;
    cosmo = d;
    if (scena.selezionato === 'cosmo:universo') { $('#pannello').dataset.id = ''; aggiornaPannello(); }
  } catch {
    avviso(t('errore_cosmo'));
  }
}

const APICI = { '-1': '⁻¹', 0: '⁰', 1: '¹', 2: '²', 3: '³' };

function espansioneSvg(e, rif, oraGyr) {
  const L = 300; const H = 184; const m = { s: 34, d: 8, a: 8, b: 40 };
  const tMax = e.t_gyr[e.t_gyr.length - 1];
  const serie = [e, rif].filter(Boolean);
  const aMax = Math.max(...serie.map((s) => Math.max(...s.a)));
  const ly = (a) => Math.log10(Math.max(a, 1e-3));
  const yMin = -1; const yMax = Math.max(1, Math.ceil(ly(aMax)));
  const x = (g) => m.s + (g / tMax) * (L - m.s - m.d);
  const y = (a) => H - m.b - ((ly(a) - yMin) / (yMax - yMin)) * (H - m.a - m.b);
  const linea = (s, colore, tratteggio) => `<polyline fill="none" stroke="${colore}" stroke-width="${tratteggio ? 1.2 : 2}" ${tratteggio ? 'stroke-dasharray="4 3"' : ''} points="${s.t_gyr.map((tt, k) => (s.a[k] >= 0.1 && tt <= tMax ? `${x(tt).toFixed(1)},${y(s.a[k]).toFixed(1)}` : '')).filter(Boolean).join(' ')}"/>`;
  const passoT = 10;
  const assi = Array.from({ length: Math.floor(tMax / passoT) + 1 }, (_, k) => k * passoT).map((g) => `<text x="${x(g)}" y="${H - m.b + 14}" text-anchor="middle">${g}</text>`).join('')
    + Array.from({ length: yMax - yMin + 1 }, (_, k) => yMin + k).map((p) => `<text x="${m.s - 4}" y="${y(10 ** p) + 4}" text-anchor="end">10${APICI[p] ?? p}</text><line x1="${m.s}" x2="${L - m.d}" y1="${y(10 ** p)}" y2="${y(10 ** p)}" stroke="rgba(255,255,255,0.08)"/>`).join('');
  const ora = Math.min(Math.max(oraGyr, 0), tMax);
  return `<svg class="curva" viewBox="0 0 ${L} ${H}" role="img" aria-label="${t('co_espansione')}">
    ${assi}
    <line x1="${x(e.eta_gyr)}" x2="${x(e.eta_gyr)}" y1="${y(10 ** yMin)}" y2="${y(10 ** yMax)}" stroke="rgba(255,255,255,0.35)"/>
    ${rif ? linea(rif, '#8fb7cf', true) : ''}${linea(e, '#ffffff', false)}
    <line id="co-cursore" x1="${x(ora)}" x2="${x(ora)}" y1="${y(10 ** yMin)}" y2="${y(10 ** yMax)}" stroke="#ffe28a" stroke-dasharray="3 3"/>
    <text x="${m.s + 4}" y="${m.a + 8}" class="unita">a</text><text x="${(m.s + L - m.d) / 2}" y="${H - 6}" text-anchor="middle" class="unita">${t('co_asse_gyr')}</text>
  </svg>`;
}

function pannelloCosmo() {
  const pannello = $('#pannello');
  if (pannello.dataset.id === 'cosmo:universo') return;
  pannello.dataset.id = 'cosmo:universo';
  pannello.hidden = false;
  const testa = `<header>
      <span class="punto grande" style="background:#b48ae0"></span>
      <div><h2>${t('universo')}</h2><p class="tipo">${t('tipo_universo')}</p></div>
      <button class="chiudi" aria-label="${t('chiudi')}">×</button></header>`;
  const d = cosmo;
  if (!d) { pannello.innerHTML = `${testa}<p class="nota">${t('caricamento')}</p>`; }
  else {
    const e = d.modello;
    const p = e.parametri;
    const eds = e.tipo === 'EdS';
    const w = eds ? t('co_senza_energia_oscura') : p.wa === 0 ? '−1' : `${conSegno(p.w0, 4)} ${p.wa < 0 ? '−' : '+'} ${numero(Math.abs(p.wa), 4)} (1 − a)`;
    pannello.innerHTML = `${testa}
      <p class="tipo"><span class="natura indicativa">${t('natura_modello')}</span> astropy.cosmology · ${e.tipo === 'LCDM' ? 'ΛCDM' : eds ? 'Einstein-de Sitter' : e.tipo}</p>
      <div class="scelte-gruppo"><label>${t('co_modello')} <select id="co-modello">${Object.keys(d.modelli).map((k) => `<option value="${k}"${k === modelloCosmo ? ' selected' : ''}>${t(`co_modello_${k}`)}</option>`).join('')}</select></label></div>
      <p id="co-ora" class="nota"></p>
      <h3>${t('co_espansione')}</h3>
      ${espansioneSvg(e, d.riferimento, e.eta_gyr + tempoGalatticoAnni() / 1e9)}
      <p class="legenda"><span style="color:#fff">■</span> ${t(`co_modello_${modelloCosmo}`)}${d.riferimento ? ` · <span style="color:#8fb7cf">┄</span> ${t('co_modello_planck18')}` : ''} · <span style="color:#ffe28a">┆</span> ${t('co_data_simulata')}</p>
      <table>
        ${riga(t('co_eta'), `${numero(e.eta_gyr, 5)} ${t('u_miliardo_pl')}`, t('co_integrale'))}
        ${riga(t('co_H0'), `${numero(e.H0_km_s_mpc, 4)} km/s/Mpc`, e.fonte)}
        ${riga(t('co_Om'), numero(p.Om, 4), e.fonte)}
        ${riga(t('co_Ode'), numero(e.Ode0, 4), t('derivato'))}
        ${riga(t('co_w'), w, e.fonte)}
        ${riga(t('co_q0'), conSegno(e.q0, 3), t(e.q0 < 0 ? 'co_accelera' : 'co_decelera'))}
        ${p.significativita_sigma ? riga(t('co_sigma'), `${numero(p.significativita_sigma, 2)} σ`, 'DESI Collaboration 2025, tab. 6') : ''}
        ${eds ? riga(t('co_ammassi'), `${numero(13.32, 4)} ± ${numero(0.1, 1)} ± ${numero(0.5, 1)} ${t('u_miliardo_pl')}`, 'Valcin e colleghi 2020, JCAP 12, 002') : ''}
      </table>
      <p class="nota">${t(eds ? 'nota_cosmo_eds' : p.wa === 0 ? 'nota_cosmo_lcdm' : 'nota_cosmo_w0wa', { f: intero(e.futuro_gyr) })}</p>`;
    $('#co-modello').onchange = (ev) => { modelloCosmo = ev.target.value; cosmo = null; pannello.dataset.id = ''; aggiornaPannello(); caricaCosmo(); };
    aggiornaTempoGalattico();
  }
  pannello.querySelector('.chiudi').onclick = () => { scena.selezionato = null; pannello.hidden = true; pannello.dataset.id = ''; };
}

function vediUniverso() {
  scena.selezionato = 'cosmo:universo';
  aggiornaPannello();
  if (!cosmo) caricaCosmo();
}

// ---------- misura ----------
// modoMisura: null (chiusa) oppure { a, b, prossimo } con prossimo = 'a' | 'b'
function avviaMisura() {
  chiudiLaboratorio();
  modoMisura = { a: null, b: null, prossimo: 'a' };
  scena.impostaMisura(null);
  $('#misura').hidden = false;
  $('#btn-misura').classList.add('attivo');
  document.body.classList.add('misurando');
  aggiornaMisura();
}

function chiudiMisura() {
  modoMisura = null;
  scena.impostaMisura(null);
  $('#misura').hidden = true;
  $('#btn-misura').classList.remove('attivo');
  document.body.classList.remove('misurando');
}

// clic su un nome nella scena: riempie il campo evidenziato, poi passa all'altro
function sceltaMisura(id) {
  const campo = modoMisura.prossimo;
  modoMisura[campo] = id;
  modoMisura.prossimo = campo === 'a' ? 'b' : 'a';
  aggiornaMisura();
}

function posizioneDi(id) {
  if (id.startsWith('stella:') || id.startsWith('gaia:')) return scena.campoDi(id)[0] ? scena.posizioneDisegno(id) : null;
  if (id === 'galassia:centro') return scena.modello ? scena.posizioneDisegno(id) : null;
  if (id.startsWith('gruppo:')) return scena.gruppo ? scena.posizioneDisegno(id) : null;
  if (id.startsWith('bn:')) return scena.buchiNeri ? scena.posizioneDisegno(id) : null;
  if (id.startsWith('neb:')) return scena.nebulose?.voce(Number(id.slice(4)))?.con_distanza ? scena.posizioneDisegno(id) : null;
  if (id.startsWith('pc:')) return scena.piccoli?.scelto?.indice === Number(id.slice(3)) ? scena.posizioneDisegno(id) : null;
  return statoCorrente?.corpi.find((x) => x.id === id)?.pos_km ?? null;
}

function menuCorpi(campoMisura) {
  const scelto = modoMisura[campoMisura];
  const ids = [...catalogo.map((c) => c.id), ...(esterno ? esterno.catalogo.map((c) => c.id) : [])];
  for (const x of [modoMisura.a, modoMisura.b]) if (x && !ids.includes(x)) ids.push(x);
  const opzioni = ids.map((id) => `<option value="${id}"${id === scelto ? ' selected' : ''}>${nomeDi(id)}</option>`).join('');
  const attivo = modoMisura.prossimo === campoMisura ? ' prossimo' : '';
  return `<label class="campo-misura${attivo}"><span>${t(campoMisura === 'a' ? 'misura_da' : 'misura_a')}</span>
    <select data-campo="${campoMisura}"><option value="">${t('misura_scegli')}</option>${opzioni}</select></label>`;
}

function aggiornaMisura() {
  if (!modoMisura || !statoCorrente) return;
  const { a, b } = modoMisura;
  const pronta = a && b && a !== b;
  scena.impostaMisura(pronta ? [a, b] : null);
  let risultato = `<p class="nota">${t('misura_istruzioni')}</p>`;
  if (a && a === b) risultato = `<p class="nota">${t('misura_uguali')}</p>`;
  if (pronta) {
    const trovati = [a, b].map(posizioneDi);
    if (trovati.some((x) => !x)) {
      $('#misura-contenuto').innerHTML = `<div class="campi-misura">${menuCorpi('a')}${menuCorpi('b')}</div><p class="nota">${t('solo_con_satelliti')}</p>`;
      collegaMenuMisura();
      scena.impostaMisura(null);
      return;
    }
    const [pa, pb] = trovati;
    const km = distanza(pa, pb);
    // le posizioni delle stelle hanno sette cifre significative (precisione singola del catalogo)
    const cifre = [a, b].some((id) => id.startsWith('stella:') || id.startsWith('gaia:') || id.startsWith('galassia:')) ? 6 : 10;
    const secondiLuce = km / C_KM_S;
    const tempoLuce = secondiLuce < 120 ? `${numero(secondiLuce, 5)} s`
      : secondiLuce < 7200 ? `${numero(secondiLuce / 60, 5)} min`
      : secondiLuce < 2 * 365.25 * 86400 ? `${numero(secondiLuce / 3600, 5)} h`
      : `${numero(secondiLuce / (365.25 * 86400), 5)} ${t('u_anno_pl')}`;
    risultato = `
      <table>
        ${riga(t('unita_km'), `${numero(km, cifre)} km`)}
        ${riga(t('unita_ua'), numero(km / UA_KM, Math.min(cifre, 8)))}
        ${riga(t('unita_al'), numero(km / ANNO_LUCE_KM, 6))}
        ${riga(t('unita_pc'), numero(km / PARSEC_KM, 6))}
        ${riga(t('tempo_luce'), tempoLuce)}
      </table>
      <p class="nota">${t('misura_nota')}</p>`;
  }
  $('#misura-contenuto').innerHTML = `<div class="campi-misura">${menuCorpi('a')}${menuCorpi('b')}</div>${risultato}`;
  collegaMenuMisura();
}

function collegaMenuMisura() {
  $('#misura-contenuto').querySelectorAll('select').forEach((s) => {
    s.onchange = () => {
      modoMisura[s.dataset.campo] = s.value || null;
      modoMisura.prossimo = s.dataset.campo === 'a' ? 'b' : 'a';
      aggiornaMisura();
    };
  });
}

// ---------- verifiche ----------
// Ogni verifica compare appena e' pronta: quelle lunghe si calcolano una volta e si conservano.
const SEZIONI_VERIFICA = [
  ['mercurio_relativita', (v, esito) => `
    <h3>${t('verifica_mercurio_titolo')} ${esito}</h3>
    <p>${t('verifica_mercurio_testo', { tol: numero(v.tolleranza_relativa * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_misura')}</th><th>${t('col_valore')}</th></tr>
      <tr><td>${t('merc_atteso')}</td><td>${numero(v.atteso_arcsec, 5)}″</td></tr>
      <tr><td>${t('merc_due_corpi')}</td><td>${numero(v.due_corpi_arcsec, 5)}″</td></tr>
      <tr><td>${t('merc_newton')}</td><td>${numero(v.newton_arcsec, 5)}″</td></tr>
      <tr><td>${t('merc_completo')}</td><td>${numero(v.completo_arcsec, 5)}″</td></tr>
      <tr><td><strong>${t('merc_relativistico')}</strong></td><td><strong>${numero(v.relativistico_arcsec, 5)}″</strong> (${(v.relativistico_arcsec / v.atteso_arcsec - 1 >= 0 ? '+' : '−')}${numero(Math.abs(v.relativistico_arcsec / v.atteso_arcsec - 1) * 100, 2)}%)</td></tr>
    </table>
    <p class="nota">${t('nota_mercurio')}</p>`],
  ['cento_anni_de440', (v, esito) => `
    <h3>${t('verifica_cento_titolo')} ${esito}</h3>
    <p>${t('verifica_cento_testo', { sp: numero(v.soglie_arcsec.pianeti, 2), sl: numero(v.soglie_arcsec.luna, 2), sn: numero(v.secondi_newton, 3), sc: numero(v.secondi_completa, 3), e: numero(v.errore_energia, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('col_visto_da')}</th><th>${t('col_newton')}</th><th>${t('col_completa')}</th><th>${t('col_soglia')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${nomeDi(r.corpo)}</td><td>${nomeDi(r.riferimento)}</td><td>${numero(r.newton_arcsec, 3)}″</td><td>${numero(r.completa_arcsec, 3)}″</td><td>${numero(r.soglia_arcsec, 2)}″</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${t('fonte_de440')}. ${t('nota_cento')}</p>`],
  ['terra_marte_horizons', (v, esito) => `
    <h3>${t('verifica_horizons_titolo')} ${esito}</h3>
    <p>${t('verifica_horizons_testo', { soglia: v.soglia_km })}</p>
    <table class="dati">
      <tr><th>${t('col_data_tdb')}</th><th>${t('col_horizons')}</th><th>${t('col_motore')}</th><th>${t('col_scarto_pos')}</th><th>${t('col_scarto_vel')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.data_tdb}</td><td>${numero(r.distanza_horizons_km, 13)}</td><td>${numero(r.distanza_motore_km, 13)}</td><td>${numero(r.differenza_vettore_km * 1000, 3)} m</td><td>${numero(r.differenza_velocita_m_s * 1000, 3)} mm/s</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${t('fonte_horizons')}. ${t('nota_horizons')}</p>`],
  ['obliquita_nasa', (v, esito) => `
    <h3>${t('verifica_obliquita_titolo')} ${esito}</h3>
    <p>${t('verifica_obliquita_testo', { soglia: numero(v.soglia_gradi, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('col_nasa')}</th><th>${t('col_calcolata')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${nomeDi(r.corpo)}</td><td>${numero(r.nasa_gradi, 4)}°</td><td>${r.motore_gradi.toFixed(3)}°</td><td>${(r.differenza_gradi >= 0 ? '+' : '−') + Math.abs(r.differenza_gradi).toFixed(3)}°</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${t('fonte_obliquita')}. ${t('nota_obliquita')}</p>`],
  ['orientamento_horizons', (v, esito) => `
    <h3>${t('verifica_orientamento_titolo')} ${esito}</h3>
    <p>${t('verifica_orientamento_testo', { soglia: numero(v.soglia_gradi, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('col_lon_horizons')}</th><th>${t('col_lon_motore')}</th><th>${t('col_lat_horizons')}</th><th>${t('col_lat_motore')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${nomeDi(r.corpo)}</td><td>${r.lon_horizons.toFixed(4)}°</td><td>${r.lon_motore.toFixed(4)}°</td><td>${r.lat_horizons.toFixed(4)}°</td><td>${r.lat_motore.toFixed(4)}°</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${t('fonte_horizons')}. ${t('nota_orientamento')}</p>`],
];
SEZIONI_VERIFICA.push(
  ['sole_oggi_mist', (v, esito) => `
    <h3>${t('verifica_sole_oggi_titolo')} ${esito}</h3>
    <p>${t('verifica_sole_oggi_testo', { tol: numero(v.tolleranza_relativa * 100, 2), m: numero(v.massa_traccia, 5) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${t(`gr_${r.grandezza}`)}</td><td>${numero(r.riferimento, 5)}</td><td>${numero(r.motore, 5)}</td><td>${r.calibrata ? t('calibrata') : percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}; ${t(`modello_${v.modello ?? 'mist'}`)}. ${t('nota_sole_oggi')}</p>`],
  ['gigante_rossa_schroder_smith', (v, esito) => `
    <h3>${t('verifica_gigante_titolo')} ${esito}</h3>
    <p>${t('verifica_gigante_testo')}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th><th>${t('col_soglia')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${t(`gr_${r.grandezza}`)}</td><td>${valoreGrandezza(r.grandezza, r.riferimento)}</td><td>${valoreGrandezza(r.grandezza, r.motore)}</td><td>${percentuale(r.scarto_relativo)}</td><td>${r.soglia === null ? t('solo_riportato') : `${numero(r.soglia * 100, 2)}%`}</td></tr>`).join('')}
      <tr><td>${t('gr_fine_sp')}</td><td>${etaLeggibile(v.fine_sp_riferimento_anni)}</td><td>${etaLeggibile(v.fine_sequenza_principale_dalla_zams_anni)}</td><td>${percentuale(v.fine_sequenza_principale_dalla_zams_anni / v.fine_sp_riferimento_anni - 1)}</td><td>${t('solo_riportato')}</td></tr>
      <tr><td>${t('gr_terra_inglobata')}</td><td>${t(v.terra_inglobata_riferimento ? 'si' : 'no')}</td><td>${t(v.terra_inglobata ? 'si' : 'no')}${v.terra_inglobata ? ` (${etaLeggibile(v.terra_inglobata_eta_anni)})` : ''}</td><td></td><td>${t('deve_coincidere')}</td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}; ${t(`modello_${v.modello ?? 'mist'}`)}. ${t('nota_gigante')}</p>`],
  ['nana_bianca_cummings', (v, esito) => `
    <h3>${t('verifica_nana_titolo')} ${esito}</h3>
    <p>${t('verifica_nana_testo', { s: numero(v.soglia_masse_solari, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_massa_iniziale')}</th><th>${t('col_massa_finale_rif')}</th><th>${t('col_massa_finale_motore')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${numero(r.massa_iniziale, 3)} M☉</td><td>${numero(r.riferimento, 3)} M☉</td><td>${r.motore === null ? t('nd') : `${numero(r.motore, 3)} M☉`}</td><td>${r.scarto === null ? t('nd') : `${r.scarto > 0 ? '+' : ''}${numero(r.scarto, 2)} M☉`}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}; ${t(`modello_${v.modello ?? 'mist'}`)}. ${t('nota_verifica_nana')}</p>`],
  ['temperatura_boyajian', (v, esito) => `
    <h3>${t('verifica_teff_titolo')} ${esito}</h3>
    <p>${t('verifica_teff_testo', { s: numero(v.soglia * 100, 2), n: v.minimo_stelle })}</p>
    <table class="dati">
      <tr><th>${t('col_stella')}</th><th>${t('col_colore')}</th><th>${t('col_teff_rif')}</th><th>${t('col_teff_motore')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.stella === 'Sole' ? nomeDi('sole') : r.stella}</td><td>${r.bp_rp === null ? t('nd') : numero(r.bp_rp, 3)}</td><td>${intero(r.riferimento)} K</td><td>${r.motore === null ? t(r.stato === 'confrontata' ? 'nd' : r.stato) : `${intero(r.motore)} K`}</td><td>${r.scarto_relativo === null ? '' : percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}; ${v.relazione === 'mamajek' ? t('verifica_teff_mamajek') : v.relazione}. ${t('nota_verifica_teff')}</p>`],
);

SEZIONI_VERIFICA.push(
  ['distanze_proxima_sirio', (v, esito) => `
    <h3>${t('verifica_distanze_titolo')} ${esito}</h3>
    <p>${t('verifica_distanze_testo', { tol: numero(v.tolleranza_relativa * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_stella')}</th><th>${t('col_planetarium')}</th><th>${t('col_confronto')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.stella}</td><td>${numero(r.planetarium_pc, 6)} pc (${FONTI_STELLA[r.fonte_planetarium]})</td><td>${r.confronto_pc === null ? t('nd') : `${numero(r.confronto_pc, 6)} pc (${r.confronto})`}</td><td>${r.scarto_relativo === null ? t('nd') : percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_distanze')}</p>`],
  ['trappist1_periodi', (v, esito) => `
    <h3>${t('verifica_trappist_titolo')} ${esito}</h3>
    <p>${t('verifica_trappist_testo', { tol: numero(v.tolleranza_relativa * 100, 2), g: intero(v.giorni), e: numero(v.errore_energia, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_pianeta')}</th><th>${t('col_pubblicato')}</th><th>${t('col_planetarium')}</th><th>${t('col_transiti')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.pianeta}</td><td>${numero(r.pubblicato_g, 8)} ${t('u_giorno_pl')}</td><td>${r.planetarium_g === null ? t('nd') : `${numero(r.planetarium_g, 8)} ${t('u_giorno_pl')}`}</td><td>${r.transiti}</td><td>${r.scarto_relativo === null ? t('nd') : percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_trappist')}</p>`],
);

SEZIONI_VERIFICA.push(
  ['galassia_velocita_circolare', (v, esito) => `
    <h3>${t('verifica_vc_titolo')} ${esito}</h3>
    <p>${t('verifica_vc_testo', { tol: numero(v.tolleranza_relativa * 100, 2), r0: numero(v.R0_kpc, 3) })}</p>
    <table class="dati">
      <tr><th>${t('col_riferimento')}</th><th>${t('col_misura')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.fonte}</td><td>${numero(r.riferimento_km_s, 4)} ± ${numero(r.errore_km_s, 2)} km/s (R0 = ${numero(r.R0_kpc, 4)} kpc)</td><td>${numero(r.planetarium_km_s, 4)} km/s</td><td>${percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('nota_vc')}</p>`],
  ['galassia_periodo', (v, esito) => `
    <h3>${t('verifica_periodo_titolo')} ${esito}</h3>
    <p>${t('verifica_periodo_testo', { tol: numero(v.tolleranza_relativa * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_valore')}</th></tr>
      <tr><td>${t('per_riferimento')}</td><td>${etaLeggibile(v.periodo_riferimento_anni)}</td></tr>
      <tr><td><strong>${t('per_modello')}</strong></td><td><strong>${etaLeggibile(v.periodo_modello_anni)}</strong> (${percentuale(v.scarto_relativo)})</td></tr>
      <tr><td>${t('gal_periodo_azimutale')}</td><td>${etaLeggibile(v.periodo_azimutale_anni)} (${t('solo_riportato')})</td></tr>
      <tr><td>${t('gal_periodo_radiale')}</td><td>${etaLeggibile(v.periodo_radiale_anni)} (${t('solo_riportato')})</td></tr>
      <tr><td>${t('gal_raggi')}</td><td>${numero(v.R_min_kpc, 4)} · ${numero(v.R_max_kpc, 4)} kpc</td></tr>
      <tr><td>${t('gal_limite_moto')}</td><td>${v.limite_moto_anni ? `± ${durataAnni(v.limite_moto_anni)}` : t('nd')}</td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_periodo', { n: v.limite_moto_criterio ? intero(v.limite_moto_criterio.stelle) : '2000' })}</p>`],
);

SEZIONI_VERIFICA.push(
  ['gruppo_locale_sawala', (v, esito) => `
    <h3>${t('verifica_gl_titolo')} ${esito}</h3>
    <p>${t('verifica_gl_testo', { tol: numero(v.tolleranza_punti, 2), tt: numero(v.tolleranza_tempo * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('gl_insieme')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th><th>${t('gl_p5')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${t(`gl_insieme_${r.insieme}`)}</td><td>${intero(r.riferimento_percento)}%</td><td>${numero(r.planetarium_percento, 3)}%</td><td>${r.scarto_punti >= 0 ? '+' : '−'}${numero(Math.abs(r.scarto_punti), 2)} ${t('gl_punti')}</td><td>${numero(r.probabilita_5_gyr_percento, 2)}%</td></tr>`).join('')}
      <tr><td>${t('gl_tempo_mediano')}</td><td>${numero(v.tempo_mediano_riferimento_gyr, 2)} ${t('u_miliardo_pl')}</td><td>${v.tempo_mediano_gyr ? `${numero(v.tempo_mediano_gyr, 3)} ${t('u_miliardo_pl')}` : t('nd')}</td><td>${v.scarto_tempo_relativo === null ? t('nd') : percentuale(v.scarto_tempo_relativo)}</td><td></td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_gl', { n: intero(v.righe[0].campioni) })}</p>`],
  ['cosmologia_planck', (v, esito) => `
    <h3>${t('verifica_co_titolo')} ${esito}</h3>
    <p>${t('verifica_co_testo')}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_pubblicato')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${t(`co_g_${r.grandezza}`)}</td><td>${numero(r.pubblicato, 5)} ± ${numero(r.sigma, 2)}</td><td>${numero(r.planetarium, 6)}</td><td>${r.scarto >= 0 ? '+' : '−'}${numero(Math.abs(r.scarto), 3)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_co', { q: conSegno(v.q0, 3) })}</p>`],
  ['gliese710_bailer_jones', (v, esito) => `
    <h3>${t('verifica_g7_titolo')} ${esito}</h3>
    <p>${t('verifica_g7_testo', { n: intero(v.estrazioni) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th></tr>
      <tr><td>${t('g7_dph')}</td><td>${numero(v.dph_rif_pc[0], 3)} pc (${numero(v.dph_rif_pc[1], 3)} · ${numero(v.dph_rif_pc[2], 3)})</td><td>${numero(v.dph_pc[1], 3)} pc (${numero(v.dph_pc[0], 3)} · ${numero(v.dph_pc[2], 3)})</td></tr>
      <tr><td>${t('g7_tph')}</td><td>${numero(v.tph_rif_kanni[0], 5)} (${numero(v.tph_rif_kanni[1], 5)} · ${numero(v.tph_rif_kanni[2], 5)})</td><td>${numero(v.tph_kanni[1], 5)} (${numero(v.tph_kanni[0], 5)} · ${numero(v.tph_kanni[2], 5)})</td></tr>
      <tr><td>${t('g7_vph')}</td><td>${numero(v.vph_rif_km_s[0], 4)} km/s</td><td>${numero(v.vph_km_s[1], 4)} km/s</td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_g7', { d: numero(v.lineare.dph_pc, 3), c: numero(v.confronto.dph_pc[0], 2), c1: numero(v.confronto.dph_pc[1], 2), c2: numero(v.confronto.dph_pc[2], 2), f: v.confronto.fonte })}</p>`],
  ['buchi_neri_keplero', (v, esito) => `
    <h3>${t('verifica_bn_titolo')} ${esito}</h3>
    <p>${t('verifica_bn_testo')}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>P</th><th>a</th><th>${t('bn_stella')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.corpo}</td><td>${numero(r.P_giorni, 5)} ${t('u_giorni')}</td><td>${numero(r.a_ua, 4)} ${t('u_ua')}${r.a_tipo === 'stella' ? ` (${t('bn_a_stella')})` : ''}</td><td>${numero(r.massa_stella, 3)} M☉</td><td>${numero(r.massa_pubblicata, 4)} ± ${numero(r.sigma, 2)} M☉</td><td>${numero(r.massa_keplero, 4)} M☉</td><td>${conSegno(r.scarto_sigma, 2)} σ</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.righe.map((r) => r.fonte).join('; ')}. ${t('nota_verifica_bn')}</p>`],
  ['collasso_interpolazione', (v, esito) => `
    <h3>${t('verifica_cl_titolo')} ${esito}</h3>
    <p>${t('verifica_cl_testo', { s: numero(v.soglia * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('cl_massa_iniziale')}</th><th>${t('cl_motore')}</th><th>${t('cl_traccia_vera')}</th><th>${t('cl_traccia_interpolata')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${numero(r.massa, 3)} M☉</td><td>${t(`cl_motore_${r.motore}`)}</td><td>${numero(r.vera, 4)} M☉</td><td>${numero(r.interpolata, 4)} M☉</td><td>${percentuale(r.scarto_relativo)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_cl')}</p>`],
  ['formazione_imf', (v, esito) => `
    <h3>${t('verifica_fo_titolo')} ${esito}</h3>
    <p>${t('verifica_fo_testo', { n: intero(v.n), m: numero(v.soglia, 2), s1: numero(v.soglia_media * 100, 2), s2: numero(v.soglia_frazione * 100, 2), s3: numero(v.soglia_caduta, 1) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('fo_col_esatto')}</th><th>${t('fo_col_campione')}</th><th>${t('col_scarto')}</th></tr>
      <tr><td>${t('fo_col_media')}</td><td>${numero(v.media_esatta, 6)} M☉</td><td>${numero(v.media_campione, 6)} M☉</td><td>${percentuale(v.scarto_media)}</td></tr>
      <tr><td>${t('fo_col_frazione', { m: numero(v.soglia, 2) })}</td><td>${numero(v.frazione_esatta * 100, 5)}%</td><td>${numero(v.frazione_campione * 100, 5)}%</td><td>${percentuale(v.scarto_frazione)}</td></tr>
      <tr><td>${t('fo_col_caduta')}</td><td></td><td></td><td>${numero(v.scarto_caduta, 2)}</td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_fo')}</p>`],
  ['orizzonte_raggi', (v, esito) => `
    <h3>${t('verifica_or_titolo')} ${esito}</h3>
    <p>${t('verifica_or_testo', { p: numero(v.passo_phi, 2), s1: numero(v.soglia_bc, 1), s2: numero(v.soglia_deviazione, 1) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      <tr><td>${t('or_b_critico')}</td><td>√27 = ${numero(v.b_critico_esatto, 10)}</td><td>${numero(v.b_critico, 10)}</td><td>${numero(Math.abs(v.scarto_b_critico), 2)}</td></tr>
      ${v.deviazioni.map((r) => `<tr><td>${t('or_deviazione', { b: intero(r.b) })}</td><td>${numero(r.esatta * 180 / Math.PI, 8)}°</td><td>${numero(r.integratore * 180 / Math.PI, 8)}°</td><td>${numero(Math.abs(r.scarto_relativo), 2)}</td></tr>`).join('')}
    </table>
    <p>${t('or_eht_testo')}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('or_col_ombra')}</th><th>${t('or_col_anello')}</th></tr>
      ${v.ombre.map((o) => `<tr><td>${o.nome}</td><td>${numero(o.ombra_microarcsec, 4)} ± ${numero(o.ombra_errore, 2)} µas</td><td>${numero(o.anello_microarcsec, 3)} ± ${numero(o.anello_errore, 2)} µas</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}; ${v.ombre.map((o) => o.fonte).join('; ')}. ${t('nota_verifica_or')}</p>`],
  ['nebulose_distanze', (v, esito) => `
    <h3>${t('verifica_neb_titolo')} ${esito}</h3>
    <p>${t('verifica_neb_testo', { p: numero(v.parallasse_su_errore, 2), m1: numero(v.soglia_mediana[0], 3), m2: numero(v.soglia_mediana[1], 3), s: numero(v.soglia_scarto * 100, 2), f: numero(v.soglia_frazione * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('neb_col_criterio')}</th><th>${t('col_planetarium')}</th></tr>
      <tr><td>${t('neb_col_n')}</td><td></td><td>${intero(v.n)}</td></tr>
      <tr><td>${t('neb_col_mediana')}</td><td>${numero(v.soglia_mediana[0], 3)} · ${numero(v.soglia_mediana[1], 3)}</td><td>${numero(v.mediana, 4)}</td></tr>
      <tr><td>${t('neb_col_entro', { s: numero(v.soglia_scarto * 100, 2) })}</td><td>≥ ${numero(v.soglia_frazione * 100, 2)}%</td><td>${numero(v.frazione_entro * 100, 3)}%</td></tr>
    </table>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>Chornay & Walton</th><th>González-Santamaría</th><th>${t('neb_col_rapporto')}</th></tr>
      ${[...v.esempi, ...v.peggiori].map((r) => `<tr><td>${r.nome}</td><td>${intero(Math.round(r.chornay))} pc</td><td>${intero(Math.round(r.gonzalez))} pc</td><td>${numero(r.rapporto, 3)}</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_neb')}</p>`],
  ['apophis_jpl', (v, esito) => `
    <h3>${t('verifica_ap_titolo')} ${esito}</h3>
    <p>${t('verifica_ap_testo', { s: numero(v.soglia_relativa * 100, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>${t('col_riferimento')}</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      <tr><td>${t('ap_distanza')}</td><td>${intero(Math.round(v.jpl_km))} km</td><td>${intero(Math.round(v.planetarium_km))} km</td><td>${percentuale(v.scarto_relativo)}</td></tr>
      <tr><td>${t('ap_istante')}</td><td>${v.data_jpl_tdb} TDB</td><td>${ilsUtc(v.data_utc)} UTC</td><td>${conSegno(v.scarto_tempo_secondi, 2)} s</td></tr>
      <tr><td>${t('ap_velocita')}</td><td>${numero(v.v_rel_jpl_km_s, 5)} km/s</td><td>${numero(v.v_rel_km_s, 5)} km/s</td><td></td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_ap')}</p>`],
  ['cosmologia_eds', (v, esito) => `
    <h3>${t('verifica_eds_titolo')} ${esito}</h3>
    <p>${t('verifica_eds_testo', { s: numero(v.soglia_relativa, 1) })}</p>
    <table class="dati">
      <tr><th>${t('col_grandezza')}</th><th>2/(3 H0)</th><th>${t('col_planetarium')}</th><th>${t('col_scarto')}</th></tr>
      <tr><td>${t('co_g_eta_gyr')}</td><td>${numero(v.eta_esatta_gyr, 8)}</td><td>${numero(v.eta_gyr, 8)}</td><td>${numero(Math.abs(v.scarto_relativo), 2)}</td></tr>
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_eds', { q: conSegno(v.q0, 3), a: numero(v.ammassi_gyr, 4), s1: numero(v.ammassi_stat_gyr, 1), s2: numero(v.ammassi_sist_gyr, 1), f: v.fonte_ammassi })}</p>`],
  ['piccoli_corpi_horizons', (v, esito) => `
    <h3>${t('verifica_pc_titolo')} ${esito}</h3>
    <p>${t('verifica_pc_testo', { s: numero(v.soglia_ua, 2) })}</p>
    <table class="dati">
      <tr><th>${t('col_corpo')}</th><th>${t('pc_giorni_da_epoca')}</th><th>${t('col_scarto')}</th></tr>
      ${v.righe.map((r) => `<tr><td>${r.corpo}</td><td>${intero(Math.round(r.giorni_da_epoca))}</td><td>${numero(r.scarto_ua, 3)} ${t('u_ua')} (${intero(Math.round(r.scarto_ua * 149597870.7))} km)</td></tr>`).join('')}
    </table>
    <p class="nota">${t('fonte')}: ${v.fonte}. ${t('nota_verifica_pc')}</p>`],
);

function percentuale(x) {
  return `${x >= 0 ? '+' : '−'}${numero(Math.abs(x) * 100, 3)}%`;
}

function valoreGrandezza(g, x) {
  if (g === 'eta_dalla_zams_anni') return etaLeggibile(x);
  if (g === 'teff_k') return `${intero(x)} K`;
  if (g === 'luminosita') return `${intero(x)} L☉`;
  if (g === 'raggio') return `${numero(x, 4)} R☉`;
  if (g === 'massa') return `${numero(x, 4)} M☉`;
  return numero(x, 5);
}

const risultatiVerifiche = new Map();

// ---------- dati e fonti ----------
let aggiornamentoAttivo = false;

// descrizione, licenza e citazione arrivano dal motore in italiano: tradotte per nome del file, se c'e' la voce
// Messaggi d'errore dei cataloghi: il motore li compone in italiano, anche annidati
// ("gaia_dr3: zona 3: risposta del servizio non valida"); qui ogni frase nota diventa la sua chiave
// nella lingua scelta, il resto (nomi di file, numeri, errori di rete) resta com'e'.
const FRASI_ERRORE = [
  [/risposta dell'archivio Gaia non valida/g, 'err_risposta_gaia'],
  [/risposta dell'archivio non valida \(mancano ([^)]*)\)/g, 'err_risposta_mancano'],
  [/(\d+) righe invece di (\d+)/g, 'err_righe_invece'],
  [/file non valido \((\d+) righe\)/g, 'err_file_righe'],
  [/file non valido/g, 'err_file'],
  [/(\d+) righe contro (\d+) della copia in uso/g, 'err_righe_contro'],
  [/scaricati (\d+) byte su (\d+)/g, 'err_byte'],
  [/impronta diversa da quella dell'elenco/g, 'err_impronta_elenco'],
  [/impronta SHA-256 diversa da quella attesa/g, 'err_impronta_attesa'],
  [/risposta del servizio non valida/g, 'err_risposta_servizio'],
  [/\bzona (\d+):/g, 'err_zona'],
  [/(\d+) stelle, attese almeno (\d+)/g, 'err_stelle'],
  [/meno di (\d+) righe/g, 'err_meno_righe'],
];
function testoErrore(s) {
  let r = String(s ?? '');
  for (const [re, chiave] of FRASI_ERRORE) r = r.replace(re, (_, a = '', b = '') => t(chiave, { a, b }));
  return r;
}

function testoFonte(tipo, f) {
  const chiave = `fonte_${tipo}_${f.nome.replace(/[^a-z0-9]/gi, '_')}`;
  const s = t(chiave);
  return s === chiave ? f[{ desc: 'descrizione', lic: 'licenza', cit: 'citazione' }[tipo]] : s;
}

function tabellaFonti(r) {
  const righe = r.fonti.map((f) => `<tr>
      <td><code>${f.nome}</code><br><span class="nota">${testoFonte('desc', f)}</span></td>
      <td>${f.origine ? t(`origine_${f.origine}`) : t('nd')}${f.data_dati ? `<br><span class="nota">${f.data_dati.slice(0, 10)}</span>` : ''}</td>
      <td title="${f.sha256 ?? ''}"><code>${f.sha256 ? f.sha256.slice(0, 12) : t('nd')}</code></td>
      <td>${testoFonte('lic', f)}<br><span class="nota">${testoFonte('cit', f)}</span></td></tr>`).join('');
  const a = r.aggiornamento;
  let esiti = '';
  if (a.fase === 'in_corso') esiti = `<p class="nota">${t('aggiornamento_in_corso', { f: a.file ?? '' })}</p>`;
  if (a.fase === 'concluso') {
    esiti = `<ul class="esiti">${Object.entries(a.esiti).map(([nome, e]) => `<li><code>${nome}</code>: ${
      e.esito === 'aggiornato' ? (a.tipo === 'satelliti' ? t('esito_aggiornato_file') : t('esito_aggiornato', { a: intero(e.righe_prima), b: intero(e.righe_dopo) }))
        : e.esito === 'invariato' ? t('esito_invariato') : `<span class="fuori">${t('esito_non_riuscito')}</span> (${testoErrore(e.errore).replaceAll('&', '&amp;').replaceAll('<', '&lt;')})`}</li>`).join('')}</ul>`;
  }
  return `<h3>${t('fonti_titolo')}</h3>
    <p>${t('fonti_testo')}</p>
    <table class="dati compatta">
      <tr><th>${t('col_file')}</th><th>${t('col_origine')}</th><th>SHA-256</th><th>${t('col_licenza')}</th></tr>
      ${righe}
    </table>
    <div class="azioni"><button id="btn-aggiorna-cataloghi"${a.fase === 'in_corso' ? ' disabled' : ''}>${t('aggiorna_cataloghi')}</button></div>
    <p class="nota">${t('aggiorna_cataloghi_nota')}</p>
    <div class="azioni"><button id="btn-scarica-satelliti"${a.fase === 'in_corso' ? ' disabled' : ''}>${t('scarica_satelliti')}</button></div>
    <p class="nota">${t('scarica_satelliti_nota')}</p>
    ${esiti}`;
}

async function mostraFonti() {
  let r;
  try { r = await richiesta('fonti'); } catch (e) {
    const el = $('#ver-fonti'); if (el) el.innerHTML = `<p>${messaggioErrore(e)}</p>`;
    return r;
  }
  const el = $('#ver-fonti');
  if (el) {
    el.innerHTML = tabellaFonti(r);
    $('#btn-aggiorna-cataloghi').onclick = () => aggiornaCataloghi('aggiorna_cataloghi');
    $('#btn-scarica-satelliti').onclick = () => aggiornaCataloghi('scarica_satelliti');
  }
  return r;
}

async function aggiornaCataloghi(tipo = 'aggiorna_cataloghi') {
  if (aggiornamentoAttivo) return;
  try { await richiesta(tipo); } catch (e) { avviso(messaggioErrore(e)); return; }
  aggiornamentoAttivo = true;
  for (;;) {
    await new Promise((ok) => setTimeout(ok, 2000));
    const r = await mostraFonti();
    if (!r || r.aggiornamento.fase !== 'in_corso') {
      aggiornamentoAttivo = false;
      const cambiati = r ? Object.entries(r.aggiornamento.esiti).filter(([, e]) => e.esito === 'aggiornato').map(([n]) => n) : [];
      if (cambiati.length && tipo === 'scarica_satelliti') {
        avviso(t('satelliti_aggiornati'));
      } else if (cambiati.length) {
        await ricaricaStelle();
        avviso(t('cataloghi_aggiornati'));
      }
      return;
    }
  }
}

// il vicinato e i campi Gaia si ricostruiscono dai file nuovi
async function ricaricaStelle() {
  try {
    const i = await richiesta('info');
    impostaModello(i.modello_evoluzione);
    temperaturaColore = i.temperatura_colore;
  } catch { /* restano le fonti di prima */ }
  schedeStelle.clear();
  risultatiVerifiche.delete('trappist1_periodi');
  risultatiVerifiche.delete('distanze_proxima_sirio');
  campo?.rimuovi();
  campo = null;
  for (const c of [...scena.campiGaia]) c.rimuovi();
  livelliGaia = [];
  schedeGaia.clear();
  await caricaVicinato();
}

// ---------- dati protetti (finestra Info) ----------
let protettiAttivo = false;
const escapeHtml = (s) => String(s ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;');

function sezioneProtetti(st) {
  const esiti = st.esiti ?? {};
  const righe = st.dati.map((d) => {
    const e = esiti[d.id];
    let stato = d.installato
      ? `<span class="esito ok">${t('prot_installato')}</span>`
      : `<span class="esito ko">${t('prot_non_installato')}</span><br><span class="nota">${t(`prot_${d.id}_sostituto`)}</span>`;
    if (e?.esito === 'incompleto') stato += `<br><span class="nota">${t('prot_incompleto', { elenco: e.mancano.map(escapeHtml).join(', ') })}</span>`;
    if (e?.esito === 'non_riuscito') stato += `<br><span class="fuori">${t('esito_non_riuscito')}</span> <span class="nota">(${escapeHtml(testoErrore(e.errore))})</span>`;
    const occupato = st.fase === 'in_corso';
    return `<tr>
      <td><strong>${t(`prot_${d.id}_nome`)}</strong><br><span class="nota">${t(`prot_${d.id}_funzioni`)}</span></td>
      <td>${escapeHtml(d.titolare)}<br><span class="nota">${t(`prot_${d.id}_condizioni`)}</span><br><a href="${d.pagina}" target="_blank" rel="noopener">${escapeHtml(d.pagina.replace(/^https?:\/\//, ''))}</a></td>
      <td>${stato}${d.installato ? '' : `<div class="azioni"><button data-protetto="${d.id}"${occupato ? ' disabled' : ''}>${t('prot_ho_autorizzazione')}</button></div>`}</td></tr>`;
  }).join('');
  let corso = '';
  if (st.fase === 'in_corso') {
    const a = st.avanzamento ?? {};
    const perc = a.totale ? ` ${Math.floor(100 * a.scaricati / a.totale)}%` : '';
    corso = `<p class="nota">${t('prot_in_corso', { f: escapeHtml(st.file ?? '') })}${perc}</p>`;
  }
  if (st.errore) corso += `<p class="fuori">${escapeHtml(testoErrore(st.errore))}</p>`;
  const ignoti = (st.non_riconosciuti ?? []).length
    ? `<p class="nota">${t('prot_non_riconosciuti', { elenco: st.non_riconosciuti.map(escapeHtml).join(', ') })}</p>` : '';
  return `<h3>${t('prot_titolo')}</h3>
    <p>${t('prot_testo', { cartella: escapeHtml(st.cartella) })}</p>
    <table class="dati compatta">
      <tr><th>${t('prot_col_dato')}</th><th>${t('prot_col_titolare')}</th><th>${t('prot_col_stato')}</th></tr>
      ${righe}
    </table>
    <div class="azioni"><button id="btn-cerca-protetti"${st.fase === 'in_corso' ? ' disabled' : ''}>${t('prot_cerca')}</button></div>
    ${corso}${ignoti}
    <div class="dichiarazione-legale">${t('prot_dichiarazione_legale')}</div>`;
}

async function mostraProtetti() {
  const el = $('#info-protetti');
  if (!el) return null;
  let r;
  try { r = await richiesta('protetti'); } catch (e) { el.innerHTML = `<p>${messaggioErrore(e)}</p>`; return null; }
  if (!$('#info-protetti')) return r.protetti;
  el.innerHTML = sezioneProtetti(r.protetti);
  el.querySelectorAll('button[data-protetto]').forEach((b) => { b.onclick = () => apriDichiarazione(b.dataset.protetto); });
  $('#btn-cerca-protetti').onclick = () => lavoroProtetti('cerca_protetti', {});
  return r.protetti;
}

function apriDichiarazione(id) {
  $('#dichiarazione-contenuto').innerHTML = `<p><strong>${t(`prot_${id}_nome`)}</strong></p>
    <p>${t('prot_dialogo_testo')}</p>
    <div class="dichiarazione-legale">${t('prot_dichiarazione_legale')}</div>`;
  const spunta = $('#dichiarazione-spunta');
  const conferma = $('#dichiarazione-conferma');
  spunta.checked = false;
  conferma.disabled = true;
  spunta.onchange = () => { conferma.disabled = !spunta.checked; };
  const chiudi = () => { $('#dichiarazione').hidden = true; };
  conferma.onclick = () => {
    if (!spunta.checked) return;
    chiudi();
    lavoroProtetti('scarica_protetto', { id, dichiarazione: true });
  };
  $('#dichiarazione-annulla').onclick = chiudi;
  $('#dichiarazione .chiudi').onclick = chiudi;
  $('#dichiarazione').hidden = false;
}

async function lavoroProtetti(tipo, campi) {
  if (protettiAttivo) return;
  let r;
  try { r = await richiesta(tipo, campi); } catch (e) { avviso(messaggioErrore(e)); return; }
  if (!r.avviato) { avviso(t('prot_occupato')); return; }
  protettiAttivo = true;
  try {
    for (;;) {
      await new Promise((ok) => setTimeout(ok, 2000));
      let st;
      try { st = await mostraProtetti() ?? (await richiesta('protetti')).protetti; } catch { continue; }
      if (st.fase === 'in_corso') continue;
      const integrati = Object.entries(st.esiti ?? {}).filter(([, e]) => e.esito === 'integrato').map(([id]) => id);
      if (integrati.length) {
        risultatiVerifiche.clear();
        if (integrati.includes('mamajek')) await ricaricaStelle();
        avviso(t('prot_integrati', { elenco: integrati.map((id) => t(`prot_${id}_nome`)).join(', ') }));
      }
      return;
    }
  } finally { protettiAttivo = false; }
}

function apriVerifiche() {
  $('#verifiche').hidden = false;
  const corpo = $('#verifiche-contenuto');
  corpo.innerHTML = `<section id="ver-fonti"><p class="nota">${t('caricamento')}</p></section>` + SEZIONI_VERIFICA.map(([nome]) => `<section id="ver-${nome}"><p class="nota">${t('verifica_in_corso')}${['mercurio_relativita', 'cento_anni_de440', 'trappist1_periodi', 'galassia_periodo', 'cosmologia_planck', 'gliese710_bailer_jones'].includes(nome) ? ` ${t('verifica_lunga')}` : nome === 'gruppo_locale_sawala' ? ` ${t('verifica_molto_lunga')}` : ''}</p></section>`).join('');
  mostraFonti();
  for (const [nome, disegna] of SEZIONI_VERIFICA) {
    const mostra = (v) => {
      const el = $(`#ver-${nome}`);
      if (!el) return;
      el.innerHTML = disegna(v, `<span class="esito ${v.superata ? 'ok' : 'ko'}">${t(v.superata ? 'superata' : 'non_superata')}</span>`);
    };
    if (risultatiVerifiche.has(nome)) { mostra(risultatiVerifiche.get(nome)); continue; }
    richiesta('verifica', { nome })
      .then((v) => { risultatiVerifiche.set(nome, v); mostra(v); })
      .catch((e) => { const el = $(`#ver-${nome}`); if (el) el.innerHTML = `<p>${messaggioErrore(e)}</p>`; });
  }
}

// ---------- ricerca ----------
// nome italiano tradizionale -> nome proprio IAU usato dai cataloghi (solo dove i due differiscono)
const NOMI_STELLE_ITALIANI = [
  ['Sirio', 'Sirius'], ['Canopo', 'Canopus'], ['Arturo', 'Arcturus'], ['Procione', 'Procyon'],
  ['Polluce', 'Pollux'], ['Castore', 'Castor'], ['Regolo', 'Regulus'], ['Stella Polare', 'Polaris'],
  ['Polare', 'Polaris'], ['Alcione', 'Alcyone'], ['Alfa Centauri', 'Rigil Kentaurus'],
  ['Stella di Barnard', "Barnard's Star"], ['Stella di Teegarden', "Teegarden's Star"],
  ['Stella di Kapteyn', "Kapteyn's Star"], ['Stella di Luyten', "Luyten's Star"],
];

function preparaRicerca() {
  const voci = [...catalogo, ...(esterno ? esterno.catalogo : [])].map((c) => [nomeDi(c.id), c.id]);
  if (campo) {
    for (const [i, n] of campo.nomi) voci.push([n, `stella:${i}`]);
    for (const [i, n] of sistemiStelle) if (campo.nomi.get(i) !== n) voci.push([n, `stella:${i}`]);
    // i cataloghi danno i nomi propri dell'IAU: si cercano anche con il nome italiano tradizionale
    const perNome = new Map([...campo.nomi].map(([i, n]) => [n, i]));
    for (const [italiano, iau] of NOMI_STELLE_ITALIANI) {
      if (perNome.has(iau)) voci.push([italiano, `stella:${perNome.get(iau)}`]);
    }
  }
  if (scena?.modello) voci.push([t('centro_galattico'), 'galassia:centro']);
  if (scena?.gruppo) for (const g of scena.gruppo.galassie) if (g !== 'MW') voci.push([nomeDi(`gruppo:${g}`), `gruppo:${g}`]);
  if (scena?.buchiNeri) for (const b of scena.buchiNeri.voci) voci.push([b.nome, `bn:${b.id}`]);
  if (scena?.nebulose) {
    for (const n of scena.nebulose.voci) {
      const id = `neb:${n.i}`;
      const nomi = new Set([nomeNebulosa(n.i), n.nome, ...n.alias.split(';').map((x) => x.trim()).filter(Boolean)]);
      for (const x of nomi) voci.push([x, id]);
    }
  }
  voci.push([t('universo'), 'cosmo:universo']);
  indiceRicerca = voci.map(([n, id]) => [n.toLowerCase(), n, id]);
  suggerimenti();
}

// suggerimenti: al massimo 30, per non appesantire l'elenco con decine di migliaia di nomi
function suggerimenti() {
  const testo = $('#cerca').value.trim().toLowerCase();
  const scelti = testo
    ? indiceRicerca.filter((v) => v[0].startsWith(testo)).slice(0, 30)
    : indiceRicerca.filter((v) => !v[2].startsWith('stella:')).slice(0, 30);
  $('#elenco-corpi').innerHTML = scelti.map((v) => `<option value="${v[1]}"></option>`).join('');
  clearTimeout(suggerimenti.timer);
  if (testo && piccoli?.disponibile && scelti.length < 10) {
    suggerimenti.timer = setTimeout(async () => {
      try {
        const d = await richiesta('piccoli_corpi', { cerca: testo });
        if ($('#cerca').value.trim().toLowerCase() !== testo) return;
        for (const r of d.risultati) titoliRicerca.set(r.titolo.toLowerCase(), r.indice);
        $('#elenco-corpi').insertAdjacentHTML('beforeend', d.risultati.map((r) => `<option value="${r.titolo}"></option>`).join(''));
      } catch { /* ricerca non disponibile */ }
    }, 250);
  }
}

async function cerca() {
  const testo = $('#cerca').value.trim().toLowerCase();
  const v = testo && (indiceRicerca.find((x) => x[0] === testo) || indiceRicerca.find((x) => x[0].startsWith(testo)));
  if (!v) {
    // asteroidi e comete: titolo scelto fra i suggerimenti, oppure il primo risultato del motore
    let indice = titoliRicerca.get(testo);
    if (indice === undefined && testo && piccoli?.disponibile) {
      try { indice = (await richiesta('piccoli_corpi', { cerca: testo })).risultati[0]?.indice; } catch { indice = undefined; }
    }
    if (indice === undefined) { avviso(t('cerca_nessuno')); return; }
    $('#cerca').value = '';
    suggerimenti();
    vediPiccolo(`pc:${indice}`, true);
    return;
  }
  const id = v[2];
  $('#cerca').value = '';
  suggerimenti();
  if (modoMisura) { sceltaMisura(id); return; }
  scena.selezionato = id;
  aggiornaPannello();
  if (id === 'galassia:centro') { vediGalassia(); return; }
  if (id === 'cosmo:universo') { vediUniverso(); return; }
  if (id.startsWith('gruppo:') || id.startsWith('bn:') || id.startsWith('neb:')) { scena.centra(id); return; }
  if (id.startsWith('stella:') || statoCorrente?.corpi.some((x) => x.id === id)) scena.centra(id);
}

// ---------- lingua ----------
function cambiaLingua(l) {
  impostaLingua(l);
  document.querySelectorAll('.lingua button').forEach((b) => b.classList.toggle('attivo', b.dataset.lingua === l));
  aggiornaRiquadroPiccoli();
  $('#btn-navigazione').aggiornaTesto?.();
  if (scena) { $('#pannello').dataset.id = ''; scena.aggiornaNomi(nomeDi); scena.modello?.aggiornaNome(); scena.gruppo?.aggiornaNomi(); scena.nebulose?.aggiornaNomi(nomeDi); aggiornaTempoGalattico(); preparaRicerca(); aggiornaPannello(); aggiornaMisura(); aggiornaAvvisoScala(); preparaVelocita(); aggiornaPulsanti(); if (!$('#laboratorio').hidden) aggiornaLaboratorio(); aggiornaEsperimentoCorpo(true); }
  if (infoMotore) $('#intervallo').textContent = t('intervallo', { a: infoMotore.intervallo.utc_inizio.slice(0, 10), b: infoMotore.intervallo.utc_fine.slice(0, 10) });
  if (statoCorrente) $('#data-tdb').textContent = t('jd_tdb', { jd: statoCorrente.jd_tdb.toFixed(5) });
  if (!$('#verifiche').hidden) apriVerifiche();
  if (!$('#orizzonte').hidden && datiOrizzonte) { vistaOrizzonte?.ferma(); disegnaOrizzonte(); }
  if (!$('#formazione').hidden && formazione) disegnaFormazione();
  if (!$('#info').hidden) { $('#info-contenuto').innerHTML = contenutoInfo(t); mostraProtetti(); }
}

function aggiornaAvvisoScala() {
  const f = scena.fattore;
  const el = $('#avviso-scala');
  el.hidden = f === 1;
  el.textContent = t('avviso_ingrandimento', { f });
}

// ---------- solo navigazione e tastiera ----------
// Con «Solo navigazione» attivo il clic sulla scena e sui nomi non seleziona (utile con il touchpad);
// si sceglie con la ricerca, e la misura delle distanze funziona comunque. La scelta resta nel browser.
function preparaNavigazione() {
  const b = $('#btn-navigazione');
  let solo = false;
  try { solo = localStorage.getItem('planetarium.solo_navigazione') === '1'; } catch { /* nessuna memoria */ }
  const mostra = () => { document.body.classList.toggle('solo-navigazione', solo); b.classList.toggle('attivo', solo); b.setAttribute('aria-pressed', String(solo)); b.title = `${t(solo ? 'solo_navigazione_si' : 'solo_navigazione_no')}\n\n${t('aiuto')}`; };   // stato del pulsante e comandi di mouse e tastiera
  b.onclick = () => {
    solo = !solo;
    try { localStorage.setItem('planetarium.solo_navigazione', solo ? '1' : '0'); } catch { /* nessuna memoria */ }
    mostra();
    b.blur();   // la barra spaziatrice resta per avviare e fermare il tempo
  };
  b.aggiornaTesto = mostra;
  mostra();
  scena.selezioneAttiva = () => !solo || !!modoMisura;
  // tastiera solo sulla scena: non mentre si scrive o con una finestra aperta
  scena.tastieraAttiva = () => !['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)
    && !document.querySelector('.velo:not([hidden])');
}

// ---------- avvio ----------
async function avvio() {
  // l'altezza vera del piede (una o piu' righe) sposta aiuto, avvisi e riquadri che gli stanno sopra
  const piede = document.querySelector('.tempo');
  new ResizeObserver(() => document.documentElement.style.setProperty('--piede', `${Math.ceil(piede.getBoundingClientRect().height)}px`)).observe(piede);
  await caricaLingue();
  cambiaLingua(linguaCorrente());
  document.querySelectorAll('.lingua button').forEach((b) => { b.onclick = () => cambiaLingua(b.dataset.lingua); });

  const info = await attendiDati();
  infoMotore = info;
  impostaModello(info.modello_evoluzione);
  temperaturaColore = info.temperatura_colore;
  $('#intervallo').textContent = t('intervallo', { a: info.intervallo.utc_inizio.slice(0, 10), b: info.intervallo.utc_fine.slice(0, 10) });
  $('#data').min = info.intervallo.utc_inizio.slice(0, 16);
  $('#data').max = info.intervallo.utc_fine.slice(0, 16);

  catalogo = (await richiesta('corpi')).corpi;
  perId = new Map(catalogo.map((c) => [c.id, c]));
  scena = new Scena($('#vista'), $('#etichette'));
  scena.creaCorpi(catalogo, nomeDi);
  scena.alSeleziona = seleziona;
  preparaNavigazione();
  scena.alCentra = (id) => { scena.selezionato = id; aggiornaPannello(); scena.centra(id); };
  preparaRicerca();

  await vaiAllaData(null);
  scena.centra('sole', false);
  scena.camera.position.set(0, 4e8, 7e8);
  caricaVicinato();
  caricaPiccoli();
  caricaBuchiNeri();
  caricaNebulose();

  preparaVelocita();
  aggiornaPulsanti();
  flusso = new FlussoSimulazione(alMessaggioSimulazione, (aperto) => {
    if (!aperto && (sim.attiva || sim.preparazione)) {
      sim.attiva = false; sim.inCorso = false; sim.preparazione = false;
      aggiornaPulsanti();
      avviso(t('errore_motore_irraggiungibile'));
    }
  });
  $('#btn-play').onclick = playPausa;
  $('#btn-lab').onclick = () => ($('#laboratorio').hidden ? apriLaboratorio() : chiudiLaboratorio());
  $('#laboratorio .chiudi').onclick = chiudiLaboratorio;
  $('#lab-file').onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    try { applicaScenario(JSON.parse(await file.text())); } catch { avviso(t('errore_scenario_non_valido')); }
  };
  try { indiceScenari = await (await fetch('scenari/indice.json')).json(); } catch { indiceScenari = []; }
  $('#btn-verso').onclick = () => {
    sim.verso = -sim.verso;
    if (sim.attiva) flusso.invia('velocita', { giorni_al_secondo: velocitaScelta() });
    aggiornaPulsanti();
  };
  $('#velocita').onchange = () => { if (sim.attiva) flusso.invia('velocita', { giorni_al_secondo: velocitaScelta() }); };
  $('#chk-scie').onchange = (e) => scena.mostraScie(e.target.checked);
  $('#chk-za').onchange = (e) => scena.mostraZona(e.target.checked);
  $('#chk-bracci').checked = preferenzaBracci();
  $('#chk-bracci').onchange = (e) => mostraBracci(e.target.checked);
  $('#sel-nebulose').value = preferenzaNebulose();
  $('#sel-nebulose').onchange = (e) => {
    scena.nebulose?.imposta(e.target.value);
    try { localStorage.setItem('planetarium.nebulose', e.target.value); } catch { /* memoria non disponibile */ }
  };
  $('#chk-satelliti').onchange = () => {
    // cambia l'insieme dei corpi: si riparte dall'istante raggiunto
    if (sim.attiva) avviaSimulazione(statoCorrente.data_utc, sim.inCorso);
  };
  $('#btn-adesso').onclick = () => vaiAllaData(null);
  $('#modulo-data').onsubmit = (e) => { e.preventDefault(); vaiAllaData(`${$('#data').value}:00Z`); };
  $('#modulo-cerca').onsubmit = (e) => { e.preventDefault(); cerca(); };
  $('#cerca').oninput = suggerimenti;
  $('#btn-ritorno').onclick = tornaAlSistemaSolare;
  $('#mag-limite').oninput = (e) => {
    $('#mag-limite-valore').textContent = numero(Number(e.target.value), 3);
    campo?.impostaMagLimite(Number(e.target.value));
    for (const c of scena.campiGaia) c.impostaMagLimite(Number(e.target.value));
  };
  $('#btn-sistema').onclick = vediSistemaSolare;
  $('#btn-piccoli').onclick = apriPiccoli;
  $('#piccoli .chiudi').onclick = () => { $('#piccoli').hidden = true; };
  $('#btn-galassia').onclick = vediGalassia;
  $('#btn-gruppo').onclick = vediGruppo;
  $('#btn-universo').onclick = vediUniverso;
  setInterval(controllaLivelli, 1000);
  $('#btn-misura').onclick = () => (modoMisura ? chiudiMisura() : avviaMisura());
  $('#misura .chiudi').onclick = chiudiMisura;
  $('#btn-verifiche').onclick = apriVerifiche;
  $('#btn-info').onclick = () => { $('#info-contenuto').innerHTML = contenutoInfo(t); $('#info').hidden = false; mostraProtetti(); };
  $('#info .chiudi').onclick = () => { $('#info').hidden = true; };
  $('#info').onclick = (e) => { if (e.target.id === 'info') $('#info').hidden = true; };
  $('#verifiche .chiudi').onclick = () => { $('#verifiche').hidden = true; };
  $('#kirkwood .chiudi').onclick = () => { $('#kirkwood').hidden = true; };
  $('#g710 .chiudi').onclick = () => { $('#g710').hidden = true; clearTimeout(attesaG710); };
  $('#g710').onclick = (e) => { if (e.target.id === 'g710') { $('#g710').hidden = true; clearTimeout(attesaG710); } };
  $('#kirkwood').onclick = (e) => { if (e.target.id === 'kirkwood') $('#kirkwood').hidden = true; };
  $('#p9 .chiudi').onclick = () => { $('#p9').hidden = true; };
  $('#formazione .chiudi').onclick = chiudiFormazione;
  $('#formazione').onclick = (e) => { if (e.target.id === 'formazione') chiudiFormazione(); };
  $('#collasso .chiudi').onclick = () => { $('#collasso').hidden = true; animCollasso?.ferma(); };
  $('#collasso').onclick = (e) => { if (e.target.id === 'collasso') { $('#collasso').hidden = true; animCollasso?.ferma(); } };
  $('#orizzonte .chiudi').onclick = chiudiOrizzonte;
  $('#orizzonte').onclick = (e) => { if (e.target.id === 'orizzonte') chiudiOrizzonte(); };
  $('#p9').onclick = (e) => { if (e.target.id === 'p9') $('#p9').hidden = true; };
  $('#verifiche').onclick = (e) => { if (e.target.id === 'verifiche') $('#verifiche').hidden = true; };
  $('#scala').onchange = (e) => { scena.impostaFattore(Number(e.target.value)); aggiornaAvvisoScala(); };
  document.addEventListener('keydown', (e) => {
    const campo = ['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement.tagName);
    if (e.key === ' ' && !campo) { e.preventDefault(); playPausa(); }
    if (e.key === 'Escape') { $('#info').hidden = true; $('#verifiche').hidden = true; $('#kirkwood').hidden = true; $('#g710').hidden = true; $('#p9').hidden = true; $('#collasso').hidden = true; animCollasso?.ferma(); chiudiFormazione(); chiudiOrizzonte(); $('#piccoli').hidden = true; $('#partenza').hidden = true; if (modoMisura) chiudiMisura(); chiudiLaboratorio(); }
  });
  applicaTesti();
}

avvio();
