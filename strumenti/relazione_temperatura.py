# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Ricava la tabella colore BP-RP -> temperatura di backend/motore/temperatura.py dalle temperature
GSP-Phot di Gaia DR3 (Andrae e colleghi 2023, A&A 674, A27) delle stelle entro 100 pc.

Uso:
    python strumenti/relazione_temperatura.py scarica CARTELLA        # 768 zone di source_id, entro 100 pc
    python strumenti/relazione_temperatura.py scarica_calde CARTELLA  # stelle calde fino a 500 pc
    python strumenti/relazione_temperatura.py tabella CARTELLA        # stampa la tabella da copiare nel modulo

Stelle calde: entro 100 pc quasi nessuna stella di sequenza principale e' piu' blu di BP-RP 0. Per
BP-RP sotto 0,3 si aggiungono le stelle fino a 500 pc (parallasse oltre 2 mas, errore relativo sotto
il 10%) con estinzione GSP-Phot A_G sotto 0,1 magnitudini, cosi' che il colore osservato sia quasi
quello intrinseco.

Selezione: parallasse oltre 10 mas con errore relativo sotto il 10%; sequenza principale (fuori le
giganti, M_G < 4 con BP-RP > 0,9, e le nane bianche, sotto M_G = 2,5 + 3,5 BP-RP). Da BP-RP 1,6 in
su si usano solo le soluzioni con la libreria MARCS: quelle con PHOENIX si accumulano sul bordo
della griglia a 3000 K (mediana 3001 K per tutti i colori oltre 3,0, misurata il 27 novembre 2026)
e trascinerebbero in basso le mediane. Per ogni intervallo di 0,05 in BP-RP con almeno 30 stelle si
prende la mediana; la tabella si rende poi monotona (temperatura non crescente col colore).
"""
import glob
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

URL = "https://gaia.ari.uni-heidelberg.de/tap/sync"
ZONE = 768
PASSO = 4 ** 9 * 2 ** 35
COLONNE = ("source_id, parallax, phot_g_mean_mag, bp_rp, teff_gspphot, logg_gspphot, mh_gspphot, "
           "ag_gspphot, libname_gspphot")
LARGHEZZA = 0.05
MINIMO = 30
SOLO_MARCS_DA = 1.6


FILTRI = {
    "z": "parallax > 10 AND parallax_over_error > 10 AND teff_gspphot IS NOT NULL",
    "c": ("parallax > 2 AND parallax <= 10 AND parallax_over_error > 10 AND bp_rp < 0.3 "
          "AND ag_gspphot < 0.1 AND teff_gspphot IS NOT NULL"),
}
CALDE_FINO_A = 0.3


def _zona(cartella: Path, k: int, tipo: str = "z") -> int:
    f = cartella / f"{tipo}{k:03d}.csv"
    if f.exists():
        return 0
    q = (f"SELECT {COLONNE} FROM gaiadr3.gaia_source WHERE source_id >= {k * PASSO} "
         f"AND source_id < {(k + 1) * PASSO} AND {FILTRI[tipo]}")
    corpo = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
                                    "MAXREC": "500000", "QUERY": q}).encode()
    ultimo = None
    for t in range(4):
        try:
            r = urllib.request.Request(URL, data=corpo, headers={"User-Agent": "Planetarium/0.1"})
            testo = urllib.request.urlopen(r, timeout=300).read().decode("utf-8")
            if not testo.startswith("source_id"):
                raise IOError(testo[:200])
            f.write_text(testo, encoding="utf-8")
            return testo.count("\n") - 1
        except Exception as e:
            ultimo = e
            time.sleep(5 * (t + 1))
    raise IOError(f"zona {k}: {ultimo}")


def scarica(cartella: Path, tipo: str = "z"):
    cartella.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        n = list(ex.map(lambda k: _zona(cartella, k, tipo), range(ZONE)))
    print("righe", sum(n))


def leggi(cartella: Path) -> dict:
    col = {c: [] for c in ("par", "g", "c", "t", "ag", "lib", "vicina")}
    for f in sorted(glob.glob(str(cartella / "[zc]*.csv"))):
        for riga in open(f, encoding="utf-8").read().splitlines()[1:]:
            p = riga.split(",")
            if len(p) < 9 or not p[3] or not p[4]:
                continue
            col["par"].append(float(p[1]))
            col["g"].append(float(p[2]))
            col["c"].append(float(p[3]))
            col["t"].append(float(p[4]))
            col["ag"].append(float(p[7]) if p[7] else np.nan)
            col["lib"].append(p[8].strip('"'))
            col["vicina"].append(Path(f).name.startswith("z"))
    return {k: np.array(v) for k, v in col.items()}


def tabella(d: dict):
    mg = d["g"] + 5 * np.log10(d["par"] / 100.0)
    c, t = d["c"], d["t"]
    sp = ~((mg < 4.0) & (c > 0.9)) & (mg < 2.5 + 3.5 * c)
    sp &= (c < SOLO_MARCS_DA) | (d["lib"] == "MARCS")
    # oltre 100 pc solo le stelle calde (scaricate gia' con A_G < 0,1)
    sp &= d["vicina"] | (c < CALDE_FINO_A)
    bordi = np.arange(np.floor(c[sp].min() / LARGHEZZA) * LARGHEZZA, c[sp].max() + LARGHEZZA, LARGHEZZA)
    xs, ts, ns = [], [], []
    for lo, hi in zip(bordi[:-1], bordi[1:]):
        s = sp & (c >= lo) & (c < hi)
        if s.sum() >= MINIMO:
            xs.append(float(np.median(c[s])))
            ts.append(float(np.median(t[s])))
            ns.append(int(s.sum()))
    ts = np.minimum.accumulate(np.array(ts))
    print(f"# {sp.sum()} stelle di sequenza principale, {len(xs)} intervalli")
    print("GSP_BP_RP = np.array([" + ", ".join(f"{x:.3f}" for x in xs) + "])")
    print("GSP_TEFF = np.array([" + ", ".join(f"{x:.0f}" for x in ts) + "])")
    print("GSP_N = (" + ", ".join(str(n) for n in ns) + ")")


if __name__ == "__main__":
    azione, cartella = sys.argv[1], Path(sys.argv[2])
    if azione == "scarica":
        scarica(cartella)
    elif azione == "scarica_calde":
        scarica(cartella, "c")
    else:
        tabella(leggi(cartella))
