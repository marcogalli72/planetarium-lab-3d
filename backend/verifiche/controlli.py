# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Verifiche del motore contro riferimenti esterni, richiamabili dall'interfaccia."""
import json
import math
from pathlib import Path

import numpy as np

from backend.motore import corpi, effemeridi, poli

RIFERIMENTI = json.loads((Path(__file__).parent / "riferimenti.json").read_text(encoding="utf-8"))


def terra_marte_horizons() -> dict:
    """Distanza e vettore Terra-Marte: motore (DE440) contro JPL Horizons."""
    rif = RIFERIMENTI["horizons_terra_marte"]
    righe = []
    for v in rif["valori"]:
        pos, vel = effemeridi.vettore_icrf("marte", "terra", v["jd_tdb"])
        p_ref = np.array(v["pos_km"])
        v_ref = np.array(v["vel_km_s"])
        righe.append({
            "data_tdb": v["data_tdb"],
            "distanza_horizons_km": float(np.linalg.norm(p_ref)),
            "distanza_motore_km": float(np.linalg.norm(pos)),
            "differenza_vettore_km": float(np.linalg.norm(pos - p_ref)),
            "differenza_velocita_m_s": float(np.linalg.norm(vel - v_ref) * 1000),
        })
    peggiore = max(r["differenza_vettore_km"] for r in righe)
    # Soglia: 10 km su distanze di centinaia di milioni di km (meno di 1 parte su 10^7).
    # Le differenze attese sono dell'ordine dei metri (DE440 contro DE441 e baricentro
    # del sistema di Marte contro centro del pianeta).
    return {
        "nome": "terra_marte_horizons",
        "fonte": rif["fonte"],
        "nota": rif["nota"],
        "soglia_km": 10.0,
        "superata": peggiore < 10.0,
        "righe": righe,
    }


def _obliquita(c: dict, jd_tdb: float) -> float:
    """Angolo fra l'asse di rotazione (regola della mano destra) e la normale all'orbita."""
    pos, vel = effemeridi.vettore_icrf(c["id"], c["padre"], jd_tdb)
    normale = np.cross(pos, vel)
    normale /= np.linalg.norm(normale)
    spin = np.array(poli.versore(c["id"], jd_tdb))
    if c["rot_h"] < 0:  # rotazione retrograda: lo spin punta verso il polo sud IAU
        spin = -spin
    return math.degrees(math.acos(max(-1.0, min(1.0, float(normale @ spin)))))


def obliquita_nasa() -> dict:
    """Obliquita' calcolata da poli IAU e orbite DE440, contro NASA Fact Sheet."""
    rif = RIFERIMENTI["obliquita_nasa"]
    jd = 2451545.0
    righe = []
    for id_corpo, valore in rif["valori"].items():
        calcolata = _obliquita(corpi.PER_ID[id_corpo], jd)
        righe.append({
            "corpo": id_corpo,
            "nasa_gradi": valore,
            "motore_gradi": calcolata,
            "differenza_gradi": calcolata - valore,
        })
    return {
        "nome": "obliquita_nasa",
        "fonte": rif["fonte"],
        "nota": ("Calcolata al J2000 dal polo IAU 2015 e dalla normale istantanea dell'orbita DE440. "
                 "Per la Luna l'orbita istantanea oscilla di alcuni decimi di grado per l'attrazione "
                 "del Sole, da cui lo scarto maggiore."),
        "soglia_gradi": rif["tolleranza_gradi"],
        "superata": all(abs(r["differenza_gradi"]) < rif["tolleranza_gradi"] for r in righe),
        "righe": righe,
    }


def _angolo_arcsec(a, b) -> float:
    """Angolo fra due vettori, stabile anche per angoli piccolissimi."""
    return math.degrees(math.atan2(np.linalg.norm(np.cross(a, b)), float(a @ b))) * 3600


def _cache(nome: str, calcola):
    """Le verifiche lunghe si calcolano una volta per versione della fisica e si conservano."""
    from backend.motore import dati, fisica
    cartella = dati.CARTELLA_DATI / "verifiche"
    cartella.mkdir(parents=True, exist_ok=True)
    f = cartella / f"{nome}.json"
    if f.exists():
        salvata = json.loads(f.read_text(encoding="utf-8"))
        if salvata.get("versione_fisica") == fisica.VERSIONE:
            return salvata
    risultato = calcola()
    risultato["versione_fisica"] = fisica.VERSIONE
    f.write_text(json.dumps(risultato), encoding="utf-8")
    return risultato


def _cento_anni(effetti: dict) -> dict:
    from backend.motore.simulazione import Simulazione, _vettori_de440
    jd0, giorni = 2451545.0, 36525.0
    sim = Simulazione(jd0, False, effetti)
    sim.avanza(giorni)
    P = sim.posizioni_icrf_km()
    jd = sim.jd_tdb
    righe = {}
    for c in corpi.CORPI:
        if c["id"] == "sole":
            continue
        rif = "terra" if c["id"] == "luna" else "sole"
        de, _ = _vettori_de440(c["id"], jd)
        de_rif, _ = _vettori_de440(rif, jd)
        righe[c["id"]] = {"riferimento": rif, "errore_km": float(np.linalg.norm(P[c["id"]] - de)),
                          "angolo_arcsec": _angolo_arcsec(P[c["id"]] - P[rif], de - de_rif)}
    return {"righe": righe, "errore_energia": sim.errore_energia(), "secondi_calcolo": sim.secondi_calcolo,
            "effetti": sim.effetti}


