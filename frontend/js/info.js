// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Firma dell'applicazione: nome, versione, anno di pubblicazione, autore e gruppo di ricerca.
// La versione e l'anno si cambiano solo qui.

export const NOME = 'Planetarium Lab 3D';
export const SIGLA = 'PL3D';
export const VERSIONE = '1.0.0';
export const ANNO = 2026;
export const AUTORE = 'Marco Galli';
export const ORCID = '0009-0000-2569-1168';

export function contenutoInfo(t) {
  return `
    <div class="info-testa">
      <img src="img/logo.png" alt="Hit It Off" class="info-logo">
      <div>
        <p class="info-nome">${NOME} <span class="info-sigla">(${SIGLA})</span></p>
        <p class="nota">${t('sottotitolo')}</p>
      </div>
    </div>
    <table class="dati">
      <tr><th>${t('info_versione')}</th><td>${VERSIONE}</td></tr>
      <tr><th>${t('info_anno')}</th><td>${ANNO}</td></tr>
      <tr><th>${t('info_autore')}</th><td>${AUTORE}<br><a href="https://orcid.org/${ORCID}" target="_blank" rel="noopener">ORCID ${ORCID}</a></td></tr>
      <tr><th>${t('info_gruppo')}</th><td>Hit It Off</td></tr>
      <tr><th>${t('info_licenza')}</th><td>GPL-3.0 ${t('info_con_termini')}</td></tr>
    </table>
    <p class="nota">Copyright © ${ANNO} ${AUTORE}, Hit It Off. ${t('info_licenza_testo')}</p>
    <p>${t('info_hit_it_off')}</p>
    <p>${t('info_claude')}</p>
    <p class="nota">${t('info_librerie')}</p>
    <h3>${t('info_dati_titolo')}</h3>
    ${t('info_dati_testo')}
    <section id="info-protetti"><p class="nota">${t('caricamento')}</p></section>`;
}
