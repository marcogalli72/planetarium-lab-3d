# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Prepara la copia di riferimento dei dati (cartella dati_base) dalla cartella dati in uso.

Uso, dalla cartella del progetto:  python strumenti/prepara_dati_base.py
Copia i file la cui licenza ne permette la ridistribuzione, scrive dati_base/elenco.json
(impronte SHA-256, date, fonti, licenze) e dati_base/LICENZE_DATI.md. I file grandi non vanno
nel repository (.gitignore): entrano nell'immagine Docker e nel record Zenodo; elenco.json e
LICENZE_DATI.md si.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE))
from backend.motore import dati  # noqa: E402

BASE = RADICE / "dati_base"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def _richiesta_zone(voce):
    """Per i cataloghi scaricati per zone di cielo: tabella, filtro, colonne e zone."""
    if not voce.get("zone"):
        return None
    from backend.motore import gaia_dr3
    return {"QUERY": gaia_dr3.query(0).replace("source_id >= 0 AND source_id < " + str(gaia_dr3.PASSO),
                                          "source_id in [k PASSO, (k+1) PASSO)"),
            "zone": gaia_dr3.ZONE, "PASSO": gaia_dr3.PASSO,
            "url_alternativi": voce.get("url_alternativi", []),
            "esclusione": f"parallax > {gaia_dr3.PARALLASSE_GCNS_MAS} mas (stelle del GCNS)"}


TERZI = """
## Codice e relazioni di terzi

| Elemento | Uso | Licenza | Citazione |
|---|---|---|---|
| COSMIC 4.3.6 (cosmic-popsynth) | formule SSE dell'evoluzione stellare, in uso quando le tracce MIST non sono installate | MIT | Breivik, K. et al. 2020, ApJ 898, 71; Hurley, J. R., Pols, O. R. & Tout, C. A. 2000, MNRAS 315, 543 |
| colte (L. Casagrande) | coefficienti della relazione fra colore BP-RP e temperatura, in `backend/motore/temperatura.py` con l'avviso MIT | MIT | Casagrande, L. et al. 2021, MNRAS 507, 2684 |
| Temperature GSP-Phot di Gaia DR3 | mediane per intervallo di colore, agli estremi caldo e freddo della relazione | CC BY-NC 3.0 IGO (dati Gaia, ESA) | Andrae, R. et al. 2023, A&A 674, A27 |
| Formula di Ballesteros | temperatura dal colore B-V per le stelle solo Hipparcos | formula pubblicata, implementata nel codice del programma | Ballesteros, F. J. 2012, EPL 97, 34008 |
"""


def main():
    BASE.mkdir(exist_ok=True)
    precedente = dati.elenco_base()
    m = dati.manifesto()
    elenco = {"formato": "planetarium-dati-base", "versione": 1, "zenodo": precedente.get("zenodo"), "file": {}}
    righe_licenze = []
    for nome, voce in dati.FILE_RICHIESTI.items():
        righe_licenze.append(f"| `{nome}` | {voce['descrizione']} | {voce['licenza']} | {voce['citazione']} | "
                             f"{'sì' if voce['ridistribuibile'] else 'no: si scarica dalla fonte'} |")
        if not voce["ridistribuibile"]:
            (BASE / nome).unlink(missing_ok=True)
            continue
        sorgente = dati.percorso(nome)
        if not sorgente.exists():
            sys.exit(f"manca {sorgente}: avviare prima il programma perche' scarichi i dati")
        impronta = sha256(sorgente)
        if m.get(nome, {}).get("sha256") not in (None, impronta):
            sys.exit(f"{nome}: impronta diversa da quella del manifesto")
        shutil.copyfile(sorgente, BASE / nome)
        r = m.get(nome, {})
        elenco["file"][nome] = {
            "sha256": impronta, "byte": sorgente.stat().st_size,
            "data_dati": r.get("data_dati") or r.get("scaricato"),
            "sha256_sorgente": r.get("sha256_sorgente"),
            "url": voce["url"], "richiesta": voce.get("post") or _richiesta_zone(voce),
            "licenza": voce["licenza"], "citazione": voce["citazione"],
        }
        print(f"{nome}: {sorgente.stat().st_size / 1e6:.1f} MB")
    (BASE / "elenco.json").write_text(json.dumps(elenco, indent=2, ensure_ascii=False), encoding="utf-8")
    (BASE / "LICENZE_DATI.md").write_text(
        "# Licenze dei dati\n\n"
        "Il codice del Planetarium è distribuito con licenza GPL-3.0. I dati restano dei loro autori, "
        "con le licenze qui sotto; ogni file incluso è identico a quello ottenuto dalla fonte originale "
        "con la richiesta indicata in `elenco.json`, salvo la riduzione al formato compatto descritta "
        "nel modulo che lo legge.\n\n"
        "| File | Contenuto | Licenza | Citazione richiesta | Incluso |\n|---|---|---|---|---|\n"
        + "\n".join(righe_licenze) + "\n" + TERZI,
        encoding="utf-8")
    print("elenco.json e LICENZE_DATI.md scritti")


if __name__ == "__main__":
    main()