def cento_anni_de440() -> dict:
    """Simulazione di 100 anni dal J2000 contro DE440, prima con la sola gravita' newtoniana
    e poi con la fisica completa del motore (relativita' EIH, J2 e J4, maree).

    Soglie per la fisica completa: 0,1 secondi d'arco per i pianeti visti dal Sole,
    5 secondi d'arco per la Luna vista dalla Terra (DE440 modella anche la figura e le
    librazioni della Luna e le maree con piu' termini). Mancano ancora gli asteroidi.
    """
    def calcola():
        return {"newton": _cento_anni({"relativita": "nessuna", "schiacciamento": False, "maree": False}),
                "completa": _cento_anni({})}
    r = _cache("cento_anni_de440", calcola)
    soglie = {"pianeti": 0.1, "luna": 5.0}
    righe = []
    for id_corpo, n in r["newton"]["righe"].items():
        c = r["completa"]["righe"][id_corpo]
        soglia = soglie["luna"] if id_corpo == "luna" else soglie["pianeti"]
        righe.append({"corpo": id_corpo, "riferimento": n["riferimento"],
                      "newton_arcsec": n["angolo_arcsec"], "completa_arcsec": c["angolo_arcsec"],
                      "completa_km": c["errore_km"], "soglia_arcsec": soglia,
                      "superata": c["angolo_arcsec"] < soglia})
    return {
        "nome": "cento_anni_de440",
        "soglie_arcsec": soglie,
        "superata": all(x["superata"] for x in righe),
        "secondi_newton": r["newton"]["secondi_calcolo"],
        "secondi_completa": r["completa"]["secondi_calcolo"],
        "errore_energia": r["completa"]["errore_energia"],
        "righe": righe,
    }


