# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Gruppo Locale: futuro di Via Lattea, Andromeda (M31), M33 e Grande Nube di Magellano (LMC).

Metodo di Sawala e colleghi (2025, Nature Astronomy, "No certainty of a Milky Way-Andromeda
collision"; arXiv 2408.00064), reimplementato dal loro codice pubblico
(github.com/TillSawala/MW-M31, galaxies.ipynb, licenza GPL-3.0 come questo progetto):

- ogni grandezza misurata (massa M200, concentrazione, modulo di distanza, moto proprio,
  velocita' radiale) si estrae da una gaussiana troncata a 2 sigma; stessi semi del codice
  originale (np.random.seed(k), k indice della grandezza), quindi stessi campioni;
- posizioni e velocita' nel sistema galattocentrico di astropy con i parametri "v4.0"
  (centro Reid e Brunthaler 2004, distanza 8,122 kpc GRAVITY 2018, velocita' del Sole
  (12,9; 245,6; 7,78) km/s Drimmel e Poggio 2018); la Via Lattea parte ferma nell'origine,
  poi le velocita' si portano nel sistema del centro di massa;
- gravita' fra masse puntiformi con ammorbidimento di 20 kpc; attrito dinamico di Chandrasekhar
  dell'alone NFW piu' massiccio su quello meno massiccio, entro r200 dell'ospite, ripartito in
  proporzione alle masse (conserva la quantita' di moto); dispersione di velocita' di Zentner e
  Bullock (2003); logaritmo di Coulomb ln(r / epsilon) con epsilon dal raggio di scala del
  satellite (Petts, Read e Gualandris 2016);
- leapfrog con passo di 1 milione di anni; fusione quando due centri scendono sotto 20 kpc: la
  galassia meno massiccia si unisce all'altra (masse sommate, posizione e velocita' del centro di
  massa).

Unita' interne: kpc, km/s, 1e10 masse solari. Differenza dichiarata rispetto al codice
originale: qui il tempo e' in miliardi di anni veri (1 km/s per 1 Gyr = 1,0227 kpc), mentre il
quaderno originale avanza la posizione di v * dt con dt in unita' kpc/(km/s), pari a 0,9778 Gyr.
Costante di gravitazione da astropy (CODATA 2018) invece del valore arrotondato 43007.

Funzioni con ingressi e uscite numeriche semplici (regola 6 del piano).
"""
import json
import math
import threading

import numpy as np

# ---------- dati misurati (Sawala et al. 2025, Extended Data Table 1 e codice) ----------
# Coordinate dei centri: SIMBAD tramite il risolutore Sesame del CDS (SkyCoord.from_name,
# come nel codice originale), consultato il 25/11/2026.
COORDINATE = {
    "M31": (10.68470833, 41.26875),
    "M33": (23.46206906, 30.66017511),
    "LMC": (80.89416667, -69.75611111),
}
# (media, sigma). Masse M200 in 1e10 masse solari; moti propri in microsecondi d'arco all'anno.
OSSERVAZIONI = {
    "MW": {"m": (100.0, 20.0), "c": (10.0, 2.0)},
    "M31": {"m": (130.0, 40.0), "c": (10.0, 2.0), "dmod": (24.407, 0.032),
            "pmra": (48.9, 10.5), "pmdec": (-36.9, 8.1), "vr": (-301.0, 1.0)},
    "M33": {"m": (30.0, 10.0), "c": (10.0, 2.0), "dmod": (24.67, 0.07),
            "pmra": (31.0, 19.0), "pmdec": (-29.0, 16.0), "vr": (-179.2, 1.8)},
    "LMC": {"m": (15.0, 5.0), "c": (10.0, 2.0), "dmod": (18.477, 0.026),
            "pmra": (1910.0, 20.0), "pmdec": (229.0, 47.0), "vr": (262.2, 3.4)},
}
FONTI = {
    "M31": {"dmod": "Li et al. 2021 (HST)", "pm": "Salomon et al. 2021 (Gaia EDR3)",
            "vr": "McConnachie 2012"},
    "M33": {"dmod": "Ou et al. 2023", "pm": "van der Marel et al. 2019 (HST + Gaia DR2)",
            "vr": "McConnachie 2012"},
    "LMC": {"dmod": "Pietrzyński et al. 2019", "pm": "Kallivayalil et al. 2013 (HST)",
            "vr": "McConnachie 2012"},
}
# Variante del moto proprio di M31 (codice originale, caso "vdM2019")
VARIANTI = {
    "gaia_dr3": {},
    "hst_gaia_dr2": {"M31": {"pmra": (49.0, 11.0), "pmdec": (-38.0, 11.0)}},
}
FONTI_VARIANTI = {"gaia_dr3": "Salomon et al. 2021 (Gaia EDR3)",
                  "hst_gaia_dr2": "van der Marel et al. 2019 (HST + Gaia DR2)"}
# Semi del codice originale: indice k della grandezza
SEMI = {("MW", "m"): 0, ("MW", "c"): 1,
        ("M31", "dmod"): 2, ("M31", "pmra"): 3, ("M31", "pmdec"): 4, ("M31", "vr"): 5, ("M31", "m"): 6, ("M31", "c"): 7,
        ("LMC", "dmod"): 8, ("LMC", "pmra"): 9, ("LMC", "pmdec"): 10, ("LMC", "vr"): 11, ("LMC", "m"): 12, ("LMC", "c"): 13,
        ("M33", "dmod"): 14, ("M33", "pmra"): 15, ("M33", "pmdec"): 16, ("M33", "vr"): 17, ("M33", "m"): 18, ("M33", "c"): 19}
# ordine delle galassie nel codice originale (conta per l'ordine dei controlli di fusione)
ORDINE = ("MW", "M31", "LMC", "M33")
INSIEMI = {
    "mw_m31": ("MW", "M31"),
    "mw_m31_m33": ("MW", "M31", "M33"),
    "mw_m31_lmc": ("MW", "M31", "LMC"),
    "mw_m31_m33_lmc": ("MW", "M31", "M33", "LMC"),
}
# Risultati di Sawala et al. 2025 (Methods): probabilita' di fusione MW-M31 entro 10 Gyr, %
RIFERIMENTO_SAWALA = {
    "gaia_dr3": {"mw_m31": 44, "mw_m31_m33": 63, "mw_m31_lmc": 37, "mw_m31_m33_lmc": 54},
    "hst_gaia_dr2": {"mw_m31": 40, "mw_m31_m33": 56, "mw_m31_lmc": 34, "mw_m31_m33_lmc": 48},
    "tempo_mediano_gyr": 7.6,
}

TRONCAMENTO_SIGMA = 2.0
AMMORBIDIMENTO_KPC = 20.0
SOGLIA_FUSIONE_KPC = 20.0
DURATA_GYR = 10.0
PASSO_GYR = 0.001
CAMPIONI = 2500
REALIZZAZIONI_MOSTRATE = 100
OGNI_PASSI = 10                    # traiettorie salvate ogni 10 milioni di anni

G = 43009.1727                     # kpc (km/s)^2 / (1e10 masse solari), astropy CODATA 2018
KPC_PER_KMS_GYR = 1.0227121650537077
H0_PLANCK18 = 67.66                # km/s/Mpc, per la densita' critica di M200c (come colossus "planck18")
X_VMAX = 2.1625815870646098        # raggio della velocita' circolare massima dell'NFW, in r_s


def _g(x):
    return np.log(1.0 + x) - x / (1.0 + x)


def aloni_nfw(m200, c):
    """Raggio di scala, r200 (kpc) e velocita' circolare massima (km/s) degli aloni NFW
    con massa M200 rispetto a 200 volte la densita' critica di oggi (Planck 2018)."""
    h = H0_PLANCK18 / 1000.0                                  # km/s/kpc
    rho_c = 3 * h * h / (8 * math.pi * G)                     # 1e10 masse solari / kpc^3
    r200 = np.cbrt(3 * m200 / (4 * math.pi * 200 * rho_c))
    rs = r200 / c
    v200 = np.sqrt(G * m200 / r200)
    vmax = v200 * np.sqrt(c / X_VMAX * _g(X_VMAX) / _g(c))
    return rs, r200, vmax


def _troncata(media, sigma, n, seme):
    from scipy.stats import truncnorm
    np.random.seed(seme)
    return truncnorm(-TRONCAMENTO_SIGMA, TRONCAMENTO_SIGMA, loc=media, scale=sigma).rvs(n)


def condizioni_iniziali(insieme: str, variante: str = "gaia_dr3", n: int = CAMPIONI, piu_probabile: bool = False):
    """Masse, concentrazioni, posizioni e velocita' galattocentriche di n realizzazioni.

    Con piu_probabile=True una sola realizzazione con tutti i valori centrali.
    """
    import astropy.units as u
    from astropy.coordinates import Distance, Galactocentric, SkyCoord, galactocentric_frame_defaults
    galassie = [g for g in ORDINE if g in INSIEMI[insieme]]
    oss = {g: dict(OSSERVAZIONI[g]) for g in galassie}
    for g, cambi in VARIANTI[variante].items():
        if g in oss:
            oss[g].update(cambi)
    if piu_probabile:
        n = 1

    def estrai(g, q):
        media, sigma = oss[g][q]
        return np.full(n, media) if piu_probabile else _troncata(media, sigma, n, SEMI[(g, q)])

    m = np.zeros((n, len(galassie)))
    c = np.zeros_like(m)
    pos = np.zeros((n, len(galassie), 3))
    vel = np.zeros_like(pos)
    with galactocentric_frame_defaults.set("v4.0"):
        frame = Galactocentric()
    for k, g in enumerate(galassie):
        m[:, k] = estrai(g, "m")
        c[:, k] = estrai(g, "c")
        if g == "MW":
            continue
        ra, dec = COORDINATE[g]
        cielo = SkyCoord(ra=np.full(n, ra) * u.deg, dec=np.full(n, dec) * u.deg, frame="icrs",
                         distance=Distance(distmod=estrai(g, "dmod") * u.mag),
                         pm_ra_cosdec=estrai(g, "pmra") * u.uas / u.yr, pm_dec=estrai(g, "pmdec") * u.uas / u.yr,
                         radial_velocity=estrai(g, "vr") * u.km / u.s)
        gc = cielo.transform_to(frame)
        pos[:, k] = np.column_stack([gc.x.to_value(u.kpc), gc.y.to_value(u.kpc), gc.z.to_value(u.kpc)])
        vel[:, k] = np.column_stack([gc.v_x.to_value(u.km / u.s), gc.v_y.to_value(u.km / u.s), gc.v_z.to_value(u.km / u.s)])
    # sistema del centro di massa (velocita'), come nel codice originale
    vel -= (m[:, :, None] * vel).sum(axis=1, keepdims=True) / m.sum(axis=1)[:, None, None]
    return galassie, m, c, pos, vel


def _accelerazioni(pos, m):
    d = pos[:, None, :, :] - pos[:, :, None, :]               # d[s, i, j] = x_j - x_i
    r2 = (d * d).sum(-1) + AMMORBIDIMENTO_KPC ** 2
    return G * (d * (r2 ** -1.5 * m[:, None, :])[..., None]).sum(axis=2)


def _attrito(pos, vel, m, c, rs, r200, vmax):
    """Attrito dinamico "proporzionale" del codice originale, per tutte le coppie insieme."""
    from scipy.special import erf
    mi = m[:, :, None]                                        # satellite i
    mj = m[:, None, :]                                        # ospite j
    dr = pos[:, :, None, :] - pos[:, None, :, :]              # x_i - x_j
    r = np.maximum(10.0, np.linalg.norm(dr, axis=-1))
    attivo = (mi > 0) & (mj > mi) & (r < r200[:, None, :])
    dv = vel[:, :, None, :] - vel[:, None, :, :]
    v = np.linalg.norm(dv, axis=-1)
    rsj = rs[:, None, :]
    cj = c[:, None, :]
    rho = mj / (4 * math.pi * _g(cj) * r * (r + rsj) ** 2)
    x = r / rsj
    sigma = vmax[:, None, :] * 1.4393 * x ** 0.354 / (1.0 + 1.1756 * x ** 0.725)
    y = v / (math.sqrt(2.0) * sigma)
    integrale = erf(y) - 2.0 * y / math.sqrt(math.pi) * np.exp(-y * y)
    rsi = rs[:, :, None]
    eps = np.where(rsi > 8.0, 2.2 * rsi - 14.0, 0.45 * rsi)
    with np.errstate(divide="ignore", invalid="ignore"):
        modulo = 4 * math.pi * G ** 2 * np.log(r / eps) * mi * rho * integrale / np.maximum(v, 5.0) ** 3
        somma = mi + mj
        quota_i = np.where(attivo, modulo * mj / somma, 0.0)
        quota_j = np.where(attivo, modulo * mi / somma, 0.0)
    return -(dv * quota_i[..., None]).sum(axis=2) + (dv * quota_j[..., None]).sum(axis=1)


def integra(galassie, m, c, pos, vel, mostrate: int = 0):
    """Integra n realizzazioni insieme. Restituisce, per ogni coppia, il tempo di fusione
    (nan se non avviene) e le traiettorie delle prime `mostrate` realizzazioni, relative alla
    Via Lattea (o alla galassia che la contiene dopo una fusione), ogni OGNI_PASSI passi."""
    m = m.copy()
    pos = pos.copy()
    vel = vel.copy()
    n, k = m.shape
    rs, r200, vmax = aloni_nfw(m, c)                          # fissi, come nell'originale
    passi = int(round(DURATA_GYR / PASSO_GYR))
    dt = PASSO_GYR * KPC_PER_KMS_GYR
    esiste = np.ones((n, k), dtype=bool)
    contenitore = np.tile(np.arange(k), (n, 1))               # galassia che contiene ciascuna
    t_coppia = np.full((n, k, k), np.nan)                     # quando due galassie finiscono insieme
    coppie = [(a, b) for a in range(k) for b in range(k) if a > b]
    traiettorie = np.zeros((passi // OGNI_PASSI + 1, mostrate, k, 3), dtype=np.float32) if mostrate else None
    distanza_min = np.full((n, k, k), np.inf)

    def salva(indice):
        if not mostrate:
            return
        sel = np.arange(mostrate)
        p = pos[sel[:, None], contenitore[:mostrate]]
        traiettorie[indice] = (p - p[:, :1, :]).astype(np.float32)

    salva(0)
    acc = _accelerazioni(pos, m) + _attrito(pos, vel, m, c, rs, r200, vmax)
    for passo in range(passi):
        vel += acc * dt / 2
        pos += vel * dt
        acc = _accelerazioni(pos, m) + _attrito(pos, vel, m, c, rs, r200, vmax)
        vel += acc * dt / 2
        fusione = False
        for a, b in coppie:
            d = np.linalg.norm(pos[:, a] - pos[:, b], axis=-1)
            distanza_min[:, a, b] = np.minimum(distanza_min[:, a, b], np.where(esiste[:, a] & esiste[:, b], d, np.inf))
            unisci = esiste[:, a] & esiste[:, b] & (d < SOGLIA_FUSIONE_KPC)
            if not unisci.any():
                continue
            fusione = True
            tiene_a = m[:, a] > m[:, b]
            for tieni, togli, sel in ((a, b, unisci & tiene_a), (b, a, unisci & ~tiene_a)):
                if not sel.any():
                    continue
                mt, mr = m[sel, tieni], m[sel, togli]
                pos[sel, tieni] = (mt[:, None] * pos[sel, tieni] + mr[:, None] * pos[sel, togli]) / (mt + mr)[:, None]
                vel[sel, tieni] = (mt[:, None] * vel[sel, tieni] + mr[:, None] * vel[sel, togli]) / (mt + mr)[:, None]
                m[sel, tieni] = mt + mr
                m[sel, togli] = 0.0
                esiste[sel, togli] = False
                contenitore[sel] = np.where(contenitore[sel] == togli, tieni, contenitore[sel])
        if fusione:
            stesso = contenitore[:, :, None] == contenitore[:, None, :]
            nuove = stesso & np.isnan(t_coppia)
            t_coppia[nuove] = (passo + 1) * PASSO_GYR
        if (passo + 1) % OGNI_PASSI == 0:
            salva((passo + 1) // OGNI_PASSI)

    # tempo di fusione di ogni coppia: il primo passo in cui le due galassie stanno nella stessa
    # (direttamente o attraverso una terza)
    fusioni = {(galassie[b], galassie[a]): t_coppia[:, a, b] for a, b in coppie}
    return {"fusioni": fusioni, "traiettorie": traiettorie, "distanza_min": distanza_min}


def _statistiche(t, n):
    fuse = np.isfinite(t)
    tempi = np.linspace(0.0, DURATA_GYR, 201)
    return {
        "probabilita_10_gyr": float(fuse.sum() / n),
        "probabilita_5_gyr": float((t <= 5.0).sum() / n),
        "tempo_mediano_gyr": float(np.median(t[fuse])) if fuse.any() else None,
        "tempo_16_gyr": float(np.percentile(t[fuse], 16)) if fuse.sum() > 5 else None,
        "tempo_84_gyr": float(np.percentile(t[fuse], 84)) if fuse.sum() > 5 else None,
        "sopravvivenza": [float(1.0 - (t <= x).sum() / n) for x in tempi],
    }


def calcola(insieme: str, variante: str = "gaia_dr3", n: int = CAMPIONI) -> dict:
    """Probabilita', tempi di fusione e traiettorie mostrate per un insieme di galassie."""
    if insieme not in INSIEMI:
        raise ValueError("insieme_sconosciuto")
    if variante not in VARIANTI:
        raise ValueError("variante_sconosciuta")
    galassie, m, c, pos, vel = condizioni_iniziali(insieme, variante, n)
    ris = integra(galassie, m, c, pos, vel, mostrate=min(REALIZZAZIONI_MOSTRATE, n))
    gp, mp, cp, pp, vp = condizioni_iniziali(insieme, variante, piu_probabile=True)
    centrale = integra(gp, mp, cp, pp, vp, mostrate=1)
    coppie = {}
    for (a, b), t in ris["fusioni"].items():
        s = _statistiche(t, n)
        tc = centrale["fusioni"][(a, b)][0]
        s["tempo_piu_probabile_gyr"] = None if math.isnan(tc) else float(tc)
        coppie[f"{a}-{b}"] = s
    ia, ib = galassie.index("MW"), galassie.index("M31")
    mw_m31 = ris["fusioni"][("MW", "M31")]
    fuse_mostrate = np.isfinite(mw_m31[:REALIZZAZIONI_MOSTRATE])
    return {
        "insieme": insieme, "variante": variante, "galassie": list(galassie), "campioni": n,
        "coppie": coppie,
        "distanza_minima_mw_m31_mediana_kpc": float(np.median(ris["distanza_min"][:, max(ia, ib), min(ia, ib)])),
        "fuse_mostrate": fuse_mostrate.tolist(),
        "_traiettorie": ris["traiettorie"], "_centrale": centrale["traiettorie"],
        "oggi": {g: {"pos_kpc": (pp[0, k] - pp[0, 0]).tolist(), "vel_km_s": (vp[0, k] - vp[0, 0]).tolist(),
                     "m200_1e10": float(mp[0, k])} for k, g in enumerate(gp)},
    }


# ---------- risultati salvati nella cartella dei dati ----------
VERSIONE = 1
_risultati = {}
_in_calcolo = set()
_blocco = threading.Lock()


def _file(insieme, variante):
    from . import dati
    return dati.CARTELLA_DATI / "verifiche" / f"gruppo_locale_v{VERSIONE}_{insieme}_{variante}"


def risultato(insieme: str = "mw_m31_m33_lmc", variante: str = "gaia_dr3", attendi: bool = False):
    """Risultato salvato (dizionario senza traiettorie) o None se il calcolo e' in corso."""
    if insieme not in INSIEMI:
        raise ValueError("insieme_sconosciuto")
    if variante not in VARIANTI:
        raise ValueError("variante_sconosciuta")
    chiave = (insieme, variante)
    if chiave in _risultati:
        return _risultati[chiave]
    base = _file(insieme, variante)
    js, npz = base.with_suffix(".json"), base.with_suffix(".npz")
    if js.exists() and npz.exists():
        try:
            _risultati[chiave] = json.loads(js.read_text(encoding="utf-8"))
            return _risultati[chiave]
        except Exception:
            js.unlink(missing_ok=True)

    def lavoro():
        try:
            r = calcola(insieme, variante)
            js.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(npz, traiettorie=r.pop("_traiettorie"), centrale=r.pop("_centrale"))
            js.write_text(json.dumps(r), encoding="utf-8")
            _risultati[chiave] = r
        finally:
            _in_calcolo.discard(chiave)

    if attendi:
        with _blocco:
            mio = chiave not in _in_calcolo
            _in_calcolo.add(chiave)
        if mio:
            lavoro()
        while chiave in _in_calcolo:
            threading.Event().wait(0.5)
        return _risultati.get(chiave)
    with _blocco:
        if chiave not in _in_calcolo:
            _in_calcolo.add(chiave)
            threading.Thread(target=lavoro, daemon=True).start()
    return None


def traiettorie_binario(insieme: str, variante: str) -> bytes:
    """Float32: [centrale (fotogrammi, galassie, 3)] poi [mostrate (fotogrammi, R, galassie, 3)],
    kpc nel sistema galattocentrico di astropy, origine nella Via Lattea."""
    if risultato(insieme, variante) is None:
        raise ValueError("calcolo_in_corso")
    z = np.load(_file(insieme, variante).with_suffix(".npz"))
    centrale = z["centrale"][:, 0]
    return centrale.astype(np.float32).tobytes() + z["traiettorie"].astype(np.float32).tobytes()


def descrizione(insieme: str = "mw_m31_m33_lmc", variante: str = "gaia_dr3") -> dict:
    r = risultato(insieme, variante)
    return {
        "insieme": insieme, "variante": variante, "insiemi": list(INSIEMI), "varianti": list(VARIANTI),
        "in_calcolo": r is None, "risultato": r,
        "osservazioni": OSSERVAZIONI, "fonti": FONTI, "fonte_variante": FONTI_VARIANTI[variante],
        "coordinate": COORDINATE, "riferimento": RIFERIMENTO_SAWALA,
        "parametri": {"troncamento_sigma": TRONCAMENTO_SIGMA, "ammorbidimento_kpc": AMMORBIDIMENTO_KPC,
                      "soglia_fusione_kpc": SOGLIA_FUSIONE_KPC, "durata_gyr": DURATA_GYR, "passo_gyr": PASSO_GYR,
                      "campioni": CAMPIONI, "realizzazioni_mostrate": REALIZZAZIONI_MOSTRATE,
                      "fotogrammi_ogni_gyr": PASSO_GYR * OGNI_PASSI},
        "binario": f"/api/gruppo_locale/{insieme}/{variante}.bin",
    }


def prepara_in_sottofondo():
    """All'avvio: calcola l'insieme completo con le misure di Gaia DR3 (circa un minuto)."""
    threading.Thread(target=lambda: risultato("mw_m31_m33_lmc", "gaia_dr3", attendi=True), daemon=True).start()
