# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Dalla stella al buco nero: evoluzione di una stella massiccia con le tracce MIST e residuo del
collasso del nucleo con la prescrizione di Fryer e colleghi (2012, ApJ 749, 91).

EVOLUZIONE. Tracce MIST v1.2 a metallicita' solare (Choi e colleghi 2016; Dotter 2016), dalla
nascita alla fine della combustione del carbonio nel nucleo (punto evolutivo equivalente 808,
l'ultimo delle tracce delle stelle massicce). Da 9 masse solari in su tutte le tracce della
griglia arrivano li' con il centro non degenere, salvo tre (38, 40 e 50 masse solari) che si
fermano durante la combustione dell'elio e non si usano: per una massa intermedia si interpola
riga per riga in log(massa) fra le due tracce complete piu' vicine, come in mist.py. Dopo la
combustione del carbonio restano le combustioni di neon, ossigeno e silicio, che le tracce non
contengono; la massa della stella e quella del nucleo di carbonio e ossigeno si prendono
all'ultima riga.

RESIDUO. Prescrizioni «rapid» e «delayed» di Fryer e colleghi (2012), sez. 4.2 e 4.3, in
funzione della massa del nucleo di carbonio e ossigeno M_CO (colonna c_core_mass di MIST) e
della massa della stella prima dell'esplosione M:
- rapid (eq. 15 e 16): M_proto = 1,0; M_fb = 0,2 per M_CO < 2,5; 0,286 M_CO − 0,514 per
  2,5 <= M_CO < 6; f_fb = 1 per 6 <= M_CO < 7; f_fb = a1 M_CO + b1 per 7 <= M_CO < 11 con
  a1 = 0,25 − 1,275/(M − M_proto) e b1 = −11 a1 + 1; f_fb = 1 per M_CO >= 11;
- delayed (eq. 18 e 19): M_proto = 1,2, 1,3, 1,4 o 1,6 secondo M_CO (soglie 3,5, 6 e 11);
  M_fb = 0,2 per M_CO < 2,5; 0,5 M_CO − 1,05 per 2,5 <= M_CO < 3,5; f_fb = a2 M_CO + b2 per
  3,5 <= M_CO < 11 con a2 = 0,133 − 0,093/(M − M_proto) e b2 = −11 a2 + 1; f_fb = 1 oltre;
- dove e' dato f_fb, M_fb = f_fb (M − M_proto); massa barionica M_rem,bar = M_proto + M_fb
  (eq. 17 e 20);
- massa gravitazionale: stella di neutroni M_rem,bar − M_rem = 0,075 M_rem^2 (eq. 13), buco
  nero M_rem = 0,9 M_rem,bar (eq. 14); massa massima di una stella di neutroni 2,5 masse solari
  (sez. 4). Lettura dichiarata: si calcola prima la massa della stella di neutroni; se supera
  2,5 masse solari il residuo e' un buco nero e vale la seconda formula.

SENZA MIST. Le tracce MIST sono un dato protetto (dati.DATI_PROTETTI): se non sono installate,
l'evoluzione si calcola con le formule SSE (sse.py) da MASSA_MIN_MASSICCE a sse.MASSA_MAX masse
solari, fino all'ultimo passo prima del residuo compatto; M_CO e' la massa del nucleo di carbonio
e ossigeno di SSE a quel passo, e lo stadio del nucleo si deduce dal tipo di stella di SSE.

VERIFICA CON SSE: il residuo calcolato qui con Fryer e colleghi contro quello che COSMIC calcola da
se' (assign_remnant.f), sullo stesso stato della stella all'esplosione, per sei masse (15, 20, 30,
60, 100 e 150 masse solari): stesso tipo di residuo e scarto relativo entro il 5%, soglia fissata
prima. Si confronta solo la prescrizione «delayed» (remnantflag 4), con massa massima della stella
di neutroni 2,5 e con la conversione da massa barionica a gravitazionale uguale alla nostra:
formula quadratica per le stelle di neutroni (rembar_massloss 0,5, il valore predefinito, mai
raggiunto da queste masse), fattore 0,9 per i buchi neri (rembar_massloss -0,1); il tipo atteso e'
quello calcolato qui. «Rapid» non si confronta: COSMIC usa la massa del protonucleo 1,1 di
Giacobbo e Mapelli (2020) invece di 1,0. Una prima versione di questa verifica, fissata prima del
calcolo, confrontava anche «rapid» e non teneva conto della conversione: non era superata, e la
lettura del sorgente di COSMIC ne ha mostrato la causa.

VERIFICA CON MIST (criterio fissato prima del calcolo): l'interpolazione fra le tracce non deve cambiare
il risultato. Per 15, 20, 30, 60, 100 e 150 masse solari si toglie la traccia della griglia, la
si ricostruisce interpolando le due tracce complete vicine e si confronta la massa del residuo
con quella della traccia vera, con entrambe le prescrizioni: scarto relativo entro il 5%.
"""
import math

import numpy as np

from . import dati, mist, sse
from .evoluzione import colore_corpo_nero

EEP_FINE = 808
M_NS_MAX = 2.5
G_SI = 6.67430e-11
C_M_S = 299792458.0
M_SOLE_KG = 1.988409870698051e30
MOTORI = ("rapid", "delayed")
MASSE_VERIFICA = (15.0, 20.0, 30.0, 60.0, 100.0, 150.0)
SOGLIA_VERIFICA = 0.05
FONTE_FRYER = "Fryer C. L. et al. (2012), ApJ 749, 91"
FONTE_MIST = "Choi J. et al. (2016), ApJ 823, 102; Dotter A. (2016), ApJS 222, 8"

_griglia = None


def azzera():
    global _griglia
    _griglia = None


def disponibile() -> bool:
    """Sempre vero: tracce MIST se installate, altrimenti formule SSE."""
    return True


def modello() -> str:
    return "mist" if dati.disponibile("mist_massicce_feh0.npz") else "sse"


def fonte_evoluzione() -> str:
    return FONTE_MIST if modello() == "mist" else sse.FONTE


def estremi() -> tuple:
    """Masse iniziali minima e massima dell'esperimento con il modello in uso."""
    if modello() == "sse":
        return mist.MASSA_MIN_MASSICCE, sse.MASSA_MAX
    g = _carica()
    return float(g["masse"][0]), float(g["masse"][-1])


def _carica():
    global _griglia
    if _griglia is None:
        z = np.load(dati.percorso("mist_massicce_feh0.npz"))
        colonne = [str(c) for c in z["colonne"]]
        masse, inizi, righe = z["masse"], z["inizi"], z["righe"]
        tracce = {}
        for k, m in enumerate(masse):
            r = righe[inizi[k]:inizi[k + 1]]
            if len(r) >= EEP_FINE:
                tracce[float(m)] = {c: r[:EEP_FINE, j] for j, c in enumerate(colonne)}
        _griglia = {"masse": np.array(sorted(tracce)), "tracce": tracce,
                    "incomplete": [float(m) for m in masse if float(m) not in tracce]}
    return _griglia


def traccia(massa: float, escludi: float | None = None) -> dict:
    """Traccia per una massa iniziale qualsiasi: SSE, oppure MIST (EEP_FINE righe) fra le tracce complete."""
    if modello() == "sse":
        lo, hi = estremi()
        if not lo <= massa <= hi:
            raise ValueError("massa_fuori_griglia")
        return sse.Griglia().traccia(massa)
    g = _carica()
    masse = g["masse"] if escludi is None else g["masse"][g["masse"] != escludi]
    if not masse[0] <= massa <= masse[-1]:
        raise ValueError("massa_fuori_griglia")
    if massa in g["tracce"] and massa != escludi:
        return dict(g["tracce"][massa])
    k = int(np.searchsorted(masse, massa))
    A, B = g["tracce"][float(masse[k - 1])], g["tracce"][float(masse[k])]
    x = (math.log10(massa) - math.log10(masse[k - 1])) / (math.log10(masse[k]) - math.log10(masse[k - 1]))
    t = {}
    for c in A:
        if c == "star_age":
            t[c] = 10 ** ((1 - x) * np.log10(A[c]) + x * np.log10(B[c]))
        elif c == "phase":
            t[c] = A[c] if x < 0.5 else B[c]
        else:
            t[c] = (1 - x) * A[c] + x * B[c]
    return t


def residuo(m_co: float, m_fin: float, motore: str) -> dict:
    """Massa del residuo (Fryer e colleghi 2012) dal nucleo di carbonio e ossigeno e dalla massa finale."""
    if motore not in MOTORI:
        raise ValueError("motore_sconosciuto")
    f_fb = None
    if motore == "rapid":
        m_proto = 1.0
        if m_co < 2.5:
            m_fb = 0.2
        elif m_co < 6.0:
            m_fb = 0.286 * m_co - 0.514
        elif m_co < 7.0:
            f_fb = 1.0
        elif m_co < 11.0:
            a1 = 0.25 - 1.275 / (m_fin - m_proto)
            f_fb = a1 * m_co + (-11 * a1 + 1)
        else:
            f_fb = 1.0
    else:
        m_proto = 1.2 if m_co < 3.5 else 1.3 if m_co < 6.0 else 1.4 if m_co < 11.0 else 1.6
        if m_co < 2.5:
            m_fb = 0.2
        elif m_co < 3.5:
            m_fb = 0.5 * m_co - 1.05
        elif m_co < 11.0:
            a2 = 0.133 - 0.093 / (m_fin - m_proto)
            f_fb = a2 * m_co + (-11 * a2 + 1)
        else:
            f_fb = 1.0
    if f_fb is not None:
        m_fb = f_fb * (m_fin - m_proto)
    m_bar = m_proto + m_fb
    m_ns = (-1 + math.sqrt(1 + 0.3 * m_bar)) / 0.15      # M_bar − M = 0,075 M^2
    buco_nero = m_ns > M_NS_MAX
    m_rem = 0.9 * m_bar if buco_nero else m_ns
    return {"motore": motore, "m_proto": m_proto, "m_fb": m_fb, "f_fb": f_fb, "m_rem_bar": m_bar, "m_rem": m_rem,
            "tipo": "buco_nero" if buco_nero else "stella_di_neutroni",
            "espulsa": max(0.0, m_fin - m_bar),
            "raggio_schwarzschild_km": 2 * G_SI * m_rem * M_SOLE_KG / C_M_S ** 2 / 1000 if buco_nero else None}


def _stadio(h1, he4):
    return np.where(h1 > 1e-4, 0, np.where(he4 > 1e-4, 1, 2))   # idrogeno, elio, carbonio nel nucleo


def esperimento(massa: float, motore: str = "rapid") -> dict:
    t = traccia(float(massa))
    m_fin, m_co = float(t["star_mass"][-1]), float(t["c_core_mass"][-1])
    # colore del corpo nero per riga, con una tabella in log(Teff) per non ricalcolarlo 808 volte
    lt = t["log_Teff"]
    tab = np.linspace(lt.min(), lt.max(), 64) if lt.max() > lt.min() else np.array([lt.min()])
    colori_tab = [colore_corpo_nero(10 ** x) for x in tab]
    colori = [colori_tab[int(np.argmin(np.abs(tab - x)))] for x in lt]
    return {
        "tipo": "collasso", "massa_iniziale": float(massa), "motore": motore,
        "traccia": {"eta_anni": t["star_age"].tolist(), "massa": t["star_mass"].tolist(), "log_L": t["log_L"].tolist(),
                    "log_Teff": lt.tolist(), "log_R": t["log_R"].tolist(), "nucleo_he": t["he_core_mass"].tolist(),
                    "nucleo_co": t["c_core_mass"].tolist(),
                    "stadio": (t["stadio"] if "stadio" in t else _stadio(t["center_h1"], t["center_he4"])).tolist(),
                    "wolf_rayet": (t["phase"] == 9).tolist(), "colore": colori},
        "finale": {"massa": m_fin, "nucleo_co": m_co, "nucleo_he": float(t["he_core_mass"][-1]),
                   "eta_anni": float(t["star_age"][-1])},
        "residuo": residuo(m_co, m_fin, motore),
        "residui_altro_motore": residuo(m_co, m_fin, "delayed" if motore == "rapid" else "rapid"),
        "fonte_mist": fonte_evoluzione(), "fonte_residuo": FONTE_FRYER, "modello": modello(),
    }


def curva() -> dict:
    """Massa del residuo in funzione della massa iniziale, sulle tracce complete della griglia
    (con SSE: 41 masse in progressione geometrica fra gli estremi)."""
    if modello() == "sse":
        lo, hi = estremi()
        masse = [round(float(m), 3) for m in np.geomspace(lo, hi, 41)]
        tracce, incomplete = sse.tracce(masse), []
    else:
        g = _carica()
        masse, tracce, incomplete = [float(m) for m in g["masse"]], g["tracce"], g["incomplete"]
    punti = []
    for m in masse:
        t = tracce[float(m)]
        m_fin, m_co = float(t["star_mass"][-1]), float(t["c_core_mass"][-1])
        punti.append({"massa_iniziale": float(m), "massa_finale": m_fin, "nucleo_co": m_co,
                      **{k: residuo(m_co, m_fin, k) for k in MOTORI}})
    return {"punti": punti, "incomplete": incomplete, "massa_min": float(masse[0]),
            "massa_max": float(masse[-1]), "m_ns_max": M_NS_MAX, "modello": modello()}


def descrizione(msg: dict) -> dict:
    massa = float(msg.get("massa", 25.0))
    motore = msg.get("motore", "rapid")
    lo, hi = estremi()
    if not lo <= massa <= hi:
        raise ValueError("massa_fuori_griglia")
    d = esperimento(massa, motore)
    if msg.get("curva"):
        d["curva"] = curva()
    return d


def verifica() -> dict:
    if modello() == "sse":
        return verifica_sse()
    g = _carica()
    righe = []
    for m in MASSE_VERIFICA:
        vera = g["tracce"][m]
        rico = traccia(m, escludi=m)
        for motore in MOTORI:
            a = residuo(float(vera["c_core_mass"][-1]), float(vera["star_mass"][-1]), motore)
            b = residuo(float(rico["c_core_mass"][-1]), float(rico["star_mass"][-1]), motore)
            righe.append({"massa": m, "motore": motore, "vera": a["m_rem"], "interpolata": b["m_rem"],
                          "tipo_vera": a["tipo"], "tipo_interpolata": b["tipo"],
                          "scarto_relativo": (b["m_rem"] - a["m_rem"]) / a["m_rem"]})
    return {"superata": all(abs(r["scarto_relativo"]) <= SOGLIA_VERIFICA and r["tipo_vera"] == r["tipo_interpolata"]
                            for r in righe),
            "righe": righe, "soglia": SOGLIA_VERIFICA, "fonte": f"{FONTE_FRYER}; {FONTE_MIST}"}


MASSE_VERIFICA_SSE = (15.0, 20.0, 30.0, 60.0, 100.0, 150.0)


def verifica_sse() -> dict:
    """Residuo di Fryer e colleghi calcolato qui contro quello calcolato da COSMIC (stesse prescrizioni)."""
    tracce = sse.tracce(MASSE_VERIFICA_SSE)
    cosmic = {"stella_di_neutroni": sse.residui_cosmic(MASSE_VERIFICA_SSE, 4, M_NS_MAX, 0.5),
              "buco_nero": sse.residui_cosmic(MASSE_VERIFICA_SSE, 4, M_NS_MAX, -0.1)}
    righe = []
    for m in MASSE_VERIFICA_SSE:
        t = tracce[m]
        a = residuo(float(t["c_core_mass"][-1]), float(t["star_mass"][-1]), "delayed")
        b = cosmic[a["tipo"]][m]
        righe.append({"massa": m, "motore": "delayed", "vera": b["m_rem"], "interpolata": a["m_rem"],
                      "tipo_vera": b["tipo"], "tipo_interpolata": a["tipo"],
                      "scarto_relativo": (a["m_rem"] - b["m_rem"]) / b["m_rem"]})
    return {"superata": all(abs(r["scarto_relativo"]) <= SOGLIA_VERIFICA and r["tipo_vera"] == r["tipo_interpolata"]
                            for r in righe),
            "righe": righe, "soglia": SOGLIA_VERIFICA, "modello": "sse",
            "fonte": f"{FONTE_FRYER}; {sse.FONTE}"}
