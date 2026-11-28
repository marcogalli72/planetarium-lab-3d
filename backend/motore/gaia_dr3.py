# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Stelle della Galassia misurate da Gaia DR3 (Gaia Collaboration, Vallenari e colleghi 2023,
A&A 674, A1): magnitudine G < 12 e parallasse misurata al 20% o meglio.

Le stelle entro 100 pc (parallasse > 10 mas) sono gia' nel GCNS e qui si escludono. Distanza
dall'inverso della parallasse, accettabile con errori entro il 20%. Posizioni all'epoca 2016,0.
Lo scaricamento divide il cielo nei 768 pixel HEALPix di livello 3: l'identificativo Gaia
contiene il pixel di livello 12 (source_id // 2^35), quindi ogni zona e' un intervallo di
source_id e ogni richiesta resta breve. Ogni zona si salva a parte: lo scaricamento riprende
da dove si era fermato.

Livelli di dettaglio per l'interfaccia: G < 9, da 9 a 10,5, da 10,5 a 12.
"""
import concurrent.futures as cf
import csv
import math
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

COLONNE = ("source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmdec", "radial_velocity",
           "phot_g_mean_mag", "bp_rp")
FILTRO = "phot_g_mean_mag < 12 AND parallax_over_error > 5"
ZONE = 768
PASSO = 4 ** 9 * 2 ** 35
LIVELLI_G = (9.0, 10.5, 12.0)
PARALLASSE_GCNS_MAS = 10.0


def query(k: int, tabella: str = "gaiadr3.gaia_source") -> str:
    return (f"SELECT {', '.join(COLONNE)} FROM {tabella} WHERE source_id >= {k * PASSO} "
            f"AND source_id < {(k + 1) * PASSO} AND {FILTRO}")


def _zona(url: str, cartella: Path, k: int) -> int:
    f = cartella / f"zona_{k:03d}.csv"
    if f.exists():
        return 0
    corpo = urllib.parse.urlencode({"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
                                    "MAXREC": "2000000", "QUERY": query(k)}).encode()
    ultimo = None
    for tentativo in range(4):
        try:
            r = urllib.request.Request(url, data=corpo, headers={"User-Agent": "Planetarium/0.1"})
            testo = urllib.request.urlopen(r, timeout=600).read().decode("utf-8")
            if not testo.startswith("source_id"):
                raise IOError("risposta del servizio non valida")
            parziale = f.with_suffix(".part")
            parziale.write_text(testo, encoding="utf-8")
            parziale.replace(f)
            return len(testo)
        except Exception as e:
            ultimo = e
            time.sleep(5 * (tentativo + 1))
    raise IOError(f"zona {k}: {ultimo}")


def scarica(urls: list, cartella: Path, avanzamento=None) -> Path:
    """Scarica le 768 zone dal primo servizio che risponde; restituisce il csv unito."""
    cartella.mkdir(parents=True, exist_ok=True)
    errori = []
    for url in urls:
        try:
            fatte = 0
            with cf.ThreadPoolExecutor(4) as ex:
                for _ in cf.as_completed([ex.submit(_zona, url, cartella, k) for k in range(ZONE)]):
                    _.result()
                    fatte += 1
                    if avanzamento:
                        avanzamento(fatte, ZONE)
            break
        except Exception as e:
            errori.append(f"{url}: {e}")
    else:
        raise IOError("gaia_dr3: " + "; ".join(errori))
    unito = cartella / "gaia_dr3.csv"
    with open(unito, "w", encoding="utf-8") as uscita:
        for k in range(ZONE):
            righe = open(cartella / f"zona_{k:03d}.csv", encoding="utf-8").read().splitlines(True)
            uscita.writelines(righe if k == 0 else righe[1:])
    return unito


def _numero(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def converti(sorgente, destinazione, righe_minime=None):
    """Dal csv al file compatto: esclude il volume del GCNS e controlla il formato.

    Lettura a flusso in array compatti: il csv di circa due milioni di righe non si tiene in
    memoria come testo o come dizionari.
    """
    from array import array
    colonne = {c: array("q" if c == "source_id" else "d") for c in COLONNE}
    with open(sorgente, encoding="utf-8", newline="") as f:
        lettore = csv.reader(f)
        intestazione = next(lettore, None)
        if intestazione is None or intestazione[0] != "source_id" or any(c not in intestazione for c in COLONNE):
            raise IOError("gaia_dr3: file non valido")
        pos = [intestazione.index(c) for c in COLONNE]
        i_par = intestazione.index("parallax")
        for r in lettore:
            if not r:
                continue
            if _numero(r[i_par]) > PARALLASSE_GCNS_MAS:
                continue
            for c, k in zip(COLONNE, pos):
                if c == "source_id":
                    colonne[c].append(int(r[k]))
                else:
                    colonne[c].append(_numero(r[k]))
    n = len(colonne["source_id"])
    if n < (righe_minime or 10):
        raise IOError(f"gaia_dr3: {n} stelle, attese almeno {righe_minime or 10}")
    uscita = {"source_id": np.frombuffer(colonne["source_id"], dtype=np.int64)}
    for c in COLONNE[1:]:
        tipo = np.float64 if c in ("ra", "dec") else np.float32
        uscita[c] = np.frombuffer(colonne[c], dtype=np.float64).astype(tipo)
    np.savez_compressed(destinazione, **uscita)


# ---------- catalogo in memoria ----------
class Galassia:
    """Stelle Gaia DR3 oltre i 100 pc, ordinate per livello di dettaglio."""

    def __init__(self):
        from . import cataloghi, dati, temperatura
        z = np.load(dati.percorso("gaia_dr3_g12.npz"))
        g = z["phot_g_mean_mag"]
        ordine = np.argsort(g, kind="stable")
        self.z = {k: z[k][ordine] for k in z.files}
        d = 1000.0 / self.z["parallax"].astype(np.float64)
        self.dist_pc = d
        self.pos_pc = cataloghi._cartesiane(self.z["ra"], self.z["dec"], d)
        self.vel_pc_anno, self.senza_vr = cataloghi._velocita(
            self.z["ra"], self.z["dec"], d, self.z["pmra"].astype(float), self.z["pmdec"].astype(float),
            self.z["radial_velocity"].astype(float))
        self.mag_ass = self.z["phot_g_mean_mag"] - 5.0 * np.log10(d / 10.0)
        seq = cataloghi.sequenza_mamajek(dati.percorso("mamajek.txt")) if dati.disponibile("mamajek.txt") else None
        bp_rp = self.z["bp_rp"].astype(float)
        self.teff = np.interp(bp_rp, *seq["bp_rp"]) if seq else temperatura.teff_bp_rp(bp_rp)
        self.teff[~np.isfinite(bp_rp)] = np.nan
        self.confini = [0] + [int(np.searchsorted(self.z["phot_g_mean_mag"], x)) for x in LIVELLI_G]

    @property
    def n(self) -> int:
        return len(self.dist_pc)

    def livelli(self) -> list:
        return [{"livello": k, "g_max": LIVELLI_G[k], "inizio": self.confini[k], "fine": self.confini[k + 1],
                 "binario": f"/api/galassia_stelle_{k}.bin"} for k in range(len(LIVELLI_G))]

    def binario(self, livello: int) -> bytes:
        a, b = self.confini[livello], self.confini[livello + 1]
        m = np.column_stack([self.pos_pc[a:b], self.mag_ass[a:b], np.nan_to_num(self.teff[a:b], nan=0.0),
                             self.vel_pc_anno[a:b]]).astype(np.float32)
        return m.tobytes()

    def scheda(self, i: int) -> dict:
        if not 0 <= i < self.n:
            raise ValueError("stella_sconosciuta")
        z = self.z

        def f(x):
            x = float(x)
            return None if math.isnan(x) else x
        return {"indice": i, "fonte": "gaia_dr3", "gaia_dr3": str(int(z["source_id"][i])),
                "pos_pc": self.pos_pc[i].tolist(), "distanza_pc": float(self.dist_pc[i]),
                "parallasse_mas": f(z["parallax"][i]), "parallasse_errore_mas": f(z["parallax_error"][i]),
                "pmra_mas_anno": f(z["pmra"][i]), "pmdec_mas_anno": f(z["pmdec"][i]),
                "vr_km_s": f(z["radial_velocity"][i]), "magnitudine": f(z["phot_g_mean_mag"][i]),
                "magnitudine_assoluta": f(self.mag_ass[i]), "banda": "G", "bp_rp": f(z["bp_rp"][i]),
                "teff_k": f(self.teff[i]), "vel_pc_anno": self.vel_pc_anno[i].tolist(),
                "vr_misurata": not bool(self.senza_vr[i]), "moto": True, "nome": None}


_galassia = None
_blocco = threading.Lock()


def galassia() -> Galassia:
    global _galassia
    with _blocco:
        if _galassia is None:
            _galassia = Galassia()
        return _galassia


def azzera():
    global _galassia
    with _blocco:
        _galassia = None
