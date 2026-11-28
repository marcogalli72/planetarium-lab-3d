# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Esperimento: Gliese 710 attraversa la nube di Oort fra circa 1,3 milioni di anni.

Parte 1, l'incontro. Orbite del Sole e di Gliese 710 integrate con galpy nel potenziale della
Via Lattea di McMillan (2017), lo stesso della vista della Galassia (galassia.py), con la stessa
posizione e lo stesso moto del Sole. Stato della stella da Gaia DR3; incertezze dalla matrice di
covarianza di Gaia (posizione, parallasse, moto proprio) e dall'errore della velocita' radiale,
con 2000 estrazioni: e' il metodo di Bailer-Jones (2022, ApJL 935, L9), che integra le orbite
nel potenziale galattico. Per confronto anche il moto rettilineo dei valori centrali.

Parte 2, le comete. Una nube di prova di comete senza massa intorno al Sole, integrata con
REBOUND (IAS15) mentre Gliese 710 passa sulla traiettoria relativa calcolata nella parte 1.
La nube e' una convenzione dichiarata, non la popolazione reale (che non e' misurata): semiassi
distribuiti in modo uniforme nel logaritmo, orientazioni isotrope, eccentricita' con la
distribuzione termica f(e) = 2e (Jeans 1919), perielio oltre i pianeti. Si misura quante comete
finiscono su orbite che entrano fra i pianeti e quante diventano non legate al Sole. Esclusi:
la marea galattica sulle comete e i pianeti, il cui effetto si stima a parte.
"""
import math
import threading

import numpy as np

UA_KM = 149597870.7
PC_UA = 206264.80624709636
ANNO_S = 365.25 * 86400.0
KM_S_UA_ANNO = ANNO_S / UA_KM

# Gaia DR3 (archivio, tabella gaiadr3.gaia_source), epoca 2016,0; interrogato il 25/11/2026
GLIESE_710 = {
    "nome": "Gliese 710",
    "source_id": 4270814637616488064,
    "ra": 274.96183629691126, "dec": -1.938612759804832,
    "parallax": 52.396292205290564, "pmra": -0.4140637404226508, "pmdec": -0.10847507667730025,
    "radial_velocity": -14.419985,
    "errori": {"ra": 0.015334132, "dec": 0.014946882, "parallax": 0.0171099, "pmra": 0.019432956,
               "pmdec": 0.016565036, "radial_velocity": 0.2563099},   # mas, mas/anno, km/s
    # correlazioni di Gaia nell'ordine ra, dec, parallax, pmra, pmdec
    "correlazioni": {"ra_dec": 0.2816915, "ra_parallax": -0.1523288, "ra_pmra": -0.34672102,
                     "ra_pmdec": -0.18840812, "dec_parallax": -0.32175583, "dec_pmra": -0.19667809,
                     "dec_pmdec": -0.46673808, "parallax_pmra": -0.028242044,
                     "parallax_pmdec": -0.052671976, "pmra_pmdec": 0.34129566},
    "massa_msole": 0.61,
    "fonte_stato": "Gaia DR3 (Gaia Collaboration 2023), sorgente 4270814637616488064",
    "fonte_massa": "Berski & Dybczyński 2016, A&A 595, L10",
}
# riferimento pubblicato (fissato prima del calcolo): Bailer-Jones 2022, ApJL 935, L9, tabella
# in linea della pagina dell'autore; mediana e quantili al 5% e al 95%
RIFERIMENTO = {
    "tph_kanni": (1292.1, 1257.1, 1334.1),
    "dph_pc": (0.0636, 0.0595, 0.0678),
    "vph_km_s": (14.43, 13.98, 14.83),
    "parallasse_corretta_mas": 52.433,
    "fonte": "Bailer-Jones 2022, ApJL 935, L9 (arXiv 2207.06258)",
}
# confronto (non soglia: scelto dopo aver visto il risultato): stessa stella, stessi dati Gaia DR3
CONFRONTO = {
    "tph_kanni": (1290.0, 1260.0, 1330.0),
    "dph_pc": (0.052, 0.048, 0.056),
    "fonte": "de la Fuente Marcos & de la Fuente Marcos 2022, RNAAS (DOI 10.3847/2515-5172/ac7b95)",
}
VERSIONE = 1
ESTRAZIONI = 2000
SEME = 710
ORIZZONTE_ANNI = 2.0e6
PASSO_ANNI = 1000.0              # con il moto quasi rettilineo d^2(t) e' una parabola: il raffinamento e' esatto

# nube di prova (convenzione dichiarata)
NUBE = {"comete": 10000, "a_min_ua": 3000.0, "a_max_ua": 100000.0, "q_min_ua": 50.0, "seme": 1950,
        "q_pianeti_ua": 30.0,          # perielio dentro l'orbita di Nettuno: la cometa entra fra i pianeti
        "q_visibile_ua": 5.0,          # perielio dentro l'orbita di Giove
        "anticipo_anni": 1.5e5}        # la simulazione parte e finisce 150 mila anni prima e dopo il perielio
A_NETTUNO_UA = 30.07
# ammorbidimento della gravita' (convenzione dichiarata): la forza cambia solo entro 0,01 UA da Sole e
# stella; evita che un passaggio a distanza quasi nulla da una massa puntiforme blocchi il passo di IAS15
AMMORBIDIMENTO_UA = 0.01

_cache = {}
_blocco = threading.Lock()


def _covarianza():
    g = GLIESE_710
    nomi = ["ra", "dec", "parallax", "pmra", "pmdec"]
    s = np.array([g["errori"][n] for n in nomi])
    c = np.eye(5)
    for i, a in enumerate(nomi):
        for j, b in enumerate(nomi):
            if i < j:
                c[i, j] = c[j, i] = g["correlazioni"][f"{a}_{b}"]
    return c * np.outer(s, s)


def _estrazioni(n, seme):
    """Stati di Gliese 710 estratti dalle incertezze di Gaia (il primo e' il valore centrale)."""
    g = GLIESE_710
    rng = np.random.default_rng(seme)
    centro = np.array([0.0, 0.0, g["parallax"], g["pmra"], g["pmdec"]])
    x = rng.multivariate_normal(centro, _covarianza(), size=n)
    x[0] = centro
    rv = rng.normal(g["radial_velocity"], g["errori"]["radial_velocity"], size=n)
    rv[0] = g["radial_velocity"]
    mas_gradi = 1 / 3.6e6
    ra = g["ra"] + x[:, 0] * mas_gradi / math.cos(math.radians(g["dec"]))
    dec = g["dec"] + x[:, 1] * mas_gradi
    return np.column_stack([ra, dec, 1.0 / x[:, 2], x[:, 3], x[:, 4], rv])   # distanza in kpc


def _orbite(vxvv):
    """Posizioni (kpc, sistema galattocentrico di galpy) di stelle e Sole sulla griglia dei tempi."""
    from galpy.orbit import Orbit
    from . import galassia as gal
    kw = dict(ro=gal.RO_KPC, vo=gal.VO_KM_S, zo=gal.Z_SOLE_KPC,
              solarmotion=[-gal.MOTO_SOLARE_KM_S[0], *gal.MOTO_SOLARE_KM_S[1:]])
    stelle = Orbit(vxvv, radec=True, **kw)
    sole = Orbit(**kw)
    t_conv = gal.RO_KPC * gal.KM_PER_KPC / gal.VO_KM_S / gal.ANNO_S
    anni = np.arange(0.0, ORIZZONTE_ANNI + PASSO_ANNI / 2, PASSO_ANNI)
    ts = anni / t_conv
    pot = gal.potenziale(1.0)
    stelle.integrate(ts, pot, method="dop853_c")
    sole.integrate(ts, pot, method="dop853_c")

    def xyz(o):
        return np.stack([o.x(ts), o.y(ts), o.z(ts)], axis=-1)

    def vxyz(o):
        return np.stack([o.vx(ts), o.vy(ts), o.vz(ts)], axis=-1)

    return anni, xyz(stelle), xyz(sole), vxyz(stelle), vxyz(sole)


def _minimo(anni, d):
    """Minimo della distanza sui campioni, raffinato con la parabola per i tre punti intorno."""
    k = int(np.argmin(d))
    if 0 < k < len(d) - 1:
        y0, y1, y2 = d[k - 1] ** 2, d[k] ** 2, d[k + 1] ** 2
        den = y0 - 2 * y1 + y2
        s = 0.5 * (y0 - y2) / den if den > 0 else 0.0
        return anni[k] + s * (anni[1] - anni[0]), math.sqrt(max(y1 - 0.25 * (y0 - y2) * s, 0.0)), k
    return anni[k], d[k], k


def incontro() -> dict:
    """Perielio di Gliese 710 rispetto al Sole: valore centrale, distribuzione e moto rettilineo."""
    with _blocco:
        if "incontro" in _cache:
            return _cache["incontro"]
    if _file().exists():
        comete()
        return _cache["incontro"]
    vxvv = _estrazioni(ESTRAZIONI, SEME)
    anni, xs, xsole, vs, vsole = _orbite(vxvv)
    rel = (xs - xsole[None]) * 1000.0                           # pc
    vrel = vs - vsole[None]                                      # km/s
    d = np.linalg.norm(rel, axis=-1)
    tph = np.empty(len(vxvv))
    dph = np.empty(len(vxvv))
    vph = np.empty(len(vxvv))
    kk = np.empty(len(vxvv), dtype=int)
    for i in range(len(vxvv)):
        tph[i], dph[i], kk[i] = _minimo(anni, d[i])
        vph[i] = np.linalg.norm(vrel[i, kk[i]])
    # moto rettilineo dei valori centrali: r(t) = r0 + v0 t
    r0 = rel[0, 0] * PC_UA
    v0 = vrel[0, 0] * KM_S_UA_ANNO
    t_lin = -float(r0 @ v0) / float(v0 @ v0)
    d_lin = float(np.linalg.norm(r0 + v0 * t_lin)) / PC_UA
    # traiettoria relativa centrale intorno al perielio, per la simulazione delle comete
    # (assi galattici: x verso il centro della Galassia, z verso il polo nord galattico)
    c = kk[0]
    finestra = int(NUBE["anticipo_anni"] / PASSO_ANNI)
    sel = slice(max(c - finestra, 0), min(c + finestra + 1, len(anni)))
    q = lambda v: [float(np.quantile(v, 0.05)), float(np.quantile(v, 0.5)), float(np.quantile(v, 0.95))]
    istogramma, bordi = np.histogram(dph, bins=40)
    uscita = {
        "estrazioni": int(len(vxvv)),
        "centrale": {"tph_kanni": float(tph[0] / 1e3), "dph_pc": float(dph[0]), "dph_ua": float(dph[0] * PC_UA),
                     "vph_km_s": float(vph[0])},
        "tph_kanni": [x / 1e3 for x in q(tph)],
        "dph_pc": q(dph),
        "vph_km_s": q(vph),
        "lineare": {"tph_kanni": t_lin / 1e3, "dph_pc": d_lin},
        "istogramma_dph": {"conteggi": istogramma.tolist(), "bordi_pc": bordi.tolist()},
        "traiettoria": {"anni": anni[sel].tolist(), "rel_pc": rel[0, sel].tolist(), "vrel_km_s": vrel[0, sel].tolist()},
        "distanza_oggi_pc": float(d[0, 0]),
    }
    with _blocco:
        _cache["incontro"] = uscita
    return uscita


def _nube(n, seme):
    """Elementi della nube di prova (UA, radianti)."""
    nb = NUBE
    rng = np.random.default_rng(seme)
    a = np.exp(rng.uniform(math.log(nb["a_min_ua"]), math.log(nb["a_max_ua"]), size=4 * n))
    e = np.sqrt(rng.uniform(0, 1, size=4 * n))                   # f(e) = 2e
    ok = a * (1 - e) >= nb["q_min_ua"]
    a, e = a[ok][:n], e[ok][:n]
    inc = np.arccos(rng.uniform(-1, 1, size=n))
    nodo = rng.uniform(0, 2 * math.pi, size=n)
    peri = rng.uniform(0, 2 * math.pi, size=n)
    M = rng.uniform(0, 2 * math.pi, size=n)
    return a, e, inc, nodo, peri, M


def _file():
    from . import dati
    return dati.CARTELLA_DATI / "verifiche" / f"gliese710_v{VERSIONE}.json"


def comete() -> dict:
    """Effetto del passaggio sulla nube di prova, con REBOUND (circa un minuto, poi su disco)."""
    import json
    with _blocco:
        if "comete" in _cache:
            return _cache["comete"]
    f = _file()
    if f.exists():
        salvato = json.loads(f.read_text(encoding="utf-8"))
        with _blocco:
            _cache["incontro"] = salvato["incontro"]
            _cache["comete"] = salvato["comete"]
        return salvato["comete"]
    import rebound
    inc_ = incontro()
    tr = inc_["traiettoria"]
    nb = NUBE
    a, e, inc, nodo, peri, M = _nube(nb["comete"], nb["seme"])
    sim = rebound.Simulation()
    sim.units = ("yr", "AU", "Msun")
    sim.integrator = "ias15"
    sim.softening = AMMORBIDIMENTO_UA
    sim.add(m=1.0)
    r0 = np.array(tr["rel_pc"][0]) * PC_UA
    v0 = np.array(tr["vrel_km_s"][0]) * KM_S_UA_ANNO
    sim.add(m=GLIESE_710["massa_msole"], x=r0[0], y=r0[1], z=r0[2], vx=v0[0], vy=v0[1], vz=v0[2])
    sim.N_active = 2
    sole = sim.particles[0]
    for k in range(len(a)):
        sim.add(primary=sole, m=0.0, a=a[k], e=e[k], inc=inc[k], Omega=nodo[k], omega=peri[k], M=M[k])
        sim.particles[-1].name = str(k)
    sim.move_to_com()
    durata = tr["anni"][-1] - tr["anni"][0]
    # al perielio della stella: posizioni delle comete e della stella nel piano della traiettoria
    # (asse x lungo il moto della stella, asse y verso il Sole dal punto di perielio)
    asse1 = v0 / np.linalg.norm(v0)
    nrm = np.cross(r0, v0); nrm /= np.linalg.norm(nrm)
    asse2 = np.cross(nrm, asse1)
    n = len(a)

    def per_cometa():
        # cometa (indice da 0) -> particella
        return {int(q.name): q for q in sim.particles[2:]}

    sim.integrate(inc_["centrale"]["tph_kanni"] * 1e3 - tr["anni"][0])
    s0 = sim.particles[0]

    def piano(q):
        d = np.array([q.x - s0.x, q.y - s0.y, q.z - s0.z])
        return [float(d @ asse1), float(d @ asse2)]
    stella_xy = piano(sim.particles[1])
    xy = np.full((n, 2), np.nan)
    for k, q in per_cometa().items():
        xy[k] = piano(q)
    sim.integrate(durata)
    # elementi dopo il passaggio, rispetto al Sole
    sole = sim.particles[0]
    a2 = np.full(n, np.nan); e2 = np.full(n, np.nan); q2 = np.full(n, np.nan)
    for k, q in per_cometa().items():
        o = q.orbit(primary=sole)
        a2[k], e2[k] = o.a, o.e
        q2[k] = o.a * (1 - o.e)      # vale anche per le orbite aperte (a < 0, e > 1)
    if not np.isfinite(q2).all():
        raise ValueError("calcolo_non_riuscito")
    q1 = a * (1 - e)
    presenti = np.isfinite(q2)
    legate = presenti & (e2 < 1)
    variazione = np.abs(q2 - q1) / q1
    v_ok = variazione[presenti]
    bordi = np.logspace(-4, 0, 33)
    conteggi, _ = np.histogram(np.clip(v_ok, bordi[0], bordi[-1] * 0.999), bordi)
    # stima dell'effetto sui pianeti: variazione di velocita' di marea su Nettuno nell'approssimazione
    # impulsiva, dv = 2 G M a / (b^2 v)
    b_ua = inc_["centrale"]["dph_ua"]
    v_ua_anno = inc_["centrale"]["vph_km_s"] * KM_S_UA_ANNO
    G = 4 * math.pi ** 2
    dv_nettuno = 2 * G * GLIESE_710["massa_msole"] * A_NETTUNO_UA / (b_ua ** 2 * v_ua_anno)
    v_nettuno = math.sqrt(G / A_NETTUNO_UA)
    uscita = {
        "comete": int(n),
        "nube": nb,
        "durata_anni": durata,
        "entrano_fra_pianeti": int(np.sum(legate & (q2 < nb["q_pianeti_ua"]))),
        "entrano_dentro_giove": int(np.sum(legate & (q2 < nb["q_visibile_ua"]))),
        "non_legate": int(np.sum(presenti & ~legate)),
        "variazione_q": [float(x) for x in np.quantile(v_ok, [0.5, 0.9, 0.99])],
        "variazione_q_massima": float(v_ok.max()),
        "istogramma_variazione": {"bordi": bordi.tolist(), "conteggi": conteggi.tolist()},
        "q_minimo_dopo_ua": float(q2[legate].min()),
        # disegno: stella e comete al perielio della stella, in migliaia di UA; variazione relativa di q
        "piano_stella_kua": [round(x / 1e3, 2) for x in stella_xy],
        "piano_comete_kua": [[round(x / 1e3, 1), round(y / 1e3, 1)] for (x, y), ok in zip(xy, presenti) if ok],
        "piano_variazione": [round(float(x), 4) for x, ok in zip(variazione, presenti) if ok],
        "nettuno_dv_km_s": dv_nettuno / KM_S_UA_ANNO, "nettuno_v_km_s": v_nettuno / KM_S_UA_ANNO,
        "nettuno_dv_relativa": dv_nettuno / v_nettuno,
        "metodo": "REBOUND IAS15; Sole e Gliese 710 sulla traiettoria relativa di galpy, comete senza massa; ammorbidimento 0,01 UA; senza marea galattica",
    }
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"incontro": inc_, "comete": uscita}), encoding="utf-8")
    with _blocco:
        _cache["comete"] = uscita
    return uscita


