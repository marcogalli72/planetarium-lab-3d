# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Tracce evolutive calcolate con le formule SSE (Single Star Evolution) di Hurley, Pols e Tout
(2000, MNRAS 315, 543): il sostituto aperto delle tracce MIST, che non hanno una licenza di
ridistribuzione (dati.DATI_PROTETTI).

CALCOLO. Le formule e la loro integrazione nel tempo (passo, perdita di massa, fasi) sono quelle
del codice SSE di Hurley, contenuto in COSMIC (Breivik e colleghi 2020, ApJ 898, 71; licenza MIT,
pacchetto cosmic-popsynth 4.3.6). Una stella singola si calcola come un sistema doppio senza
compagna (massa 0, periodo 0), con le impostazioni predefinite di COSMIC: vento windflag 3
(Reimers con eta = 0,5 sul ramo delle giganti, Vassiliadis e Wood sul ramo asintotico, Vink e
colleghi per le stelle calde, perdita delle variabili blu luminose), metallicita' del Sole per i
venti zsun = 0,014. Metallicita' iniziale Z = 0,0142857, la stessa della griglia MIST solare.

INTERVALLO. Le formule sono ricavate dai modelli di Pols e colleghi (1998) fra 0,5 e 50 masse
solari (Hurley e colleghi 2000, sezione 3); il programma le usa da MASSA_MIN a MASSA_MAX, e fuori
da quell'intervallo i valori sono un'estrapolazione delle formule, come gli autori dichiarano
per le masse sotto 0,5.

