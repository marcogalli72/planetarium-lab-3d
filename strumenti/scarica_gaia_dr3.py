# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Scarica il catalogo Gaia DR3 della Galassia fuori dal programma, con lo stesso codice del
motore (backend/motore/gaia_dr3.py): stelle con G < 12 e parallasse misurata al 20% o meglio,
per zone di cielo, dal servizio TAP dell'ARI di Heidelberg o, in alternativa, dall'archivio ESA.

Uso, dalla cartella del progetto:  python strumenti/scarica_gaia_dr3.py CARTELLA [URL_TAP]
Le zone si salvano in CARTELLA una per file: lo scaricamento si puo' interrompere e riprendere.
Alla fine scrive CARTELLA/gaia_dr3.csv e il file compatto CARTELLA/gaia_dr3_g12.npz, da copiare
in dati/stelle se si vuole evitare lo scaricamento al primo avvio.
"""
import sys
from pathlib import Path

RADICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RADICE))
from backend.motore import dati, gaia_dr3  # noqa: E402


def main():
    cartella = Path(sys.argv[1])
    voce = dati.FILE_RICHIESTI["gaia_dr3_g12.npz"]
    urls = [sys.argv[2]] if len(sys.argv) > 2 else [voce["url"]] + voce.get("url_alternativi", [])

    def avanzamento(fatte, totale):
        if fatte % 32 == 0 or fatte == totale:
            print(f"{fatte}/{totale} zone", flush=True)

    unito = gaia_dr3.scarica(urls, cartella, avanzamento)
    gaia_dr3.converti(unito, cartella / "gaia_dr3_g12.npz")
    print(f"fatto: {cartella / 'gaia_dr3_g12.npz'}", flush=True)


if __name__ == "__main__":
    main()
