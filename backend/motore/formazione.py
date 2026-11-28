# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Dalla nebulosa alle stelle: versione illustrativa guidata da grandezze fisiche pubblicate.

COSA E' CALCOLATO E COSA E' ILLUSTRATIVO. Si dichiara parte per parte.

NUBE (calcolata). Sfera omogenea di gas molecolare con massa M, temperatura T e densita' numerica
di molecole di idrogeno n(H2). Densita' di massa rho = mu_H2 m_H n(H2) con mu_H2 = 2,8 (massa per
molecola di idrogeno, elio compreso; Kauffmann e colleghi 2008, A&A 487, 993, appendice A). Raggio
R = (3M / (4 pi rho))^(1/3).
- Massa di Jeans M_J = (5 k T / (G mu m_H))^(3/2) (3 / (4 pi rho))^(1/2) (Carroll e Ostlie,
  An Introduction to Modern Astrophysics, sez. 12.2), con mu = 2,37 per particella libera, il
  valore che regola la pressione termica (Kauffmann e colleghi 2008). Se M < M_J la nube e'
  stabile secondo il criterio di Jeans e l'esperimento non forma stelle.
- Tempo di caduta libera t_ff = (3 pi / (32 G rho))^(1/2) (Carroll e Ostlie, stesso capitolo).
- Contrazione: soluzione esatta del collasso senza pressione di una sfera omogenea in quiete,
  r = R cos^2(b) con b + sin(b) cos(b) = (pi/2) t / t_ff. E' un modello: una nube vera si
  frammenta e non arriva a un punto; serve a dare la scala dei tempi.

STELLE (campionate). Funzione iniziale di massa di Kroupa (2001, MNRAS 322, 231): xi(m) ~ m^-1,3
fra 0,08 e 0,5 masse solari e m^-2,3 sopra 0,5. Si campiona fra 0,1 masse solari (la massa minima
delle tracce MIST) e 150 masse solari (limite superiore di Figer 2005, Nature 434, 192), finche' la
massa delle stelle nate raggiunge eps M, con eps l'efficienza di formazione stellare scelta (Evans
e colleghi 2009, ApJS 181, 321: fra il 3 e il 6% nelle nubi vicine, fra il 15 e il 30% se la formazione continuasse
per 10 milioni di anni). L'efficienza si riferisce alle stelle da 0,1 masse solari in su.

EVOLUZIONE (calcolata). Ogni stella segue la traccia MIST v1.2 a metallicita' solare della sua massa
arrotondata a due cifre significative, dalla pre-sequenza principale in poi:
- sotto 9 masse solari la traccia della griglia completa (mist.py): fra due masse vicine si
  interpola riga per riga se le due tracce hanno la stessa lunghezza, altrimenti si usa la piu'
  vicina; se l'ultima fase e' quella di nana bianca la stella diventa una nana bianca della massa
  dell'ultima riga, che resta all'ultimo punto calcolato (il raffreddamento successivo non e'
  nelle tracce); se la traccia si ferma prima (alcune tracce fra 5,8 e 9 masse solari si fermano
  nei pulsi termici, quelle sotto 0,6 masse solari durano piu' dell'eta' dell'universo) l'esito
  non e' calcolato;
- da 9 masse solari la traccia delle stelle massicce fino alla fine della combustione del
  carbonio e il residuo di Fryer e colleghi (2012) con la prescrizione scelta (collasso.py).

SENZA MIST (dato protetto, dati.DATI_PROTETTI): ogni stella segue la traccia calcolata con le formule
SSE (sse.py) della sua massa arrotondata, dalla sequenza principale di eta' zero in poi (SSE non ha la
pre-sequenza); sotto 9 masse solari l'esito e' la nana bianca se la traccia vi arriva, da 9 in su il
residuo di Fryer e colleghi dal nucleo di carbonio e ossigeno di SSE, come per MIST.

ILLUSTRATIVO (dichiarato). I tempi di nascita sono uniformi entro un tempo di caduta libera; le
posizioni sono casuali entro il raggio che la nube ha alla nascita della stella e poi restano
ferme; il gas residuo non e' simulato e nel disegno svanisce; nell'animazione compare un
campione di stelle (tutte quelle da 8 masse solari in su e una scelta casuale delle altre),
mentre i conteggi valgono per tutte.

VERIFICA (criteri fissati prima del calcolo).
1. Campionatore della funzione di massa: 2 000 000 di masse con seme fisso; la massa media deve
   stare entro l'1% dell'integrale esatto e la frazione di stelle sopra 8 masse solari entro il 5%
   del valore esatto.