_thread = None


def _calcola():
    try:
        comete()
    except Exception as e:          # l'errore si riporta alla richiesta successiva
        with _blocco:
            _cache["errore"] = str(e)


def descrizione() -> dict:
    """Risultati completi; finche' il calcolo (qualche minuto, la prima volta) e' in corso,
    solo {"in_corso": true}."""
    global _thread
    with _blocco:
        pronto = "comete" in _cache
        errore = _cache.pop("errore", None)
    if errore:
        raise ValueError("calcolo_non_riuscito")
    if not pronto and not _file().exists():
        with _blocco:
            if _thread is None or not _thread.is_alive():
                _thread = threading.Thread(target=_calcola, daemon=True)
                _thread.start()
        return {"tipo": "gliese710", "in_corso": True}
    i = incontro()
    c = comete()
    return {"tipo": "gliese710", "stella": {k: GLIESE_710[k] for k in ("nome", "source_id", "ra", "dec", "parallax",
                                                                     "pmra", "pmdec", "radial_velocity", "massa_msole",
                                                                     "fonte_stato", "fonte_massa")},
            "incontro": {k: v for k, v in i.items() if k != "traiettoria"}, "comete": c, "riferimento": RIFERIMENTO,
            "confronto": CONFRONTO, "in_corso": False}


def verifica() -> dict:
    """Mediane della distanza e del tempo del perielio dentro gli intervalli al 90% pubblicati."""
    i = incontro()
    r = RIFERIMENTO
    d = i["dph_pc"][1]
    t = i["tph_kanni"][1]
    return {"nome": "gliese710_bailer_jones", "fonte": r["fonte"],
            "dph_pc": i["dph_pc"], "tph_kanni": i["tph_kanni"], "vph_km_s": i["vph_km_s"],
            "dph_rif_pc": r["dph_pc"], "tph_rif_kanni": r["tph_kanni"], "vph_rif_km_s": r["vph_km_s"],
            "lineare": i["lineare"], "estrazioni": i["estrazioni"], "confronto": CONFRONTO,
            "superata": r["dph_pc"][1] <= d <= r["dph_pc"][2] and r["tph_kanni"][1] <= t <= r["tph_kanni"][2]}
