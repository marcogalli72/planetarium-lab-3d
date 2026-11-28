# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Satelliti principali dei pianeti giganti e di Plutone.

Dati fisici: JPL Solar System Dynamics, "Planetary Satellite Physical Parameters"
(https://ssd.jpl.nasa.gov/sats/phys_par/), soluzioni JUP365, SAT441, URA111, NEP097, PLU060.

Stati iniziali: DE440 fornisce solo il baricentro di ogni sistema planetario. Le posizioni
del pianeta e dei satelliti RELATIVE al baricentro del sistema si leggono dalle effemeridi
ufficiali dei satelliti del JPL (file SPK JUP365, SAT441, URA184, NEP098, PLU060), ridotte
a estratti con i soli corpi simulati e lo stesso intervallo di DE440s (dal 1849 al 2150):
circa 575 MB in tutto, inclusi nella copia di riferimento dei dati. Nessun collegamento
alla rete durante l'uso; il pannello delle fonti permette di riscaricarli dal JPL.
"""
import threading

import numpy as np
from jplephem.exceptions import OutOfRangeError
from jplephem.spk import SPK

from . import dati

FONTE = "JPL SSD Planetary Satellite Physical Parameters"

# id, nome Horizons, sistema (id del pianeta), GM km^3/s^2, raggio medio km, soluzione
SATELLITI = [
    ("io", "501", "giove", 5959.91547, 1821.49, "JUP365"),
    ("europa", "502", "giove", 3202.71210, 1560.80, "JUP365"),
    ("ganimede", "503", "giove", 9887.83275, 2631.20, "JUP365"),
    ("callisto", "504", "giove", 7179.28340, 2410.30, "JUP365"),
    ("mimas", "601", "saturno", 2.50349, 198.20, "SAT441"),
    ("encelado", "602", "saturno", 7.21037, 252.10, "SAT441"),
    ("teti", "603", "saturno", 41.21353, 531.10, "SAT441"),
    ("dione", "604", "saturno", 73.11607, 561.40, "SAT441"),
    ("rea", "605", "saturno", 153.94175, 763.50, "SAT441"),
    ("titano", "606", "saturno", 8978.13710, 2574.76, "SAT441"),
    ("giapeto", "608", "saturno", 120.51511, 734.30, "SAT441"),
    ("miranda", "705", "urano", 4.3, 235.8, "URA184"),
    ("ariel", "701", "urano", 83.5, 578.9, "URA184"),
    ("umbriel", "702", "urano", 85.1, 584.7, "URA184"),
    ("titania", "703", "urano", 226.9, 788.9, "URA184"),
    ("oberon", "704", "urano", 205.3, 761.4, "URA184"),
    ("tritone", "801", "nettuno", 1428.49546, 1352.60, "NEP098"),
    ("caronte", "901", "plutone", 106.1, 606.0, "PLU060"),
]

# codice Horizons del centro del pianeta e del baricentro del suo sistema
SISTEMI = {
    "giove": ("599", "5"), "saturno": ("699", "6"), "urano": ("799", "7"),
    "nettuno": ("899", "8"), "plutone": ("999", "9"),
}

COLORI = {"giove": "#d8c9a8", "saturno": "#d9d2c2", "urano": "#b9c4c8", "nettuno": "#c9b8b0", "plutone": "#a9a39c"}


def voci_catalogo():
    """Voci da aggiungere al catalogo dei corpi (stesso formato di corpi.CORPI)."""
    uscita = []
    for sid, codice, padre, gm, raggio, soluzione in SATELLITI:
        uscita.append(dict(
            id=sid, efem=None, horizons=codice, baricentro=False, padre=padre, tipo="satellite",
            solo_simulazione=True, gm=gm, gm_sistema=None, fonte_gm="jpl_sat_fis",
            r_eq=raggio, r_pol=raggio, r_medio=raggio, fonte_r="jpl_sat_fis",
            rot_h=None, colore=COLORI[padre], soluzione=soluzione,
        ))
    return uscita


# file SPK per sistema planetario (dati.FILE_RICHIESTI) e codice NAIF del baricentro del sistema
FILE_SISTEMA = {"giove": "satelliti_giove.bsp", "saturno": "satelliti_saturno.bsp", "urano": "satelliti_urano.bsp",
                "nettuno": "satelliti_nettuno.bsp", "plutone": "satelliti_plutone.bsp"}
_kernel = {}
_blocco = threading.Lock()


def disponibili() -> bool:
    return all(dati.disponibile(f) for f in FILE_SISTEMA.values())


def azzera():
    """Chiude i file aperti: dopo un nuovo scaricamento si rileggono."""
    with _blocco:
        for k in _kernel.values():
            k.close()
        _kernel.clear()


def _segmenti(sistema: str) -> dict:
    with _blocco:
        if sistema not in _kernel:
            _kernel[sistema] = SPK.open(str(dati.percorso(FILE_SISTEMA[sistema])))
        k = _kernel[sistema]
    per_corpo = {}
    for s in k.segments:
        per_corpo.setdefault(s.target, []).append(s)
    return per_corpo


def _vettore(segmenti: list, jd_tdb: float):
    """Posizione (km) e velocita' (km/s) dal segmento che copre jd_tdb. Un corpo puo' avere piu'
    segmenti, ciascuno valido per una parte degli anni: si prova il seguente se uno non copre la data."""
    for s in segmenti:
        if not s.start_jd <= jd_tdb <= s.end_jd:
            continue
        try:
            if s.data_type == 3:              # Chebyshev di posizione e velocita' (km, km/s)
                v = np.asarray(s.compute(jd_tdb), dtype=float)
                return v[:3].tolist(), v[3:6].tolist()
            p, v = s.compute_and_differentiate(jd_tdb)   # km e km al giorno
            return np.asarray(p, dtype=float).tolist(), (np.asarray(v, dtype=float) / 86400.0).tolist()
        except OutOfRangeError:
            continue
    raise ValueError("data_fuori_intervallo")


def stati_relativi(jd_tdb: float) -> dict:
    """Posizione e velocita' (ICRF, km e km/s) del centro di ogni pianeta e di ogni
    satellite rispetto al baricentro del proprio sistema, all'istante jd_tdb, dagli
    estratti SPK del JPL nella cartella dei dati (nessun collegamento alla rete)."""
    if not disponibili():
        raise ValueError("satelliti_non_disponibili")
    stati = {}
    for pianeta, (centro, _) in SISTEMI.items():
        seg = _segmenti(pianeta)
        stati[pianeta] = dict(zip(("pos_km", "vel_km_s"), _vettore(seg[int(centro)], jd_tdb)))
        for sid, codice, padre, *_ in SATELLITI:
            if padre == pianeta:
                stati[sid] = dict(zip(("pos_km", "vel_km_s"), _vettore(seg[int(codice)], jd_tdb)))
    stati["_fonte"] = "JPL, effemeridi dei satelliti " + ", ".join(sorted({s[5] for s in SATELLITI}))
    return stati


def scarica_estratto(url: str, bersagli, dest):
    """Estratto di un file SPK del JPL: solo i corpi indicati e l'intervallo di DE440s.
    Si leggono dal server solo le parti necessarie (richieste HTTP parziali)."""
    from jplephem.daf import DAF
    from jplephem.excerpter import RemoteFile, write_excerpt
    inizio, fine = dati.INTERVALLO_SPK_JD
    with RemoteFile(url) as f:
        spk = SPK(DAF(f))
        voluti = {int(b) for b in bersagli}
        sommari = [x for x, s in zip(spk.daf.summaries(), spk.segments) if s.target in voluti]
        with open(dest, "w+b") as uscita:
            write_excerpt(spk, uscita, inizio, fine, sommari)


def gm_satelliti_di(pianeta: str) -> float:
    return sum(s[3] for s in SATELLITI if s[2] == pianeta)


def centro_di_massa_relativo(stati: dict, pianeta: str, gm_pianeta: float):
    """Controllo di coerenza: baricentro (pesato con GM) di pianeta e satelliti inclusi,
    che deve essere vicino a zero (i satelliti minori esclusi lo spostano di poco)."""
    totale = gm_pianeta * np.array(stati[pianeta]["pos_km"])
    gm_tot = gm_pianeta
    for sid, _, padre, gm, *_ in SATELLITI:
        if padre == pianeta:
            totale += gm * np.array(stati[sid]["pos_km"])
            gm_tot += gm
    return totale / gm_tot