FORMATO. Ogni traccia ha le colonne delle tracce MIST (mist.COLONNE) piu' la massa del nucleo di
carbonio e ossigeno, il tipo di stella di SSE (kstar) e lo stadio del nucleo (0 idrogeno, 1 elio,
2 carbonio e oltre). Le righe sono punti evolutivi equivalenti: ogni fase di SSE e' ricampionata
con un numero fisso di righe (RIGHE_FASE), uniformi nell'ordine dei passi di SSE, il cui passo si
infittisce dove la stella cambia in fretta; la riga k cade cosi' nella stessa fase, alla stessa
frazione dei passi, per tutte le masse che attraversano le stesse fasi. La traccia si ferma prima
del residuo compatto (stella di neutroni o buco nero, calcolato con Fryer e colleghi 2012 in
collasso.py) oppure dopo FINE_NANA_ANNI di raffreddamento della nana bianca.
"""
import threading
import warnings

import numpy as np

MASSA_MIN = 0.1
MASSA_MAX = 150.0
Z_INIZIALE = 0.0142857
TEMPO_MAX_MYR = 1.0e5            # 100 miliardi di anni: oltre la sequenza principale di 0,4 masse solari
FINE_NANA_ANNI = 1.0e10
FONTE = ("Hurley J. R., Pols O. R., Tout C. A. (2000), MNRAS 315, 543 (formule SSE); "
         "codice SSE in COSMIC 4.3.6, Breivik K. et al. (2020), ApJ 898, 71")

# tipo di stella di SSE (Hurley e colleghi 2000, sezione 1) -> fase nella numerazione di MIST (mist.FASI)
FASE_MIST = {0: 0, 1: 0, 2: 2, 3: 2, 4: 3, 5: 4, 6: 5, 7: 9, 8: 9, 9: 9, 10: 6, 11: 6, 12: 6}
# gruppi di tipi ricampionati insieme e righe per gruppo
GRUPPI = ((0, 1), (2,), (3,), (4,), (5,), (6,), (7,), (8,), (9,), (10, 11, 12))
RIGHE_FASE = {(0, 1): 400, (2,): 100, (3,): 200, (4,): 200, (5,): 100, (6,): 150,
              (7,): 100, (8,): 50, (9,): 50, (10, 11, 12): 100}

_cache = {}
_blocco = threading.Lock()


def _stadio(kstar):
    """0: idrogeno nel nucleo; 1: elio nel nucleo (anche prima dell'accensione); 2: carbonio e oltre."""
    k = np.asarray(kstar)
    return np.where(k <= 1, 0, np.where(np.isin(k, (2, 3, 4, 7)), 1, 2))


def _calcola(masse: list) -> dict:
    """Tracce SSE grezze (ogni passo di COSMIC) per piu' masse in una sola chiamata."""
    from cosmic.evolve import Evolve
    from cosmic.sample.initialbinarytable import InitialBinaryTable
    n = len(masse)
    tab = InitialBinaryTable.InitialBinaries(
        m1=list(masse), m2=[0.0] * n, porb=[0.0] * n, ecc=[0.0] * n, tphysf=[TEMPO_MAX_MYR] * n,
        kstar1=[1] * n, kstar2=[15] * n, metallicity=[Z_INIZIALE] * n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bpp, bcm, _initc, _kick = Evolve.evolve(initialbinarytable=tab, BSEDict={}, fill_in_defaults=True,
                                                timestep_conditions=[["kstar_1<=13", "dtp=0"]],
                                                randomseed=1)
    colonne = ("tphys", "kstar_1", "mass_1", "lum_1", "rad_1", "teff_1", "massc_he_layer_1", "massc_co_layer_1")
    uscita = {}
    for num, gruppo in bcm.groupby("bin_num"):
        # la massa iniziale e' quella della prima riga (ZAMS): si abbina alla massa richiesta
        m0 = float(gruppo["mass_1"].iloc[0])
        chiave = min(masse, key=lambda m: abs(m - m0))
        g = {c: gruppo[c].to_numpy() for c in colonne}
        # stato della stella al momento dell'esplosione (riga della supernova in bpp, tipo prima del
        # residuo): la traccia finisce li', con la massa e il nucleo da cui si calcola il residuo
        sn = bpp[(bpp["bin_num"] == num) & (bpp["evol_type"] == 15) & (bpp["kstar_1"] < 13)]
        if len(sn):
            r = sn.iloc[0]
            g = {c: np.append(v, r[c]) for c, v in g.items()}
        uscita[float(chiave)] = g
    return uscita


def _ricampiona(g: dict) -> dict:
    # in ordine di eta'; a parita' di eta' la riga della supernova prima di quella del residuo
    ordine = np.lexsort((g["kstar_1"] >= 13, g["tphys"]))
    g = {c: v[ordine] for c, v in g.items()}
    k = g["kstar_1"].astype(int)
    eta = g["tphys"] * 1e6
    # fino all'ultimo passo prima del residuo compatto; la nana bianca per FINE_NANA_ANNI
    tieni = k <= 12
    nana = np.where(k >= 10)[0]
    if len(nana):
        tieni &= eta <= eta[nana[0]] + FINE_NANA_ANNI
    # righe ripetute alla stessa eta' (cambi di tipo): resta l'ultima
    idx = np.where(tieni)[0]
    idx = idx[np.append(np.diff(eta[idx]) > 0, True)]
    pezzi = []
    for gruppo in GRUPPI:
        sel = idx[np.isin(k[idx], gruppo)]
        if len(sel) == 0:
            continue
        m = RIGHE_FASE[gruppo]
        if len(sel) == 1:
            pos = np.full(1, float(sel[0]))
        else:
            # uniformi nell'ordine dei passi del gruppo, estremi compresi
            pos = np.interp(np.linspace(0, len(sel) - 1, m), np.arange(len(sel)), sel.astype(float))
        pezzi.append((pos, gruppo))
    righe = np.concatenate([p for p, _ in pezzi])
    base = np.arange(len(eta), dtype=float)

    def col(v):
        return np.interp(righe, base, v)

    # il tipo di ogni riga: quello del gruppo a cui appartiene (il passo piu' vicino puo' essere del gruppo dopo)
    kk = np.concatenate([np.clip(k[np.clip(np.round(p).astype(int), 0, len(k) - 1)], min(gr), max(gr))
                         for p, gr in pezzi])
    massa = col(g["mass_1"])
    co = col(g["massc_co_layer_1"])
    he = co + col(g["massc_he_layer_1"])
    resto = kk >= 10
    he = np.where(resto, massa, he)
    co = np.where(resto, massa, co)
    t = {
        "star_age": col(eta),
        "star_mass": massa,
        "he_core_mass": he,
        "c_core_mass": co,
        "log_L": np.log10(col(g["lum_1"])),
        "log_Teff": np.log10(col(g["teff_1"])),
        "log_R": np.log10(col(g["rad_1"])),
        "phase": np.array([FASE_MIST[int(x)] for x in kk], dtype=float),
        "kstar": kk.astype(float),
    }
    # perdita di massa (masse solari all'anno) fra righe successive; zero dove l'eta' non avanza
    dm, dt = np.diff(t["star_mass"]), np.diff(t["star_age"])
    tasso = np.divide(dm, dt, out=np.zeros_like(dm), where=dt > 0)
    t["star_mdot"] = np.append(tasso, tasso[-1] if len(tasso) else 0.0)
    t["stadio"] = _stadio(kk)
    return t


def tracce(masse) -> dict:
    """Tracce per piu' masse iniziali (masse solari): {massa: traccia}. Le nuove si calcolano insieme."""
    masse = [float(m) for m in masse]
    for m in masse:
        if not MASSA_MIN <= m <= MASSA_MAX:
            raise ValueError("massa_stella_fuori_griglia")
    with _blocco:
        nuove = sorted({m for m in masse if m not in _cache})
        if nuove:
            for m, g in _calcola(nuove).items():
                _cache[m] = _ricampiona(g)
        return {m: _cache[m] for m in masse}


def residui_cosmic(masse, remnantflag: int, m_ns_max: float, rembar_massloss: float) -> dict:
    """Residuo compatto calcolato da COSMIC stesso (per la verifica di collasso.py):
    {massa: {"m_rem", "tipo"}}. remnantflag 4 = Fryer «delayed». rembar_massloss: conversione da massa
    barionica a gravitazionale (0,5: formula quadratica con perdita massima 0,5; -0,1: fattore 0,9)."""
    from cosmic.evolve import Evolve
    from cosmic.sample.initialbinarytable import InitialBinaryTable
    masse = [float(m) for m in masse]
    n = len(masse)
    tab = InitialBinaryTable.InitialBinaries(
        m1=masse, m2=[0.0] * n, porb=[0.0] * n, ecc=[0.0] * n, tphysf=[TEMPO_MAX_MYR] * n,
        kstar1=[1] * n, kstar2=[15] * n, metallicity=[Z_INIZIALE] * n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bpp, _bcm, _initc, _kick = Evolve.evolve(initialbinarytable=tab, fill_in_defaults=True, randomseed=1,
                                                BSEDict={"remnantflag": remnantflag, "mxns": m_ns_max,
                                                         "rembar_massloss": rembar_massloss})
    uscita = {}
    for _num, gruppo in bpp.groupby("bin_num"):
        m0 = float(gruppo["mass_1"].iloc[0])
        chiave = min(masse, key=lambda m: abs(m - m0))
        finale = gruppo[gruppo["kstar_1"].isin([13, 14])]
        if len(finale):
            r = finale.iloc[0]
            uscita[chiave] = {"m_rem": float(r["mass_1"]),
                              "tipo": "buco_nero" if int(r["kstar_1"]) == 14 else "stella_di_neutroni"}
        else:
            uscita[chiave] = {"m_rem": float("nan"), "tipo": "altro"}
    return uscita


class Griglia:
    """Stessa interfaccia di mist.Griglia: masse estreme e traccia(massa)."""
    nome = "sse"
    fonte = FONTE

    def __init__(self):
        self.masse = np.array([MASSA_MIN, MASSA_MAX])

    def traccia(self, massa: float) -> dict:
        t = tracce([massa])[float(massa)]
        return {c: v.copy() for c, v in t.items()}