def _perielio_mercurio(effetti: dict, solo_sole: bool = False) -> float:
    """Ritmo di avanzamento del perielio di Mercurio (secondi d'arco per secolo, eclittica
    J2000 fissa): retta dei minimi quadrati sulla longitudine del perielio osculante,
    campionata ogni 5 giorni per un secolo."""
    import rebound
    from backend.motore.simulazione import Simulazione, UA_KM, VEL_CONV, GM_CONV
    s = Simulazione(2451545.0, False, effetti)
    if solo_sole:  # problema dei due corpi: tolti tutti tranne Sole e Mercurio
        for sid in reversed(s.ids):
            if sid not in ("sole", "mercurio"):
                s.sim.remove(sid)
    M = effemeridi.ICRF_A_ECLITTICA
    tempi, longitudini = [], []
    sole, merc = s.sim.particles["sole"], s.sim.particles["mercurio"]
    for k in range(0, 36525 // 5 + 1):
        s.avanza(5.0 if k else 0.0)
        r = M @ (np.array(merc.xyz) - np.array(sole.xyz))
        v = M @ (np.array(merc.vxyz) - np.array(sole.vxyz))
        gm = sole.m + merc.m
        h = np.cross(r, v)
        ev = np.cross(v, h) / gm - r / np.linalg.norm(r)
        tempi.append(s.sim.t)
        longitudini.append(math.atan2(ev[1], ev[0]))
    lon = np.unwrap(np.array(longitudini))
    pendenza = np.polyfit(np.array(tempi), lon, 1)[0]
    return math.degrees(pendenza * 36525.0) * 3600


def mercurio_relativita() -> dict:
    """Avanzamento relativistico del perielio di Mercurio.

    Atteso (Einstein 1915): 6 pi GM / (c^2 a (1 - e^2)) per orbita, circa 42,98 secondi
    d'arco per secolo. Misurato tre volte: Sole e Mercurio soli con la relativita'; Sistema
    Solare completo senza e con la relativita' (la differenza isola il contributo
    relativistico dalla parte dovuta agli altri pianeti).
    """
    from backend.motore import fisica
    from backend.motore.simulazione import UA_KM

    def calcola():
        newton = {"relativita": "nessuna", "schiacciamento": False, "maree": False}
        gr = {"relativita": "completa", "schiacciamento": False, "maree": False}
        return {"due_corpi": _perielio_mercurio({"relativita": "sole", "schiacciamento": False, "maree": False}, True),
                "newton": _perielio_mercurio(newton),
                "relativita": _perielio_mercurio(gr)}
    r = _cache("mercurio_relativita", calcola)
    gm = corpi.PER_ID["sole"]["gm"]
    a_km, e, periodo_g = 0.38709893 * UA_KM, 0.20563069, 87.9691
    atteso = math.degrees(6 * math.pi * gm / (fisica.C_KM_S ** 2 * a_km * (1 - e * e)) * 36525.0 / periodo_g) * 3600
    relativistico = r["relativita"] - r["newton"]
    tolleranza = 0.01
    return {
        "nome": "mercurio_relativita",
        "atteso_arcsec": atteso,
        "due_corpi_arcsec": r["due_corpi"],
        "newton_arcsec": r["newton"],
        "completo_arcsec": r["relativita"],
        "relativistico_arcsec": relativistico,
        "tolleranza_relativa": tolleranza,
        "superata": abs(relativistico / atteso - 1) < tolleranza and abs(r["due_corpi"] / atteso - 1) < tolleranza,
    }


def orientamento_horizons() -> dict:
    """Rotazione dei corpi (polo e meridiano zero IAU): punto sub-osservatore contro Horizons.

    Horizons usa per la Luna la longitudine est e la latitudine planetocentrica; per Marte
    la longitudine ovest e la latitudine planetografica (normale all'ellissoide). Il motore
    converte nella stessa convenzione prima del confronto.
    """
    rif = RIFERIMENTI["horizons_sub_osservatore"]
    righe = []
    for v in rif["valori"]:
        c = corpi.PER_ID[v["corpo"]]
        lon, lat = effemeridi.punto_sub_osservatore(v["corpo"], v["jd_tdb"])
        if v["convenzione"] == "ovest_grafica":
            lon = (360.0 - lon) % 360.0
            schiacciato = (c["r_pol"] / c["r_eq"]) ** 2
            lat = math.degrees(math.atan(math.tan(math.radians(lat)) / schiacciato))
        d_lon = (lon - v["lon"] + 180.0) % 360.0 - 180.0
        righe.append({
            "corpo": v["corpo"], "convenzione": v["convenzione"],
            "lon_horizons": v["lon"], "lon_motore": lon, "differenza_lon": d_lon,
            "lat_horizons": v["lat"], "lat_motore": lat, "differenza_lat": lat - v["lat"],
        })
    toll = rif["tolleranza_gradi"]
    return {
        "nome": "orientamento_horizons",
        "fonte": rif["fonte"],
        "soglia_gradi": toll,
        "superata": all(abs(r["differenza_lon"]) < toll and abs(r["differenza_lat"]) < toll for r in righe),
        "righe": righe,
    }


# ---------- Tappa 3: evoluzione del Sole ----------
# Soglie fissate prima di confrontare i risultati.
SOLE_OGGI = {
    "fonte": "IAU 2015 Resolution B3 (Prša et al. 2016)",
    "luminosita_w": 3.828e26, "raggio_km": 695700.0, "teff_k": 5772.0,
    "tolleranza_relativa": 0.05,
}
# Schroder e Smith 2008, MNRAS 386, 155, tabella 1 e sezione 2: eta' contate dalla sequenza
# principale di eta' zero (ZAMS); Sole di oggi a 4,58 miliardi di anni.
SCHRODER_SMITH = {
    "fonte": "Schröder & Smith 2008, MNRAS 386, 155 (tab. 1)",
    "punta_rgb": {"eta_dalla_zams_anni": 12.167e9, "luminosita": 2730.0, "raggio": 256.0,
                  "teff_k": 2602.0, "massa": 0.668},
    "fine_sp_dalla_zams_anni": 10.00e9,
    "terra_inglobata": True,
    "tolleranza_eta": 0.05,
    "tolleranza_luminosita": 0.20,
}


def sole_oggi_mist() -> dict:
    """Il Sole della traccia MIST calibrata a 4,567 miliardi di anni contro i valori nominali IAU.
    La luminosita' fissa la massa della traccia (calibrazione): si controllano raggio e temperatura."""
    from backend.motore import evoluzione
    rif = SOLE_OGGI
    s = evoluzione.Stella(1.0)
    v = s.valori(evoluzione.ETA_SOLE_OGGI_ANNI)
    righe = [
        {"grandezza": "luminosita", "riferimento": 1.0, "motore": v["luminosita"]},
        {"grandezza": "raggio", "riferimento": 1.0, "motore": v["raggio"]},
        {"grandezza": "teff", "riferimento": rif["teff_k"], "motore": v["teff"]},
        {"grandezza": "massa", "riferimento": 1.0, "motore": v["massa"]},
    ]
    righe[0]["calibrata"] = True
    for r in righe:
        r["scarto_relativo"] = r["motore"] / r["riferimento"] - 1
    controllate = [r for r in righe if r["grandezza"] in ("raggio", "teff")]
    return {
        "nome": "sole_oggi_mist", "fonte": rif["fonte"], "modello": evoluzione.modello(),
        "eta_anni": evoluzione.ETA_SOLE_OGGI_ANNI,
        "massa_traccia": evoluzione.massa_traccia_sole(),
        "tolleranza_relativa": rif["tolleranza_relativa"],
        "superata": all(abs(r["scarto_relativo"]) <= rif["tolleranza_relativa"] for r in controllate),
        "righe": righe,
    }


def gigante_rossa_schroder_smith() -> dict:
    """Punta del ramo delle giganti rosse e destino della Terra: MIST e motore secolare
    contro il modello di Schroder e Smith (2008)."""
    import numpy as np
    from backend.motore import evoluzione
    rif = SCHRODER_SMITH
    s = evoluzione.Stella(1.0)
    t = s.t
    rgb = np.where(t["phase"] == 2)[0]
    k = int(rgb[np.argmax(t["log_L"][rgb])])
    eta_punta = float(t["star_age"][k])
    punta = {
        "eta_dalla_zams_anni": eta_punta - s.eta_zams,
        "luminosita": float(10 ** t["log_L"][k]), "raggio": float(10 ** t["log_R"][k]),
        "teff_k": float(10 ** t["log_Teff"][k]), "massa": float(t["star_mass"][k]) / s.fattore,
    }
    righe = []
    for g in ("eta_dalla_zams_anni", "luminosita", "raggio", "teff_k", "massa"):
        righe.append({"grandezza": g, "riferimento": rif["punta_rgb"][g], "motore": punta[g],
                      "scarto_relativo": punta[g] / rif["punta_rgb"][g] - 1,
                      "soglia": {"eta_dalla_zams_anni": rif["tolleranza_eta"],
                                 "luminosita": rif["tolleranza_luminosita"]}.get(g)})
    # destino della Terra con il motore secolare, dalla sua orbita DE440 di oggi
    from backend.motore import effemeridi, orbite
    from backend.motore.simulazione import _vettori_de440
    jd = evoluzione.JD_OGGI
    r_s, v_s = _vettori_de440("sole", jd)
    r_t, v_t = _vettori_de440("terra", jd)
    r_l, v_l = _vettori_de440("luna", jd)
    gm_t, gm_l = corpi.PER_ID["terra"]["gm"], corpi.PER_ID["luna"]["gm"]
    M = effemeridi.ICRF_A_ECLITTICA
    # baricentro Terra-Luna attorno al Sole, massa del sistema
    r_b = (gm_t * r_t + gm_l * r_l) / (gm_t + gm_l)
    v_b = (gm_t * v_t + gm_l * v_l) / (gm_t + gm_l)
    gm_sole = corpi.PER_ID["sole"]["gm"]
    el = orbite.elementi(M @ (r_b - r_s), M @ (v_b - v_s), gm_sole + gm_t + gm_l)
    sec = evoluzione.Secolare(s, {"terra": {"elementi": el, "gm": gm_t + gm_l}},
                              evoluzione.ETA_SOLE_OGGI_ANNI, gm_sole)
    tab = sec.tabelle["terra"]
    inglobata = tab["inglobato"]
    soglie_ok = all(abs(r["scarto_relativo"]) <= r["soglia"] for r in righe if r["soglia"] is not None)
    return {
        "nome": "gigante_rossa_schroder_smith", "fonte": rif["fonte"], "modello": evoluzione.modello(),
        "righe": righe,
        "fine_sequenza_principale_dalla_zams_anni": (s.fine_sp - s.eta_zams) if s.fine_sp else None,
        "fine_sp_riferimento_anni": rif["fine_sp_dalla_zams_anni"],
        "terra_inglobata": inglobata is not None,
        "terra_inglobata_eta_anni": inglobata,
        "terra_a_max_ua": float(tab["a_ua"].max()),
        "terra_inglobata_riferimento": rif["terra_inglobata"],
        "superata": soglie_ok and (inglobata is not None) == rif["terra_inglobata"],
    }


# Relazione fra massa iniziale e finale delle nane bianche: Cummings e colleghi 2018, ApJ 866, 21,
# relazione basata su PARSEC (eq. 1-3), indipendente da MIST e da SSE; dispersione dei dati attorno
# alla relazione 0,06 masse solari (stessa fonte). Soglia fissata prima del calcolo calibrato: due
# volte la dispersione. Nota: durante lo sviluppo del modulo SSE si erano gia' visti i valori grezzi
# per 1, 2 e 5 masse solari (0,46, 0,62 e 0,88).
CUMMINGS = {
    "fonte": "Cummings J. D. et al. (2018), ApJ 866, 21 (relazione PARSEC, eq. 1-3)",
    "tratti": ((0.87, 2.80, 0.0873, 0.476), (2.80, 3.65, 0.181, 0.210), (3.65, 8.20, 0.0835, 0.565)),
    "masse": (1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0),
    "soglia_masse_solari": 0.12,
}


def nana_bianca_cummings() -> dict:
    """Massa della nana bianca finale del modello in uso contro la relazione osservata."""
    from backend.motore import evoluzione
    rif = CUMMINGS
    g = evoluzione.griglia()
    righe = []
    for mi in rif["masse"]:
        a, b = next((p, q) for lo, hi, p, q in rif["tratti"] if lo < mi <= hi)
        oss = a * mi + b
        tr = g.traccia(mi)
        nana = tr["phase"] == 6
        mf = float(tr["star_mass"][nana][-1]) if nana.any() else None
        righe.append({"massa_iniziale": mi, "riferimento": oss, "motore": mf,
                      "scarto": None if mf is None else mf - oss})
    return {
        "nome": "nana_bianca_cummings", "fonte": rif["fonte"], "modello": evoluzione.modello(),
        "soglia_masse_solari": rif["soglia_masse_solari"], "righe": righe,
        "superata": all(r["scarto"] is not None and abs(r["scarto"]) <= rif["soglia_masse_solari"] for r in righe),
    }

# Temperatura dal colore contro le temperature interferometriche di Boyajian e colleghi (2012, ApJ 757,
# 112, tabella dei parametri fondamentali, blocco «this work»; sorgente arXiv 1208.2431). Criterio
# fissato prima del calcolo: ogni stella entro il 5%, almeno
# 10 stelle; escluse le stelle con G < 6. Il Sole: BP-RP 0,82 (Casagrande e VandenBerg 2018, MNRAS
# 479, L102) contro 5772 K (IAU 2015).
BOYAJIAN = {
    "fonte": "Boyajian T. S. et al. (2012), ApJ 757, 112 (tabella dei parametri fondamentali)",
    "stelle": (("GJ 15A", 3563), ("GJ 33", 4950), ("GJ 105", 4662), ("GJ 166A", 5143), ("GJ 205", 3801),
               ("GJ 338A", 3907), ("GJ 338B", 3867), ("GJ 380", 4081), ("GJ 411", 3465), ("GJ 412A", 3497),
               ("GJ 526", 3618), ("GJ 631", 5337), ("GJ 687", 3413), ("GJ 699", 3224), ("GJ 702A", 5407),
               ("GJ 702B", 4393), ("GJ 725A", 3407), ("GJ 725B", 3104), ("GJ 809", 3692), ("GJ 880", 3713),
               ("GJ 892", 4699)),
    "soglia": 0.05,
    "minimo_stelle": 10,
    "g_minima": 6.0,
    "sole_bp_rp": 0.82,
    "sole_teff": 5772.0,
}


def temperatura_boyajian() -> dict:
    """Temperatura dal colore (sequenza di Mamajek se installata, altrimenti temperatura.py) contro
    le temperature interferometriche delle nane K e M."""
    from backend.motore import cataloghi, dati, temperatura
    rif = BOYAJIAN
    v = cataloghi.vicinato()
    mamajek = dati.disponibile("mamajek.txt")
    gl = {str(x).replace(" ", ""): k for k, x in enumerate(v.h["gl"]) if str(x)}
    riga_di = {int(k): i for i, k in enumerate(v.hyg_di[:v.n_gaia]) if k >= 0}
    righe = []
    for nome, t_rif in rif["stelle"]:
        num = nome.split()[1]
        k = gl.get("Gl" + num, gl.get("Gl" + num + "A") if num[-1].isdigit() else None)
        i = riga_di.get(k) if k is not None else None
        r = {"stella": nome, "riferimento": float(t_rif), "bp_rp": None, "g": None, "motore": None,
             "scarto_relativo": None, "stato": "non_trovata"}
        if i is not None:
            r["g"] = float(v.mag[i])
            r["bp_rp"] = None if not np.isfinite(v.bp_rp[i]) else float(v.bp_rp[i])
            if r["g"] < rif["g_minima"]:
                r["stato"] = "escluso_brillante"
            elif r["bp_rp"] is not None and np.isfinite(v.teff[i]):
                r["motore"] = float(v.teff[i])
                r["scarto_relativo"] = r["motore"] / t_rif - 1.0
                r["stato"] = "confrontata"
        righe.append(r)
    if mamajek:
        seq = cataloghi.sequenza_mamajek(dati.percorso("mamajek.txt"))
        t_sole = float(np.interp(rif["sole_bp_rp"], *seq["bp_rp"]))
    else:
        t_sole = float(temperatura.teff_bp_rp(rif["sole_bp_rp"]))
    sole = {"stella": "Sole", "riferimento": rif["sole_teff"], "bp_rp": rif["sole_bp_rp"], "g": None,
            "motore": t_sole, "scarto_relativo": t_sole / rif["sole_teff"] - 1.0, "stato": "confrontata"}
    righe.append(sole)
    confrontate = [r for r in righe if r["stato"] == "confrontata"]
    return {
        "nome": "temperatura_boyajian", "fonte": rif["fonte"],
        "relazione": "mamajek" if mamajek else temperatura.FONTE,
        "soglia": rif["soglia"], "minimo_stelle": rif["minimo_stelle"], "righe": righe,
        "confrontate": len(confrontate) - 1,
        "superata": (len(confrontate) - 1 >= rif["minimo_stelle"]
                     and all(abs(r["scarto_relativo"]) <= rif["soglia"] for r in confrontate)),
    }



# ---------- Tappa 4: vicinato stellare ed esopianeti ----------
# Soglie fissate prima del confronto.
DISTANZE = {"tolleranza_relativa": 0.005,
            "fonte": "Gaia EDR3 (GCNS, Smart et al. 2021); Hipparcos (van Leeuwen 2007) via HYG v4.1"}
TRAPPIST = {"tolleranza_relativa": 0.001, "giorni": 2000.0, "passo_g": 0.01,
            "fonte": "Agol et al. 2021, PSJ 2, 1 (NASA Exoplanet Archive)"}


def distanze_proxima_sirio() -> dict:
    """Distanze di Proxima Centauri e di Sirio misurate da due missioni diverse."""
    from backend.motore import cataloghi
    v = cataloghi.vicinato()
    h = v.h

    def riga_hyg(nome):
        k = int(np.where(h["proper"] == nome)[0][0])
        return float(h["dist"][k])

    proxima = v.cerca_nome("Proxima Centauri")[0]
    sirio = v.cerca_nome("Sirius")[0]
    # Sirio B: nel GCNS (Gaia non misura Sirio A, troppo brillante); il sistema e' largo circa 20 UA
    sirio_b = v.indice_gaia.get(2947050466531873024)
    righe = [
        {"stella": "Proxima Centauri", "planetarium_pc": float(v.dist_pc[proxima]), "fonte_planetarium": v.fonte(proxima),
         "confronto": "Hipparcos", "confronto_pc": riga_hyg("Proxima Centauri")},
        {"stella": "Sirius", "planetarium_pc": float(v.dist_pc[sirio]), "fonte_planetarium": v.fonte(sirio),
         "confronto": "Gaia, Sirio B", "confronto_pc": float(v.dist_pc[sirio_b]) if sirio_b is not None else None},
    ]
    for r in righe:
        r["scarto_relativo"] = r["planetarium_pc"] / r["confronto_pc"] - 1 if r["confronto_pc"] else None
    return {
        "nome": "distanze_proxima_sirio", "fonte": DISTANZE["fonte"],
        "tolleranza_relativa": DISTANZE["tolleranza_relativa"],
        "superata": all(r["scarto_relativo"] is not None and abs(r["scarto_relativo"]) <= DISTANZE["tolleranza_relativa"]
                        for r in righe),
        "righe": righe,
    }


def trappist1_periodi() -> dict:
    """Periodi dei sette pianeti di TRAPPIST-1: transiti nella simulazione a N corpi contro
    i periodi medi pubblicati."""
    def calcola():
        from backend.motore import cataloghi, esopianeti
        v = cataloghi.vicinato()
        s = esopianeti.SimulazioneSistema("TRAPPIST-1", 2457282.8, v)
        sim = s.sim
        n = sim.N
        transiti = {i: [] for i in range(1, n)}
        prima = None
        passo = TRAPPIST["passo_g"]
        t = 0.0
        while t < TRAPPIST["giorni"]:
            t += passo
            sim.integrate(t)
            st = sim.particles[0]
            # sistema del cielo: z verso l'osservatore; transito quando x cambia segno con z > 0
            ora = [(p.x - st.x, p.z - st.z) for p in sim.particles[1:]]
            if prima is not None:
                for i, ((x0, _), (x1, z1)) in enumerate(zip(prima, ora), start=1):
                    if z1 > 0 and x0 * x1 <= 0 and x0 != x1:
                        transiti[i].append(t - passo + passo * (-x0) / (x1 - x0) + s.jd0)
            prima = ora
        righe = []
        for i, p in enumerate(s.pianeti, start=1):
            tt = np.array(transiti[i])
            k = np.arange(len(tt))
            periodo = float(np.polyfit(k, tt, 1)[0]) if len(tt) > 2 else None
            righe.append({"pianeta": p["nome"], "pubblicato_g": p["periodo_g"], "planetarium_g": periodo,
                          "transiti": int(len(tt)),
                          "scarto_relativo": periodo / p["periodo_g"] - 1 if periodo else None})
        return {"righe": righe, "giorni": TRAPPIST["giorni"],
                "errore_energia": abs((sim.energy() - s.energia0) / s.energia0)}
    r = _cache("trappist1_periodi", calcola)
    r.update({"nome": "trappist1_periodi", "fonte": TRAPPIST["fonte"],
              "tolleranza_relativa": TRAPPIST["tolleranza_relativa"],
              "superata": all(x["scarto_relativo"] is not None and abs(x["scarto_relativo"]) <= TRAPPIST["tolleranza_relativa"]
                              for x in r["righe"])})
    return r


# ---------- Tappa 5: Galassia ----------
# Soglie fissate prima del confronto. Riferimenti indipendenti dal modello di McMillan 2017:
# curva di rotazione da stelle giganti rosse con Gaia DR2 e APOGEE (Eilers e colleghi 2019) e
# parallassi trigonometriche dei maser delle regioni di formazione stellare (Reid e colleghi 2019).
GALASSIA = {
    "riferimenti": [
        {"nome": "Eilers et al. 2019", "fonte": "Eilers, Hogg, Rix & Ness 2019, ApJ 871, 120",
         "vc_km_s": 229.0, "errore_km_s": 0.2, "R0_kpc": 8.122},
        {"nome": "Reid et al. 2019", "fonte": "Reid et al. 2019, ApJ 885, 131",
         "vc_km_s": 236.0, "errore_km_s": 7.0, "R0_kpc": 8.15},
    ],
    "tolleranza_vc": 0.03,
    "tolleranza_periodo": 0.05,
}
_ANNO_S = 365.25 * 86400.0
_KM_PER_KPC = 3.0856775814913673e16


def _periodo_anni(R_kpc, vc_km_s):
    return 2 * math.pi * R_kpc * _KM_PER_KPC / vc_km_s / _ANNO_S


def galassia_velocita_circolare() -> dict:
    """Velocita' circolare alla distanza del Sole: McMillan17 (galpy) contro due misure."""
    from backend.motore import galassia
    vc = galassia.curva_rotazione(1.0)["vc_sole_km_s"]
    righe = [{"riferimento": r["nome"], "fonte": r["fonte"], "riferimento_km_s": r["vc_km_s"],
              "errore_km_s": r["errore_km_s"], "R0_kpc": r["R0_kpc"], "planetarium_km_s": vc,
              "scarto_relativo": vc / r["vc_km_s"] - 1} for r in GALASSIA["riferimenti"]]
    return {"nome": "galassia_velocita_circolare", "R0_kpc": galassia.RO_KPC,
            "tolleranza_relativa": GALASSIA["tolleranza_vc"], "righe": righe,
            "superata": all(abs(r["scarto_relativo"]) <= GALASSIA["tolleranza_vc"] for r in righe)}


def galassia_periodo() -> dict:
    """Periodo galattico: 2 pi R0 / vc(R0) del modello contro lo stesso rapporto dalle misure di
    Reid e colleghi 2019; si riportano anche il periodo azimutale e quello radiale dell'orbita
    integrata del Sole e il limite di validita' del moto rettilineo delle stelle vicine."""
    from backend.motore import galassia
    vc = galassia.curva_rotazione(1.0)["vc_sole_km_s"]
    orbita = galassia.orbita_sole(1.0)
    reid = GALASSIA["riferimenti"][1]
    modello = _periodo_anni(galassia.RO_KPC, vc)
    rif = _periodo_anni(reid["R0_kpc"], reid["vc_km_s"])
    limite = galassia.limite_moto(1.0, attendi=True)
    return {"nome": "galassia_periodo", "fonte": reid["fonte"],
            "tolleranza_relativa": GALASSIA["tolleranza_periodo"],
            "periodo_modello_anni": modello, "periodo_riferimento_anni": rif,
            "scarto_relativo": modello / rif - 1,
            "periodo_azimutale_anni": orbita["periodo_azimutale_anni"],
            "periodo_radiale_anni": orbita["periodo_radiale_anni"],
            "R_min_kpc": orbita["R_min_kpc"], "R_max_kpc": orbita["R_max_kpc"], "z_max_kpc": orbita["z_max_kpc"],
            "v_sole_km_s": orbita["v_sole_km_s"],
            "limite_moto_anni": limite["limite_anni"] if limite else None,
            "limite_moto_criterio": limite["criterio"] if limite else None,
            "superata": abs(modello / rif - 1) <= GALASSIA["tolleranza_periodo"]}


# ---------- Tappa 6: Gruppo Locale e cosmologia ----------
# Soglie fissate prima del confronto: probabilita' di fusione Via Lattea-Andromeda entro
# 10 Gyr entro 3 punti percentuali da Sawala e colleghi 2025 (Methods) per ciascuno dei quattro
# insiemi di galassie; tempo mediano di fusione dell'insieme completo entro il 5%.
GRUPPO_LOCALE = {"tolleranza_punti": 3.0, "tolleranza_tempo": 0.05,
                 "fonte": "Sawala et al. 2025, Nature Astronomy (arXiv 2408.00064), Methods"}


def gruppo_locale_sawala() -> dict:
    """Probabilita' di fusione Via Lattea-Andromeda entro 10 miliardi di anni nei quattro insiemi
    di galassie, misure di Gaia DR3 per il moto proprio di M31, contro Sawala e colleghi 2025."""
    from backend.motore import gruppo_locale as gl
    rif = gl.RIFERIMENTO_SAWALA["gaia_dr3"]
    righe = []
    for insieme in gl.INSIEMI:
        r = gl.risultato(insieme, "gaia_dr3", attendi=True)
        c = r["coppie"]["MW-M31"]
        p = 100 * c["probabilita_10_gyr"]
        righe.append({"insieme": insieme, "galassie": r["galassie"], "campioni": r["campioni"],
                      "riferimento_percento": rif[insieme], "planetarium_percento": p,
                      "scarto_punti": p - rif[insieme], "tempo_mediano_gyr": c["tempo_mediano_gyr"],
                      "probabilita_5_gyr_percento": 100 * c["probabilita_5_gyr"]})
    tempo = righe[-1]["tempo_mediano_gyr"]
    tempo_rif = gl.RIFERIMENTO_SAWALA["tempo_mediano_gyr"]
    scarto_t = tempo / tempo_rif - 1 if tempo else None
    return {"nome": "gruppo_locale_sawala", "fonte": GRUPPO_LOCALE["fonte"],
            "tolleranza_punti": GRUPPO_LOCALE["tolleranza_punti"], "righe": righe,
            "tempo_mediano_gyr": tempo, "tempo_mediano_riferimento_gyr": tempo_rif,
            "scarto_tempo_relativo": scarto_t, "tolleranza_tempo": GRUPPO_LOCALE["tolleranza_tempo"],
            "superata": all(abs(r["scarto_punti"]) <= GRUPPO_LOCALE["tolleranza_punti"] for r in righe)
            and scarto_t is not None and abs(scarto_t) <= GRUPPO_LOCALE["tolleranza_tempo"]}


def cosmologia_planck() -> dict:
    """Eta' dell'universo e costante di Hubble dalla tabella a(t) del Planetarium (integrale
    dell'equazione di Friedmann) contro i valori pubblicati da Planck 2018; soglia: entro
    l'incertezza pubblicata a una sigma."""
    from backend.motore import cosmologia
    e = cosmologia.espansione("planck18")
    pub = cosmologia.PLANCK18_PUBBLICATO
    righe = [
        {"grandezza": "eta_gyr", "planetarium": e["eta_gyr"], "pubblicato": pub["eta_gyr"][0],
         "sigma": pub["eta_gyr"][1], "scarto": e["eta_gyr"] - pub["eta_gyr"][0]},
        {"grandezza": "H0_km_s_mpc", "planetarium": e["H0_tabella_km_s_mpc"], "pubblicato": pub["H0"][0],
         "sigma": pub["H0"][1], "scarto": e["H0_tabella_km_s_mpc"] - pub["H0"][0]},
    ]
    return {"nome": "cosmologia_planck", "fonte": cosmologia.MODELLI["planck18"]["fonte"], "righe": righe,
            "q0": e["q0"], "superata": all(abs(r["scarto"]) <= r["sigma"] for r in righe)}



# Soglia fissata prima del calcolo: eta' di Einstein e de Sitter dall'integrale numerico della
# tabella a(t) contro la formula esatta 2/(3 H0), scarto relativo entro un milionesimo.
EDS_SOGLIA = 1e-6


def cosmologia_eds() -> dict:
    """Universo di sola materia: eta' calcolata dal Planetarium contro 2/(3 H0), e confronto (non
    soglia) con l'eta' degli ammassi globulari piu' vecchi."""
    from backend.motore import cosmologia
    e = cosmologia.espansione("einstein_de_sitter")
    h0 = e["H0_km_s_mpc"]
    esatta = 2 / 3 / (h0 / cosmologia.KM_PER_MPC) / cosmologia.GYR_S
    scarto = e["eta_gyr"] / esatta - 1
    ag = cosmologia.AMMASSI_GLOBULARI
    return {"nome": "cosmologia_eds", "fonte": cosmologia.MODELLI["einstein_de_sitter"]["fonte"],
            "soglia_relativa": EDS_SOGLIA, "eta_gyr": e["eta_gyr"], "eta_esatta_gyr": esatta,
            "scarto_relativo": float(scarto), "q0": e["q0"], "H0_km_s_mpc": h0,
            "ammassi_gyr": ag["eta_gyr"], "ammassi_stat_gyr": ag["stat_gyr"], "ammassi_sist_gyr": ag["sist_gyr"],
            "fonte_ammassi": ag["fonte"], "superata": abs(scarto) <= EDS_SOGLIA}


# Posizioni eliocentriche (UA, eclittica J2000) da JPL Horizons, interrogato il 25 novembre 2026,
# con le stesse soluzioni orbitali delle tabelle del JPL (Cerere JPL#48, 2P/Encke JPL#K273/32).
# Horizons integra le perturbazioni dei pianeti: lo scarto misura l'errore del modello a due corpi.
PICCOLI_CORPI_HORIZONS = {
    "fonte": "JPL Horizons (ssd.jpl.nasa.gov/horizons), vettori eliocentrici, eclittica J2000, TDB",
    "corpi": [
        {"nome": "1 Ceres", "cerca": "Ceres", "jd_tdb": 2461000.5, "pos_ua": [2.720777366954578, 0.9258007933098373, -0.4719296786590632]},
        {"nome": "2P/Encke", "cerca": "2P/Encke", "jd_tdb": 2460900.5, "pos_ua": [3.908224847661387, -1.137960660896661, 0.1383229385845431]},
    ],
    "soglia_ua": 0.01,     # fissata prima del calcolo
}


def piccoli_corpi_horizons() -> dict:
    """Posizione kepleriana di Cerere e della cometa di Encke, dagli elementi del JPL, contro
    JPL Horizons a qualche mese dall'epoca degli elementi; soglia: 0,01 UA."""
    from backend.motore import piccoli_corpi
    if not piccoli_corpi.disponibile():
        raise ValueError("piccoli_corpi_non_disponibili")
    R = PICCOLI_CORPI_HORIZONS
    righe = []
    for c in R["corpi"]:
        k = piccoli_corpi.cerca(c["cerca"])[0]["indice"]
        s = piccoli_corpi.scheda(k)
        p = piccoli_corpi.posizione_eliocentrica(k, c["jd_tdb"] - 2400000.5)
        righe.append({"corpo": c["nome"], "jd_tdb": c["jd_tdb"], "giorni_da_epoca": c["jd_tdb"] - 2400000.5 - s["epoca_mjd"],
                      "planetarium_ua": p.tolist(), "horizons_ua": c["pos_ua"],
                      "scarto_ua": float(np.linalg.norm(p - np.array(c["pos_ua"])))})
    return {"nome": "piccoli_corpi_horizons", "fonte": R["fonte"], "soglia_ua": R["soglia_ua"], "righe": righe,
            "superata": all(r["scarto_ua"] <= R["soglia_ua"] for r in righe)}



def gliese710_bailer_jones() -> dict:
    """Perielio di Gliese 710 (galpy, McMillan17, 2000 estrazioni da Gaia DR3) contro Bailer-Jones
    2022: mediane di distanza e tempo dentro i suoi intervalli al 90%, criterio fissato prima."""
    from backend.motore import passaggio_stellare
    return passaggio_stellare.verifica()


def apophis_jpl() -> dict:
    """Distanza minima di Apophis dalla Terra il 13 aprile 2029, integrata a N corpi con lo stesso
    motore della simulazione, contro il JPL; soglia 1%, fissata prima del calcolo."""
    from backend.motore import incontri
    return incontri.verifica()



def buchi_neri_keplero() -> dict:
    """Massa dei buchi neri Gaia BH1, BH2 e BH3 dalla terza legge di Keplero (periodo, semiasse e
    massa della stella pubblicati) contro la massa del lavoro: entro un sigma, fissato prima."""
    from backend.motore import buchi_neri
    return buchi_neri.verifica()



def collasso_interpolazione() -> dict:
    """Residuo del collasso (Fryer 2012) da tracce MIST ricostruite per interpolazione contro le
    tracce vere della griglia, per sei masse e due prescrizioni: scarto entro il 5%, fissato prima."""
    from backend.motore import collasso
    return collasso.verifica()


def orizzonte_raggi() -> dict:
    """Integratore dei raggi di luce (lo stesso dello shader): parametro d'impatto critico contro
    sqrt(27) e deviazione della luce contro la quadratura dell'integrale esatto, entro 1e-4."""
    from backend.motore import orizzonte
    return orizzonte.verifica()


def nebulose_distanze() -> dict:
    """Distanze delle nebulose planetarie (Chornay e Walton 2021) contro Gonzalez-Santamaria e
    colleghi (2021): mediana del rapporto fra 0,95 e 1,05 e almeno il 90% entro il 20%, fissati prima."""
    from backend.motore import nebulose
    if not nebulose.disponibile():
        raise ValueError("nebulose_non_disponibili")
    return nebulose.verifica()


def formazione_imf() -> dict:
    """Campionatore della funzione di massa di Kroupa contro gli integrali esatti (massa media
    entro l'1%, frazione sopra 8 masse solari entro il 5%) e caduta libera parametrica contro
    l'integrazione numerica (entro 1e-6), fissati prima del calcolo."""
    from backend.motore import formazione
    return formazione.verifica()


VERIFICHE = {
    "cento_anni_de440": cento_anni_de440,
    "mercurio_relativita": mercurio_relativita,
    "orientamento_horizons": orientamento_horizons,
    "terra_marte_horizons": terra_marte_horizons,
    "obliquita_nasa": obliquita_nasa,
    "sole_oggi_mist": sole_oggi_mist,
    "gigante_rossa_schroder_smith": gigante_rossa_schroder_smith,
    "nana_bianca_cummings": nana_bianca_cummings,
    "temperatura_boyajian": temperatura_boyajian,
    "distanze_proxima_sirio": distanze_proxima_sirio,
    "trappist1_periodi": trappist1_periodi,
    "galassia_velocita_circolare": galassia_velocita_circolare,
    "galassia_periodo": galassia_periodo,
    "gruppo_locale_sawala": gruppo_locale_sawala,
    "cosmologia_planck": cosmologia_planck,
    "cosmologia_eds": cosmologia_eds,
    "piccoli_corpi_horizons": piccoli_corpi_horizons,
    "apophis_jpl": apophis_jpl,
    "gliese710_bailer_jones": gliese710_bailer_jones,
    "buchi_neri_keplero": buchi_neri_keplero,
    "collasso_interpolazione": collasso_interpolazione,
    "orizzonte_raggi": orizzonte_raggi,
    "nebulose_distanze": nebulose_distanze,
    "formazione_imf": formazione_imf,
}
