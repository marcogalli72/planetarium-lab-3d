# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Posizioni e velocita' dei corpi dalle effemeridi JPL DE440, tramite Skyfield.

Sistema di riferimento restituito: eclittica media J2000, origine nel baricentro del
Sistema Solare, unita' km e km/s. La rotazione da ICRF usa l'obliquita'
eps0 = 84381,448 secondi d'arco, la stessa del sistema ECLIPJ2000 di JPL (Horizons,
SPICE), cosi' le coordinate sono confrontabili direttamente con quelle di JPL.
"""
import math
from datetime import datetime, timezone

import numpy as np
from skyfield.api import Loader

from . import corpi, dati, poli

EPS0 = math.radians(84381.448 / 3600.0)
_C, _S = math.cos(EPS0), math.sin(EPS0)
# Matrice da equatoriale ICRF a eclittica J2000 (rotazione attorno all'asse x)
ICRF_A_ECLITTICA = np.array([[1.0, 0.0, 0.0], [0.0, _C, _S], [0.0, -_S, _C]])

SISTEMA = "eclittica media J2000, baricentro del Sistema Solare, km"

_ts = None
_eph = None


def carica():
    """Apre il file DE440 dopo lo scaricamento."""
    global _ts, _eph
    p = dati.percorso("de440s.bsp")
    carica_da = Loader(str(p.parent), verbose=False)
    _ts = carica_da.timescale(builtin=True)
    _eph = carica_da(p.name)


def pronto() -> bool:
    return _eph is not None


def intervallo():
    """Primo e ultimo istante coperti dal file (giorno giuliano TDB)."""
    segmenti = _eph.spk.segments
    inizio = max(s.start_jd for s in segmenti)
    fine = min(s.end_jd for s in segmenti)
    return inizio, fine


JD_ANNO_1, JD_ANNO_9999 = 1721425.5, 5373484.5


def jd_a_iso(jd_tdb: float) -> str | None:
    """Data UTC in formato ISO, oppure None fuori dagli anni da 1 a 9999 del calendario."""
    if not JD_ANNO_1 <= jd_tdb <= JD_ANNO_9999:
        return None
    return _ts.tdb_jd(jd_tdb).utc_iso()


def anno(jd_tdb: float) -> float:
    """Anno giuliano (TDB) con decimali: 2000,0 al J2000."""
    return 2000.0 + (jd_tdb - 2451545.0) / 365.25


def tempo(data_utc: str | None):
    """Converte una data ISO in UTC (o None per 'adesso') in un tempo Skyfield."""
    if not data_utc:
        return _ts.from_datetime(datetime.now(timezone.utc))
    d = datetime.fromisoformat(data_utc.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return _ts.from_datetime(d)


def _a_eclittica(v):
    return ICRF_A_ECLITTICA @ np.asarray(v)


def stato(data_utc: str | None) -> dict:
    t = tempo(data_utc)
    inizio, fine = intervallo()
    if not (inizio <= t.tdb <= fine):
        raise ValueError("data_fuori_intervallo")
    uscita = []
    for c in corpi.CORPI:
        pos = _eph[c["efem"]].at(t)
        r = _a_eclittica(pos.position.km)
        v = _a_eclittica(pos.velocity.km_per_s)
        X, Y, Z = (_a_eclittica(a).tolist() for a in poli.assi(c["id"], t.tdb))
        uscita.append({"id": c["id"], "pos_km": r.tolist(), "vel_km_s": v.tolist(),
                       "polo_versore": Z, "assi": {"x": X, "y": Y, "z": Z},
                       "meridiano_gradi": poli.meridiano(c["id"], t.tdb)})
    # elementi osculanti rispetto al padre (Sole e Luna-Terra: piano dell'eclittica)
    from . import orbite
    per_id = {s["id"]: s for s in uscita}
    for s in uscita:
        c = corpi.PER_ID[s["id"]]
        if c["padre"]:
            p, cp = per_id[c["padre"]], corpi.PER_ID[c["padre"]]
            gm = (c["gm_sistema"] or c["gm"]) + cp["gm"]
            el = orbite.elementi(np.subtract(s["pos_km"], p["pos_km"]), np.subtract(s["vel_km_s"], p["vel_km_s"]), gm)
            s["orbita"] = orbite.descrizione(el, "eclittica")
    return {
        "data_utc": t.utc_iso(),
        "jd_tdb": t.tdb,
        "sistema": SISTEMA,
        "corpi": uscita,
    }


def orbite(data_utc: str | None, punti: int = 360) -> dict:
    """Traiettoria effettiva di ciascun corpo attorno al padre su un periodo orbitale.

    Non e' un'ellisse ideale: e' il percorso calcolato da DE440, con tutte le
    perturbazioni. Le coordinate sono relative al padre (eclittica J2000, km).
    """
    t0 = tempo(data_utc)
    inizio, fine = intervallo()
    uscita = []
    for c in corpi.CORPI:
        if not c["padre"]:
            continue  # il Sole non ha orbita da disegnare
        periodo = c["periodo_orb_g"]
        a = t0.tdb - periodo / 2
        a = max(inizio, min(a, fine - periodo))
        b = min(fine, a + periodo)
        jd = np.linspace(a, b, punti)
        tt = _ts.tdb_jd(jd)
        padre = corpi.PER_ID[c["padre"]]
        rel = _eph[c["efem"]].at(tt).position.km - _eph[padre["efem"]].at(tt).position.km
        rel = (ICRF_A_ECLITTICA @ rel).T
        uscita.append({
            "id": c["id"],
            "padre": c["padre"],
            "jd_inizio": float(a),
            "jd_fine": float(b),
            "completa": bool((b - a) >= periodo * 0.999),
            "punti_km": rel.round(1).tolist(),
        })
    return {"sistema": "eclittica media J2000, relativa al padre, km", "orbite": uscita}


def vettore_icrf(id_bersaglio: str, id_centro: str, jd_tdb: float):
    """Vettore geometrico bersaglio meno centro, ICRF, km (per le verifiche)."""
    t = _ts.tdb_jd(jd_tdb)
    b = _eph[corpi.PER_ID[id_bersaglio]["efem"]].at(t)
    c = _eph[corpi.PER_ID[id_centro]["efem"]].at(t)
    return (b.position.km - c.position.km), (b.velocity.km_per_s - c.velocity.km_per_s)


def punto_sub_osservatore(id_corpo: str, jd_tdb: float, id_osservatore: str = "terra"):
    """Longitudine est e latitudine planetocentrica (gradi) del punto del corpo che si
    trova al centro del disco visto dall'osservatore, con correzione per il tempo-luce."""
    c_km_s = 299792.458
    t = _ts.tdb_jd(jd_tdb)
    oss = _eph[corpi.PER_ID[id_osservatore]["efem"]].at(t).position.km
    tempo_luce = 0.0
    for _ in range(4):
        tb = _ts.tdb_jd(jd_tdb - tempo_luce / 86400.0)
        bers = _eph[corpi.PER_ID[id_corpo]["efem"]].at(tb).position.km
        tempo_luce = float(np.linalg.norm(bers - oss)) / c_km_s
    X, Y, Z = (np.array(a) for a in poli.assi(id_corpo, jd_tdb - tempo_luce / 86400.0))
    v = oss - bers
    lon = math.degrees(math.atan2(v @ Y, v @ X)) % 360.0
    lat = math.degrees(math.asin(float(v @ Z) / float(np.linalg.norm(v))))
    return lon, lat
