# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Esperimento: l'incontro ravvicinato di Apophis con la Terra il 13 aprile 2029.

Stesso motore della simulazione dal vivo (simulazione.py): REBOUND con IAS15, Sole, pianeti e
Luna da JPL DE440, relativita' generale di tutti i corpi (gr_full di REBOUNDx), schiacciamento
J2 e J4 di Terra, Sole e pianeti. Apophis e' una particella di prova senza massa, con lo stato
iniziale completo di JPL Horizons (soluzione orbitale JPL 220, la stessa delle tabelle di
asteroidi e comete): gli elementi delle tabelle sono arrotondati a sette cifre, e su tre anni
l'arrotondamento sposterebbe Apophis di centinaia di km lungo l'orbita.
Non inclusa: l'accelerazione non gravitazionale (effetto Yarkovsky) stimata dal JPL.

Esperimento: una spinta lungo la direzione del moto (in mm/s), data all'epoca dello stato
iniziale, come quella che la missione DART della NASA ha dato nel 2022 a Dimorphos; si misura
come cambiano la distanza minima e l'istante del passaggio.
"""
import math
import threading

import numpy as np

UA_KM = 149597870.7
R_TERRA_KM = 6378.1366            # raggio equatoriale IAU (corpi.py usa lo stesso valore)

APOPHIS = {
    "nome": "99942 Apophis (2004 MN4)",
    "indice_numero": 99942,
    # baricentro del Sistema Solare, ICRF, km e km/s; JPL Horizons, interrogato il 25/11/2026
    "jd_tdb": 2461200.5,
    "pos_km": [-1.385216178173239e8, 8.357976030343866e7, 2.754641700918062e7],
    "vel_km_s": [-1.408055070890603e1, -1.987681421751316e1, -7.740867137390653e0],
    "fonte_stato": "JPL Horizons, vettori baricentrici ICRF al 2026-06-09 TDB, soluzione JPL 220",
}
# riferimento pubblicato (fissato prima del calcolo): JPL SBDB Close Approach Data API,
# soluzione 220, interrogata il 25/11/2026
RIFERIMENTO = {
    "jd_tdb": 2462240.407091969,
    "data_tdb": "2029-04-13 21:46",
    "distanza_ua": 0.000254090910419299,
    "distanza_ua_min": 0.000254068999976389,
    "distanza_ua_max": 0.000254112821017663,
    "v_rel_km_s": 7.42253895678452,
    "fonte": "NASA/JPL SBDB Close Approach Data API (ssd-api.jpl.nasa.gov/cad.api), soluzione 220",
}
SOGLIA_RELATIVA = 0.01             # verifica: distanza minima entro l'1% del valore del JPL
FINESTRA_GIORNI = 3.0              # traiettoria conservata intorno al passaggio, prima e dopo
PASSO_MINUTI = 5.0
SPINTA_MAX_MM_S = 100.0
DART_MM_S = 2.70                   # Cheng e colleghi 2023, Nature 616, 457: variazione della
                                   # velocita' orbitale di Dimorphos lungo il moto (2,70 ± 0,10)

_cache = {}
_blocco = threading.Lock()


def _simula(spinta_mm_s: float) -> dict:
    from . import effemeridi
    from .simulazione import GM_CONV, VEL_CONV, Simulazione
    sim = Simulazione(APOPHIS["jd_tdb"], False, {"relativita": "completa", "schiacciamento": True, "maree": False})
    r = sim.sim
    pos = np.array(APOPHIS["pos_km"])
    vel = np.array(APOPHIS["vel_km_s"])
    if spinta_mm_s:
        # direzione del moto rispetto al Sole
        sole = r.particles["sole"]
        v_rel = vel - np.array(sole.vxyz) * VEL_CONV
        vel = vel + v_rel / np.linalg.norm(v_rel) * spinta_mm_s * 1e-6
    r.add(m=0.0, r=0.0, x=pos[0] / UA_KM, y=pos[1] / UA_KM, z=pos[2] / UA_KM,
          vx=vel[0] / VEL_CONV, vy=vel[1] / VEL_CONV, vz=vel[2] / VEL_CONV)
    r.particles[-1].name = "apophis"
    terra = r.particles["terra"]
    ap = r.particles["apophis"]
    jd_c = RIFERIMENTO["jd_tdb"]
    sim.avanza(jd_c - FINESTRA_GIORNI - sim.jd_tdb)
    M = effemeridi.ICRF_A_ECLITTICA
    passo = PASSO_MINUTI / 1440.0
    n = int(round(2 * FINESTRA_GIORNI / passo)) + 1
    tempi = np.empty(n)
    geo = np.empty((n, 3))
    for k in range(n):
        if k:
            sim.avanza(passo)
        tempi[k] = sim.jd_tdb
        geo[k] = M @ ((np.array(ap.xyz) - np.array(terra.xyz)) * UA_KM)
    d = np.linalg.norm(geo, axis=1)
    k = int(np.argmin(d))
    # minimo fra i campioni: parabola per i tre punti intorno (distanza quadratica nel tempo)
    if 0 < k < n - 1:
        y0, y1, y2 = d[k - 1] ** 2, d[k] ** 2, d[k + 1] ** 2
        den = y0 - 2 * y1 + y2
        s = 0.5 * (y0 - y2) / den if den > 0 else 0.0
        d2 = y1 - 0.25 * (y0 - y2) * s
        t_min = tempi[k] + s * passo
        d_min = math.sqrt(max(d2, 0.0))
    else:
        t_min, d_min = tempi[k], d[k]
    v = np.gradient(geo, (tempi - tempi[0]) * 86400.0, axis=0)
    return {
        "spinta_mm_s": spinta_mm_s,
        "distanza_min_km": d_min,
        "distanza_min_ua": d_min / UA_KM,
        "jd_tdb_min": t_min,
        "data_utc_min": effemeridi.jd_a_iso(t_min),
        "v_rel_km_s": float(np.linalg.norm(v[k])),
        "impatto": d_min < R_TERRA_KM,
        "quota_km": d_min - R_TERRA_KM,
        "traiettoria": {"jd_tdb_inizio": float(tempi[0]), "passo_giorni": passo,
                        "geocentrica_km": geo.round(1).tolist()},
        "errore_energia": sim.errore_energia(),
    }


def incontro(spinta_mm_s: float = 0.0) -> dict:
    """Passaggio di Apophis vicino alla Terra, con una spinta facoltativa (mm/s, lungo il moto)."""
    s = float(spinta_mm_s)
    if not math.isfinite(s) or abs(s) > SPINTA_MAX_MM_S:
        raise ValueError("spinta_non_valida")
    s = round(s, 3)
    with _blocco:
        if s not in _cache:
            _cache[s] = _simula(s)
        risultato = _cache[s]
        base = _cache.get(0.0) or _simula(0.0)
        _cache[0.0] = base
    return {
        "tipo": "apophis",
        "corpo": APOPHIS["nome"],
        "indice_numero": APOPHIS["indice_numero"],
        "risultato": risultato,
        "senza_spinta": {k: base[k] for k in ("distanza_min_km", "jd_tdb_min", "data_utc_min", "v_rel_km_s")},
        "riferimento": RIFERIMENTO,
        "fonte_stato": APOPHIS["fonte_stato"],
        "jd_tdb_spinta": APOPHIS["jd_tdb"],
        "dart_mm_s": DART_MM_S,
        "spinta_max_mm_s": SPINTA_MAX_MM_S,
        "r_terra_km": R_TERRA_KM,
        "metodo": "REBOUND IAS15, DE440, gr_full, J2 e J4; senza effetto Yarkovsky",
    }


def verifica() -> dict:
    """Distanza minima senza spinta contro il JPL; soglia 1%, fissata prima del calcolo."""
    r = incontro(0.0)["risultato"]
    rif = RIFERIMENTO
    scarto = r["distanza_min_ua"] / rif["distanza_ua"] - 1
    return {"nome": "apophis_jpl", "fonte": rif["fonte"], "soglia_relativa": SOGLIA_RELATIVA,
            "planetarium_km": r["distanza_min_km"], "jpl_km": rif["distanza_ua"] * UA_KM,
            "scarto_relativo": float(scarto), "scarto_tempo_secondi": float((r["jd_tdb_min"] - rif["jd_tdb"]) * 86400),
            "data_utc": r["data_utc_min"], "data_jpl_tdb": rif["data_tdb"],
            "v_rel_km_s": r["v_rel_km_s"], "v_rel_jpl_km_s": rif["v_rel_km_s"],
            "superata": abs(scarto) <= SOGLIA_RELATIVA}