2. Caduta libera: la soluzione parametrica contro l'integrazione numerica di r'' = -G M / r^2
   (passo adattivo, tolleranza relativa 1e-11) fino a 0,99 t_ff: scarto relativo su r entro 1e-6.
"""
import math

import numpy as np

from . import collasso, evoluzione, mist, sse

G = 6.67430e-11                    # CODATA 2018
K_B = 1.380649e-23                 # CODATA 2018 (esatta)
M_H = 1.6735575e-27                # massa dell'atomo di idrogeno (1,007825 u)
M_SOLE = evoluzione.M_SOLE_KG
PC_M = 3.0856775814913673e16       # IAU 2015 B2
ANNO_S = evoluzione.ANNO_S
MU_H2 = 2.8
MU_PARTICELLA = 2.37

ALFA = (1.3, 2.3)                  # Kroupa 2001, pendenze sopra 0,08 masse solari
M_ROTTURA = 0.5
M_MIN = 0.1
M_MAX = 150.0
M_SOGLIA_MASSICCE = mist.MASSA_MIN_MASSICCE   # 9 masse solari
M_ANIMAZIONE = 8.0
MAX_ANIMAZIONE = 1000
RIGHE_DISEGNO = 160
N_LINEARI = 60
N_LOGARITMICI = 240

LIMITI = {"massa": (1e2, 1e5), "temperatura": (10.0, 100.0), "densita": (1e1, 1e5), "efficienza": (0.01, 0.3)}
DURATE = (1e7, 1e8, 1e9, 1e10)

FONTI = {
    "kroupa": "Kroupa P. (2001), MNRAS 322, 231",
    "figer": "Figer D. F. (2005), Nature 434, 192",
    "evans": "Evans N. J. II et al. (2009), ApJS 181, 321",
    "kauffmann": "Kauffmann J. et al. (2008), A&A 487, 993",
    "jeans": "Carroll B. W., Ostlie D. A., An Introduction to Modern Astrophysics, § 12.2",
    "mist": collasso.FONTE_MIST,
    "fryer": collasso.FONTE_FRYER,
}

ESITI = ("in_corso", "nana_bianca", "stella_di_neutroni", "buco_nero", "non_calcolato")


# ---------- nube ----------

def nube(massa_sole: float, t_k: float, n_h2_cm3: float) -> dict:
    m = massa_sole * M_SOLE
    rho = MU_H2 * M_H * n_h2_cm3 * 1e6
    raggio = (3 * m / (4 * math.pi * rho)) ** (1 / 3)
    m_j = (5 * K_B * t_k / (G * MU_PARTICELLA * M_H)) ** 1.5 * (3 / (4 * math.pi * rho)) ** 0.5
    t_ff = math.sqrt(3 * math.pi / (32 * G * rho))
    return {"massa": massa_sole, "temperatura": t_k, "densita": n_h2_cm3, "rho_kg_m3": rho,
            "raggio_pc": raggio / PC_M, "massa_jeans": m_j / M_SOLE, "numero_jeans": m / m_j,
            "t_ff_anni": t_ff / ANNO_S, "stabile": m < m_j}


def raggio_caduta(x):
    """r/R in funzione di x = t/t_ff (0 <= x <= 1) per il collasso senza pressione."""
    x = np.atleast_1d(np.asarray(x, dtype=float))
    obiettivo = 0.5 * math.pi * np.clip(x, 0, 1)
    b = np.clip(obiettivo, 0, 0.5 * math.pi)
    for _ in range(60):                      # Newton su b + sin b cos b = obiettivo
        f = b + np.sin(b) * np.cos(b) - obiettivo
        d = 2 * np.cos(b) ** 2
        b = np.clip(b - f / np.maximum(d, 1e-300), 0, 0.5 * math.pi)
    return np.cos(b) ** 2


# ---------- funzione iniziale di massa ----------

def _segmenti():
    """Pesi dei due tratti di Kroupa fra M_MIN e M_MAX, con xi continua in M_ROTTURA."""
    a1, a2 = ALFA
    k2 = M_ROTTURA ** (a2 - a1)              # xi = m^-a1 sotto, k2 m^-a2 sopra
    n1 = (M_ROTTURA ** (1 - a1) - M_MIN ** (1 - a1)) / (1 - a1)
    n2 = k2 * (M_MAX ** (1 - a2) - M_ROTTURA ** (1 - a2)) / (1 - a2)
    return k2, n1, n2


def campiona(n: int, rng) -> np.ndarray:
    a1, a2 = ALFA
    k2, n1, n2 = _segmenti()
    u = rng.random(n)
    basso = rng.random(n) < n1 / (n1 + n2)
    m = np.empty(n)
    e1, e2 = 1 - a1, 1 - a2
    m[basso] = (M_MIN ** e1 + u[basso] * (M_ROTTURA ** e1 - M_MIN ** e1)) ** (1 / e1)
    m[~basso] = (M_ROTTURA ** e2 + u[~basso] * (M_MAX ** e2 - M_ROTTURA ** e2)) ** (1 / e2)
    return m


def momenti_esatti(soglia: float = M_ANIMAZIONE) -> dict:
    """Massa media e frazione in numero sopra la soglia, dagli integrali esatti."""
    a1, a2 = ALFA
    k2, n1, n2 = _segmenti()
    m1 = (M_ROTTURA ** (2 - a1) - M_MIN ** (2 - a1)) / (2 - a1)
    m2 = k2 * (M_MAX ** (2 - a2) - M_ROTTURA ** (2 - a2)) / (2 - a2)
    sopra = k2 * (M_MAX ** (1 - a2) - soglia ** (1 - a2)) / (1 - a2)
    return {"massa_media": (m1 + m2) / (n1 + n2), "frazione_sopra": sopra / (n1 + n2)}


# ---------- tracce ----------

def arrotonda(m):
    m = np.asarray(m, dtype=float)
    e = np.floor(np.log10(m)) - 1
    return np.round(m / 10 ** e) * 10 ** e


def _traccia_bassa(massa: float) -> dict:
    g = evoluzione.griglia()
    if g.nome == "sse":
        return g.traccia(massa)
    k = int(np.searchsorted(g.masse, massa))
    if k < len(g.masse) and g.masse[k] == massa:
        return g._traccia_griglia(k)
    lung = np.diff(g.inizi)
    if lung[k - 1] == lung[k]:
        return g.traccia(massa)
    vicino = k - 1 if math.log(massa / g.masse[k - 1]) < math.log(g.masse[k] / massa) else k
    return g._traccia_griglia(vicino)


_cache = {}


def traccia_stella(massa: float, motore: str) -> dict:
    """Traccia ed esito per una massa (gia' arrotondata)."""
    chiave = (float(massa), motore)
    if chiave in _cache:
        return _cache[chiave]
    if massa >= M_SOGLIA_MASSICCE:
        t = collasso.traccia(float(massa))
        r = collasso.residuo(float(t["c_core_mass"][-1]), float(t["star_mass"][-1]), motore)
        esito, m_rem, espulsa = r["tipo"], r["m_rem"], r["espulsa"]
    else:
        t = _traccia_bassa(float(massa))
        if int(t["phase"][-1]) == 6:
            esito, m_rem = "nana_bianca", float(t["star_mass"][-1])
        else:
            esito, m_rem = "non_calcolato", None
        espulsa = 0.0
    fase = np.asarray(t["phase"]).astype(int)
    eta = np.asarray(t["star_age"], dtype=float)
    zams = eta[np.argmax(fase >= 0)] if (fase >= 0).any() else eta[-1]
    giganti = eta[np.argmax(fase >= 2)] if (fase >= 2).any() else eta[-1]
    v = {"eta": eta, "log_L": np.asarray(t["log_L"], float), "log_Teff": np.asarray(t["log_Teff"], float),
         "massa": np.asarray(t["star_mass"], float), "fase": fase, "esito": esito, "m_rem": m_rem,
         "espulsa": espulsa, "inizio": float(eta[0]), "fine": float(eta[-1]), "zams": float(zams),
         "giganti": float(giganti)}
    _cache[chiave] = v
    return v


def _per_disegno(v: dict) -> dict:
    n = len(v["eta"])
    k = np.unique(np.round(np.linspace(0, n - 1, min(n, RIGHE_DISEGNO))).astype(int))
    return {"eta": [float(f"{x:.6g}") for x in v["eta"][k] - v["inizio"]],
            "log_L": np.round(v["log_L"][k], 3).tolist(), "log_Teff": np.round(v["log_Teff"][k], 4).tolist(),
            "esito": v["esito"], "m_rem": v["m_rem"], "espulsa": v["espulsa"]}


# ---------- esperimento ----------

def _numero(msg, chiave, predefinito):
    x = float(msg.get(chiave, predefinito))
    lo, hi = LIMITI[chiave]
    if not (math.isfinite(x) and lo <= x <= hi):
        raise ValueError("parametro_fuori_intervallo")
    return x


def esperimento(msg: dict) -> dict:
    massa = _numero(msg, "massa", 1e4)
    temp = _numero(msg, "temperatura", 15.0)
    dens = _numero(msg, "densita", 1e3)
    eff = _numero(msg, "efficienza", 0.1)
    durata = float(msg.get("durata", 1e10))
    if durata not in DURATE:
        raise ValueError("parametro_fuori_intervallo")
    motore = msg.get("motore", "rapid")
    if motore not in collasso.MOTORI:
        raise ValueError("motore_sconosciuto")
    seme = int(msg.get("seme", 1)) % (2 ** 32)
    if not collasso.disponibile():
        raise ValueError("dati_massicce_non_pronti")
    neb = nube(massa, temp, dens)
    t_ff = neb["t_ff_anni"]
    x = np.linspace(0, 1, 201)
    risposta = {"tipo": "formazione", "nube": neb, "motore": motore, "seme": seme, "durata": durata,
                "caduta": {"x": x.tolist(), "r": np.round(raggio_caduta(x), 6).tolist()},
                "fonti": {**FONTI, "mist": collasso.fonte_evoluzione()}, "modello": collasso.modello(),
                "m_min": M_MIN, "m_max": M_MAX, "m_animazione": M_ANIMAZIONE}
    if neb["stabile"]:
        risposta.update({"stelle": [], "tracce": [], "tempi": [], "conti": {}, "n_stelle": 0, "massa_stelle": 0.0})
        return risposta

    rng = np.random.default_rng(seme)
    obiettivo = eff * massa
    medio = momenti_esatti()["massa_media"]
    masse = np.empty(0)
    while masse.sum() < obiettivo:
        masse = np.concatenate([masse, campiona(int((obiettivo - masse.sum()) / medio * 1.1) + 16, rng)])
    cum = np.cumsum(masse)
    masse = masse[:int(np.searchsorted(cum, obiettivo)) + 1]
    n = len(masse)
    nascita = rng.random(n) * t_ff
    tonde = arrotonda(masse)
    uniche, indice = np.unique(tonde, return_inverse=True)
    if evoluzione.modello() == "sse" or collasso.modello() == "sse":
        sse.tracce([float(m) for m in uniche])      # tutte le masse nuove in una sola chiamata a COSMIC
    tr = [traccia_stella(float(m), motore) for m in uniche]

    # tempi: lineari durante la caduta libera, poi logaritmici fino alla durata scelta
    t_fine_lin = t_ff
    tempi = np.concatenate([np.linspace(0, t_fine_lin, N_LINEARI),
                            np.geomspace(t_fine_lin, max(durata, t_fine_lin * 1.01), N_LOGARITMICI + 1)[1:]])

    # conteggi su tutte le stelle
    inizio = np.array([v["inizio"] for v in tr])[indice]
    zams = np.array([v["zams"] for v in tr])[indice]
    gig = np.array([v["giganti"] for v in tr])[indice]
    fine = np.array([v["fine"] for v in tr])[indice]
    esito = np.array([ESITI.index(v["esito"]) for v in tr])[indice]
    m_rem = np.array([v["m_rem"] or 0.0 for v in tr])[indice]
    esplode = np.array([v["espulsa"] > 0.005 for v in tr])[indice]
    conti = {k: [] for k in ("nate", "pre_sequenza", "sequenza", "giganti", "nane_bianche", "stelle_di_neutroni",
                             "buchi_neri", "non_calcolato", "supernove", "massa_nata", "massa_residui")}
    for t in tempi:
        nata = nascita <= t
        eta = t - nascita + inizio
        viva = nata & (eta < fine)
        finita = nata & ~viva
        conti["nate"].append(int(nata.sum()))
        conti["pre_sequenza"].append(int((viva & (eta < zams)).sum()))
        conti["sequenza"].append(int((viva & (eta >= zams) & (eta < gig)).sum()))
        conti["giganti"].append(int((viva & (eta >= gig)).sum()))
        for k, nome in ((1, "nane_bianche"), (2, "stelle_di_neutroni"), (3, "buchi_neri"), (4, "non_calcolato")):
            conti[nome].append(int((finita & (esito == k)).sum()))
        conti["supernove"].append(int((finita & esplode).sum()))
        conti["massa_nata"].append(round(float(masse[nata].sum()), 3))
        conti["massa_residui"].append(round(float(m_rem[finita].sum()), 3))

    # campione per l'animazione: tutte le stelle da M_ANIMAZIONE in su e una scelta delle altre
    grandi = np.flatnonzero(masse >= M_ANIMAZIONE)
    piccole = np.flatnonzero(masse < M_ANIMAZIONE)
    posti = max(0, MAX_ANIMAZIONE - len(grandi))
    scelte = np.concatenate([grandi, rng.choice(piccole, size=min(posti, len(piccole)), replace=False)]) \
        if len(piccole) else grandi
    scelte = np.sort(scelte)
    usate = sorted(set(indice[scelte].tolist()))
    nuovo = {u: i for i, u in enumerate(usate)}
    # posizione: punto uniforme nella sfera, scalato al raggio della nube alla nascita
    direzioni = rng.normal(size=(len(scelte), 3))
    direzioni /= np.linalg.norm(direzioni, axis=1)[:, None]
    raggi = rng.random(len(scelte)) ** (1 / 3) * raggio_caduta(nascita[scelte] / t_ff)
    pos = direzioni * raggi[:, None]
    stelle = [{"massa": round(float(masse[i]), 4), "traccia": nuovo[int(indice[i])],
               "nascita": float(f"{nascita[i]:.6g}"), "pos": np.round(pos[j], 4).tolist()}
              for j, i in enumerate(scelte)]
    risposta.update({
        "n_stelle": n, "massa_stelle": round(float(masse.sum()), 3), "n_animazione": len(scelte),
        "n_massicce": int((masse >= M_SOGLIA_MASSICCE).sum()), "massa_massima": round(float(masse.max()), 3),
        "stelle": stelle,
        "tracce": [{"massa": float(uniche[u]), **_per_disegno(tr[u])} for u in usate],
        "tempi": [float(f"{x:.6g}") for x in tempi], "conti": conti,
        "colori": tabella_colori(),
    })
    return risposta


def tabella_colori():
    log_t = np.linspace(3.3, 5.5, 64)
    return {"log_t": [round(float(x), 4) for x in log_t], "colori": [evoluzione.colore_corpo_nero(10 ** x) for x in log_t]}


def descrizione(msg: dict) -> dict:
    return esperimento(msg)


# ---------- verifica ----------

N_VERIFICA = 2_000_000
SEME_VERIFICA = 20011
SOGLIA_MEDIA = 0.01
SOGLIA_FRAZIONE = 0.05
SOGLIA_CADUTA = 1e-6


def verifica() -> dict:
    from scipy.integrate import solve_ivp
    rng = np.random.default_rng(SEME_VERIFICA)
    m = campiona(N_VERIFICA, rng)
    esatti = momenti_esatti()
    media, frazione = float(m.mean()), float((m > M_ANIMAZIONE).mean())
    s_media = media / esatti["massa_media"] - 1
    s_frazione = frazione / esatti["frazione_sopra"] - 1
    # caduta libera in unita' G = M = R = 1: t_ff = pi / (2 sqrt(2))
    t_ff = math.pi / (2 * math.sqrt(2))
    tempi = np.linspace(0, 0.99 * t_ff, 100)
    sol = solve_ivp(lambda t, y: [y[1], -1 / y[0] ** 2], (0, tempi[-1]), [1.0, 0.0], t_eval=tempi,
                    rtol=1e-11, atol=1e-14, method="DOP853")
    esatta = raggio_caduta(tempi / t_ff)
    s_caduta = float(np.max(np.abs(sol.y[0] / esatta - 1)))
    return {"superata": abs(s_media) <= SOGLIA_MEDIA and abs(s_frazione) <= SOGLIA_FRAZIONE and s_caduta <= SOGLIA_CADUTA,
            "n": N_VERIFICA, "seme": SEME_VERIFICA, "soglia": M_ANIMAZIONE,
            "media_esatta": esatti["massa_media"], "media_campione": media, "scarto_media": s_media,
            "frazione_esatta": esatti["frazione_sopra"], "frazione_campione": frazione, "scarto_frazione": s_frazione,
            "scarto_caduta": s_caduta, "soglia_media": SOGLIA_MEDIA, "soglia_frazione": SOGLIA_FRAZIONE,
            "soglia_caduta": SOGLIA_CADUTA, "fonte": f"{FONTI['kroupa']}; {FONTI['jeans']}"}
