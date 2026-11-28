# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Evoluzione del Sole e regime secolare delle orbite.

Stella: tracce MIST (mist.py) se il dato protetto e' installato, altrimenti formule SSE (sse.py). L'eta' attuale del Sole e' 4,567 miliardi di anni (eta' delle
inclusioni ricche di calcio e alluminio, Bouvier e Wadhwa 2010, Nature Geoscience 3, 637),
contata come in MIST dalla nascita della stella. Una stella di massa iniziale diversa si pone
nella stessa fase evolutiva del Sole di oggi (stessa riga EEP della traccia).

Orbite su tempi lunghi (regime secolare), per i corpi che orbitano attorno al Sole:
- perdita di massa lenta rispetto al periodo orbitale: a * M = costante (invariante
  adiabatico; Jeans 1924), eccentricita' invariata;
- marea della stella nelle fasi di gigante (inviluppo convettivo profondo):
  (da/dt)/a = -(f/tau) (M_env/M) q (1+q) (R/a)^8, con tau = [M_env R^2 / (3 L)]^(1/3) e
  f = (9/2) min[1, (P / 2 tau)^2] (Zahn 1977; Verbunt e Phinney 1995; Villaver e Livio 2009,
  ApJ 705, L81). Approssimazioni dichiarate: inviluppo = massa della stella meno il nucleo di
  elio; base dell'inviluppo al centro (R_env = 0).
- inglobamento: quando il pericentro a (1 - e) scende sotto il raggio della stella.
Non inclusi su questi tempi: interazioni secolari fra i pianeti (precessioni di Laplace e
Lagrange, caos di Mercurio; Laskar 1989), resistenza del vento stellare, vento sui pianeti.
La fase orbitale lungo l'orbita non e' significativa su milioni di anni: resta fissa.
"""
import math

import numpy as np

from . import dati, mist, sse

ETA_SOLE_OGGI_ANNI = 4.567e9
JD_OGGI = 2451545.0                       # J2000: l'eta' attuale si riferisce a questa data
L_SOLE_W = 3.828e26                       # IAU 2015 B3
R_SOLE_M = 6.957e8                        # IAU 2015 B3
M_SOLE_KG = 1.988409870698051e30          # GM del Sole (DE440) / G (CODATA 2018)
ANNO_S = 365.25 * 86400.0
UA_KM = 149597870.7
R_SOLE_KM = 695700.0

# Zona abitabile: Kopparapu e colleghi 2014, ApJL 787, L29, tabella IV (pianeta di 1 massa
# terrestre). Seff = S0 + a T + b T^2 + c T^3 + d T^4, T = Teff - 5780 K; d = sqrt(L / Seff) UA.
# Validita': 2600 K <= Teff <= 7200 K.
ZONA_ABITABILE = {
    "venere_recente": (1.776, 2.136e-4, 2.533e-8, -1.332e-11, -3.097e-15),
    "serra_galoppante": (1.107, 1.332e-4, 1.58e-8, -8.308e-12, -1.931e-15),
    "serra_massima": (0.356, 6.171e-5, 1.698e-9, -3.198e-12, -5.575e-16),
    "marte_antico": (0.32, 5.547e-5, 1.526e-9, -2.874e-12, -5.011e-16),
}

_griglia = None
_calibrazione = []


def azzera():
    """Dopo l'installazione delle tracce MIST: si rileggono la griglia e la calibrazione."""
    global _griglia
    _griglia = None
    _calibrazione.clear()


def griglia():
    """Tracce MIST se il dato protetto e' installato, altrimenti le formule SSE (sse.py)."""
    global _griglia
    if _griglia is None:
        if dati.disponibile("mist_feh0.npz"):
            _griglia = mist.Griglia(dati.percorso("mist_feh0.npz"))
        else:
            _griglia = sse.Griglia()
    return _griglia


def modello() -> str:
    """Modello di evoluzione stellare in uso: "mist" oppure "sse"."""
    return griglia().nome


def zona_abitabile(L: float, teff: float) -> dict | None:
    if not 2600.0 <= teff <= 7200.0:
        return None
    T = teff - 5780.0
    d = {}
    for nome, (s0, a, b, c, e) in ZONA_ABITABILE.items():
        seff = s0 + a * T + b * T ** 2 + c * T ** 3 + e * T ** 4
        d[nome] = math.sqrt(L / seff)
    return {"conservativa_ua": [d["serra_galoppante"], d["serra_massima"]],
            "ottimistica_ua": [d["venere_recente"], d["marte_antico"]],
            "fonte": "Kopparapu et al. 2014"}


# ---------- colore del corpo nero ----------
def _g(x, mu, s1, s2):
    s = np.where(x < mu, s1, s2)
    return np.exp(-0.5 * ((x - mu) / s) ** 2)


def colore_corpo_nero(teff: float) -> str:
    """Colore sRGB di un corpo nero (funzioni CIE 1931 nell'approssimazione di Wyman, Sloan
    e Shirley 2013, JCGT 2, 1; matrice sRGB IEC 61966-2-1), normalizzato alla luminosita'."""
    lam = np.arange(380.0, 781.0, 5.0)
    x = 1.056 * _g(lam, 599.8, 37.9, 31.0) + 0.362 * _g(lam, 442.0, 16.0, 26.7) - 0.065 * _g(lam, 501.1, 20.4, 26.2)
    y = 0.821 * _g(lam, 568.8, 46.9, 40.5) + 0.286 * _g(lam, 530.9, 16.3, 31.1)
    z = 1.217 * _g(lam, 437.0, 11.8, 36.0) + 0.681 * _g(lam, 459.0, 26.0, 13.8)
    lm = lam * 1e-9
    planck = 1.0 / (lm ** 5 * (np.exp(1.438776877e-2 / (lm * teff)) - 1.0))
    X, Y, Z = (np.sum(f * planck) for f in (x, y, z))
    M = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    rgb = M @ np.array([X, Y, Z])
    rgb = np.clip(rgb, 0, None)
    rgb = rgb / rgb.max()
    rgb = np.where(rgb <= 0.0031308, 12.92 * rgb, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return "#" + "".join(f"{int(round(255 * v)):02x}" for v in rgb)


def massa_traccia_sole() -> float:
    """Massa della traccia MIST che all'eta' attuale del Sole ha la sua luminosita' (IAU 2015 B3).

    La griglia a metallicita' solare usa l'elio protosolare Y = 0,2703, non quello del modello
    solare calibrato di Choi e colleghi 2016 (Y = 0,2612): la traccia di una massa solare e'
    piu' luminosa del Sole del 10,6% e invecchia prima. La calibrazione solare regola i
    parametri liberi finche' il modello riproduce il Sole all'eta' misurata; con una sola
    griglia il parametro libero e' la massa della traccia. Raggio e temperatura efficace
    restano controlli indipendenti (verifica sole_oggi_mist).
    """
    if not _calibrazione:
        g = griglia()
        lo, hi = 0.85, 1.15
        while hi - lo > 1e-7:
            m = 0.5 * (lo + hi)
            t = g.traccia(m)
            if np.interp(ETA_SOLE_OGGI_ANNI, t["star_age"], t["log_L"]) > 0.0:
                hi = m
            else:
                lo = m
        _calibrazione.append(0.5 * (lo + hi))
    return _calibrazione[0]


class Stella:
    """Evoluzione di una stella con la massa iniziale scelta, posta nella fase del Sole di oggi.

    Si usa la traccia di massa massa_iniziale x massa_traccia_sole(), cosi' che la massa 1
    riproduca il Sole di oggi; le masse mostrate sono riportate alla scala del Sole reale.
    """

    def __init__(self, massa_iniziale: float = 1.0):
        g = griglia()
        self.massa_iniziale = float(massa_iniziale)
        self.fattore = massa_traccia_sole()
        self.t = g.traccia(max(self.massa_iniziale * self.fattore, float(g.masse[0])))
        sole = self.t if self.massa_iniziale == 1.0 else g.traccia(self.fattore)
        # riga EEP (frazionaria) del Sole di oggi
        idx = np.arange(len(sole["star_age"]), dtype=float)
        self.eep_oggi = float(np.interp(ETA_SOLE_OGGI_ANNI, sole["star_age"], idx))
        idx_t = np.arange(len(self.t["star_age"]), dtype=float)
        self.eta_oggi = float(np.interp(self.eep_oggi, idx_t, self.t["star_age"]))
        # massa del Sole di oggi nel modello: riferimento per il GM misurato da DE440
        self.massa_sole_oggi = float(np.interp(ETA_SOLE_OGGI_ANNI, sole["star_age"], sole["star_mass"]))
        self.raggio_sole_oggi = float(10 ** np.interp(ETA_SOLE_OGGI_ANNI, sole["star_age"], sole["log_R"]))
        eta = self.t["star_age"]
        fasi = self.t["phase"]
        sp = np.where(fasi == 0)[0]
        self.eta_zams = float(eta[sp[0]]) if len(sp) else float(eta[0])
        self.fine_sp = float(eta[sp[-1]]) if len(sp) else None
        self.eta_fine = float(eta[-1])
        self.eta_inizio = float(eta[0])
        self.predefinita = self.massa_iniziale == 1.0

    def eta_da_jd(self, jd: float) -> float:
        return self.eta_oggi + (jd - JD_OGGI) / 365.25

    def jd_da_eta(self, eta: float) -> float:
        return JD_OGGI + (eta - self.eta_oggi) * 365.25

    def valori(self, eta: float) -> dict:
        t = self.t
        eta = min(max(eta, float(t["star_age"][0])), self.eta_fine)
        f = lambda c: float(np.interp(eta, t["star_age"], t[c]))  # noqa: E731
        k = int(np.searchsorted(t["star_age"], eta))
        k = min(max(k, 0), len(t["star_age"]) - 1)
        L, teff, R = 10 ** f("log_L"), 10 ** f("log_Teff"), 10 ** f("log_R")
        return {
            "eta_anni": eta, "massa": f("star_mass") / self.fattore, "luminosita": L, "teff": teff, "raggio": R,
            "nucleo_elio": f("he_core_mass") / self.fattore, "fase": mist.FASI.get(int(t["phase"][k]), "altro"),
            "colore": colore_corpo_nero(teff),
        }

    def fattore_gm(self, eta: float) -> float:
        """GM della stella diviso il GM del Sole di oggi (DE440)."""
        return self.valori(eta)["massa"] * self.fattore / self.massa_sole_oggi

    def descrizione(self, eta: float) -> dict:
        v = self.valori(eta)
        v["massa_iniziale"] = self.massa_iniziale
        v["massa_traccia"] = self.massa_iniziale * self.fattore
        v["eta_zams"] = self.eta_zams
        v["fine_sequenza_principale"] = self.fine_sp
        v["fine_traccia"] = self.eta_fine
        v["zona_abitabile"] = zona_abitabile(v["luminosita"], v["teff"])
        v["modello"] = griglia().nome
        return v


class Secolare:
    """Orbite attorno al Sole su tempi lunghi: tabella precalcolata a(t) per ogni pianeta."""

    def __init__(self, stella: Stella, pianeti: dict, eta0: float, gm_sole0: float):
        """pianeti: id -> {elementi (orbite.elementi, eclittica), gm (km^3/s^2)};
        gm_sole0: GM della stella all'eta' eta0 (km^3/s^2)."""
        self.stella = stella
        self.eta0 = eta0
        self.gm_sole0 = gm_sole0
        self.pianeti = pianeti
        t = stella.t
        self.eta = t["star_age"]
        self.massa = t["star_mass"]
        self.R_ua = 10 ** t["log_R"] * R_SOLE_KM / UA_KM
        self.L = 10 ** t["log_L"]
        self.menv = np.clip(t["star_mass"] - t["he_core_mass"], 0, None)
        self.giganti = (t["phase"] >= 2) & (t["phase"] <= 5)   # dalla gigante rossa ai pulsi termici
        self.tabelle = {}
        for pid, p in pianeti.items():
            self.tabelle[pid] = self._integra(p)

    def _tasso_marea(self, a_ua, k, x, q):
        """(da/dt)/a per anno, dalla marea della stella (zero fuori dalle fasi di gigante)."""
        if not self.giganti[k]:
            return 0.0
        M = (1 - x) * self.massa[k] + x * self.massa[k + 1]
        menv = (1 - x) * self.menv[k] + x * self.menv[k + 1]
        if menv <= 0:
            return 0.0
        R = (1 - x) * self.R_ua[k] + x * self.R_ua[k + 1]
        L = (1 - x) * self.L[k] + x * self.L[k + 1]
        menv_kg, R_m, L_w = menv * M_SOLE_KG, R * UA_KM * 1e3, L * L_SOLE_W
        tau = (menv_kg * R_m ** 2 / (3 * L_w)) ** (1 / 3) / ANNO_S            # anni
        periodo = math.sqrt(a_ua ** 3 / (M * (1 + q)))     # anni: terza legge di Keplero in UA e masse solari
        f = 4.5 * min(1.0, (periodo / (2 * tau)) ** 2)
        return -(f / tau) * (menv / M) * q * (1 + q) * (R / a_ua) ** 8

    def _integra(self, p):
        """Integra ln a in avanti e all'indietro da eta0. Restituisce (eta, a_ua, inglobato_eta)."""
        e = p["elementi"]["e"]
        a0 = p["elementi"]["a_km"] / UA_KM
        q0 = p["gm"] / self.gm_sole0          # rapporto fra la massa del pianeta e quella della stella
        eta, M = self.eta, self.massa
        k0 = int(np.clip(np.searchsorted(eta, self.eta0) - 1, 0, len(eta) - 2))
        x0 = (self.eta0 - eta[k0]) / (eta[k0 + 1] - eta[k0])
        M0 = (1 - x0) * M[k0] + x0 * M[k0 + 1]
        # in avanti
        tempi, valori = [self.eta0], [a0]
        a, inglobato = a0, None
        for k in range(k0, len(eta) - 1):
            ta = max(eta[k], self.eta0)
            tb = eta[k + 1]
            if tb <= ta:
                continue
            Ma = (1 - (ta - eta[k]) / (eta[k + 1] - eta[k])) * M[k] + (ta - eta[k]) / (eta[k + 1] - eta[k]) * M[k + 1]
            Mb = M[k + 1]
            # adiabatico esatto sull'intervallo; marea con passi che limitano la variazione
            n = 1
            x = (ta - eta[k]) / (eta[k + 1] - eta[k])
            tasso = self._tasso_marea(a, k, x, q0 * M0 / Ma)
            if tasso:
                n = int(min(20000, max(1, abs(tasso) * (tb - ta) / 1e-3)))
            for j in range(n):
                t1 = ta + (tb - ta) * (j + 1) / n
                x1 = (t1 - eta[k]) / (eta[k + 1] - eta[k])
                Mt0 = Ma + (Mb - Ma) * j / n
                Mt1 = Ma + (Mb - Ma) * (j + 1) / n
                a = a * Mt0 / Mt1
                if tasso:
                    tasso = self._tasso_marea(a, k, x1, q0 * M0 / Mt1)
                    a = a * math.exp(tasso * (tb - ta) / n)
                R = (1 - x1) * self.R_ua[k] + x1 * self.R_ua[k + 1]
                if a * (1 - e) < R:
                    inglobato = t1
                    break
            tempi.append(tb if inglobato is None else inglobato)
            valori.append(a)
            if inglobato is not None:
                break
        # all'indietro (solo adiabatico: le maree agiscono soltanto nelle fasi di gigante)
        indietro_t, indietro_a = [], []
        for k in range(k0, -1, -1):
            if eta[k] >= self.eta0:
                continue
            indietro_t.append(eta[k])
            indietro_a.append(a0 * M0 / M[k])
        t_tot = np.array(indietro_t[::-1] + tempi)
        a_tot = np.array(indietro_a[::-1] + valori)
        return {"eta": t_tot, "a_ua": a_tot, "inglobato": inglobato}

    def a_ua(self, pid: str, eta: float) -> float | None:
        tab = self.tabelle[pid]
        if tab["inglobato"] is not None and eta >= tab["inglobato"]:
            return None
        return float(np.interp(eta, tab["eta"], tab["a_ua"]))


GIORNO_S = 86400.0
GM_CONV = GIORNO_S ** 2 / UA_KM ** 3          # km^3/s^2 -> UA^3/giorno^2


class RegimeSecolare:
    """Il Sistema Solare su tempi lunghi, con la stessa interfaccia di Simulazione.

    Corpi attorno al Sole su orbite legate: elementi fissi tranne il semiasse (tabella di
    Secolare), fase orbitale ferma. Corpi su orbite non legate: problema dei due corpi
    integrato con REBOUND. Satelliti: stato relativo al proprio pianeta fisso.
    Il Sole resta nella posizione che aveva al passaggio al regime secolare.
    """

    def __init__(self, stati: list, jd_tdb: float, stella: Stella, con_satelliti: bool,
                 effetti: dict, modifiche: dict, eventi: list):
        import rebound
        from . import corpi, effemeridi, orbite
        self._corpi, self._orbite, self._effemeridi = corpi, orbite, effemeridi
        self.jd0 = self.jd = float(jd_tdb)
        self.stella = stella
        self.con_satelliti, self.effetti, self.modifiche = con_satelliti, effetti, modifiche
        self.eventi_precedenti = list(eventi)
        self.secondi_calcolo = 0.0
        self.al_limite = None
        self.eta0 = stella.eta_da_jd(self.jd0)
        self.jd_min = stella.jd_da_eta(stella.eta_inizio)
        self.jd_max = stella.jd_da_eta(stella.eta_fine)
        per_id = {s["id"]: s for s in stati}
        if "sole" not in per_id:
            raise ValueError("secolare_senza_sole")
        self.ordine = [s["id"] for s in stati]
        self.stati0 = per_id
        sole = per_id["sole"]
        self.sole_pos = np.array(sole["pos_km"])
        self.sole_vel = np.array(sole["vel_km_s"])
        self.gm_sole0 = sole["gm"]
        self.massa0 = stella.valori(self.eta0)["massa"]
        M = effemeridi.ICRF_A_ECLITTICA
        self.legati, self.liberi, self.figli = {}, {}, {}
        for sid, s in per_id.items():
            if sid == "sole":
                continue
            padre = corpi.PER_ID_TUTTI[sid]["padre"]
            if padre != "sole" and padre in per_id:
                q = per_id[padre]
                self.figli[sid] = (padre, np.array(s["pos_km"]) - q["pos_km"],
                                   np.array(s["vel_km_s"]) - q["vel_km_s"])
                continue
            r = M @ (np.array(s["pos_km"]) - self.sole_pos)
            v = M @ (np.array(s["vel_km_s"]) - self.sole_vel)
            el = orbite.elementi(r, v, self.gm_sole0 + s["gm"])
            if el is not None:
                self.legati[sid] = {"elementi": el, "gm": s["gm"]}
            else:
                due = rebound.Simulation()
                due.G = 1.0
                due.integrator = "ias15"
                due.add(m=self.gm_sole0 * GM_CONV)
                due.add(m=0.0, x=r[0] / UA_KM, y=r[1] / UA_KM, z=r[2] / UA_KM,
                        vx=v[0] * GIORNO_S / UA_KM, vy=v[1] * GIORNO_S / UA_KM, vz=v[2] * GIORNO_S / UA_KM)
                self.liberi[sid] = due
        self.secolare = Secolare(stella, self.legati, self.eta0, self.gm_sole0)
        self._calcola()

    @property
    def jd_tdb(self) -> float:
        return self.jd

    @property
    def ids(self) -> list:
        return [sid for sid in self.ordine if sid in self.correnti]

    def avanza(self, giorni: float) -> float:
        import time
        inizio = time.perf_counter()
        jd = self.jd + giorni
        self.al_limite = None
        if jd >= self.jd_max:
            jd, self.al_limite = self.jd_max, "fine"
        elif jd <= self.jd_min:
            jd, self.al_limite = self.jd_min, "inizio"
        self.jd = jd
        self._calcola()
        durata = time.perf_counter() - inizio
        self.secondi_calcolo += durata
        return durata

    def gm_sole(self, eta: float) -> float:
        return self.gm_sole0 * self.stella.valori(eta)["massa"] / self.massa0

    def _calcola(self):
        """Posizioni e velocita' (ICRF, km e km/s) di tutti i corpi presenti al tempo jd."""
        eta = self.stella.eta_da_jd(self.jd)
        M = self._effemeridi.ICRF_A_ECLITTICA
        gm_s = self.gm_sole(eta)
        self.raggio_sole_km = self.stella.valori(eta)["raggio"] * R_SOLE_KM
        c = {"sole": {"gm": gm_s, "pos": self.sole_pos, "vel": self.sole_vel,
                      "raggio": self.raggio_sole_km, "orbita": None}}
        self.inglobati = []
        for sid, p in self.legati.items():
            a = self.secolare.a_ua(sid, eta)
            if a is None:
                self.inglobati.append((sid, self.secolare.tabelle[sid]["inglobato"]))
                continue
            el = dict(p["elementi"], a_km=a * UA_KM)
            gm = gm_s + p["gm"]
            el["periodo_g"] = 2 * math.pi * math.sqrt(el["a_km"] ** 3 / gm) / GIORNO_S
            r, v = self._orbite.stato(el, gm)
            c[sid] = {"gm": p["gm"], "pos": self.sole_pos + M.T @ r, "vel": self.sole_vel + M.T @ v,
                      "orbita": self._orbite.descrizione(el, "eclittica")}
        for sid, due in self.liberi.items():
            due.integrate(self.jd - self.jd0)
            q = due.particles[1]
            r = np.array(q.xyz) * UA_KM
            v = np.array(q.vxyz) * UA_KM / GIORNO_S
            c[sid] = {"gm": self.stati0[sid]["gm"], "pos": self.sole_pos + M.T @ r,
                      "vel": self.sole_vel + M.T @ v, "orbita": None}
        for sid, (padre, dr, dv) in self.figli.items():
            if padre not in c:
                continue   # inglobato insieme al suo pianeta
            q = c[padre]
            c[sid] = {"gm": self.stati0[sid]["gm"], "pos": q["pos"] + dr, "vel": q["vel"] + dv,
                      "orbita": self._orbita_figlio(sid, padre, dr, dv, q["gm"])}
        for sid, x in c.items():
            x.setdefault("raggio", self.stati0[sid]["raggio_km"])
        self.correnti = c

    def _orbita_figlio(self, sid, padre, dr, dv, gm_padre):
        Mp, piano = self._orbite.matrice_piano(sid, padre, self.jd)
        el = self._orbite.elementi(Mp @ dr, Mp @ dv, gm_padre + self.stati0[sid]["gm"])
        return self._orbite.descrizione(el, piano)

    @property
    def eventi(self) -> list:
        nuovi = [{"tipo": "inglobato", "jd_tdb": self.stella.jd_da_eta(eta), "corpo": "sole", "assorbito": sid}
                 for sid, eta in sorted(self.inglobati, key=lambda x: x[1])]
        return self.eventi_precedenti + nuovi

    def stati_correnti(self) -> list:
        return [{"id": sid, "gm": self.correnti[sid]["gm"], "raggio_km": self.correnti[sid]["raggio"],
                 "pos_km": self.correnti[sid]["pos"].tolist(), "vel_km_s": self.correnti[sid]["vel"].tolist(),
                 "baricentro": self.stati0[sid].get("baricentro", False)}
                for sid in self.ids]

    def stato(self) -> dict:
        from . import poli
        corpi, effemeridi = self._corpi, self._effemeridi
        M = effemeridi.ICRF_A_ECLITTICA
        jd = self.jd
        eventi = self.eventi
        uscita, assi_cache = [], {}
        for sid in self.ids:
            x = self.correnti[sid]
            id_assi = sid if sid in poli.MODELLI else corpi.PER_ID_TUTTI[sid]["padre"]
            if id_assi not in assi_cache:
                assi_cache[id_assi] = [(M @ np.array(a)).tolist() for a in poli.assi(id_assi, jd)]
            X, Y, Z = assi_cache[id_assi]
            voce = {
                "id": sid, "pos_km": (M @ x["pos"]).tolist(), "vel_km_s": (M @ x["vel"]).tolist(),
                "polo_versore": Z, "assi": {"x": X, "y": Y, "z": Z},
                "baricentro": self.stati0[sid].get("baricentro", False),
                "gm": x["gm"], "raggio_km": x["raggio"],
                "modificato": sid in self.modifiche or any(e["corpo"] == sid and e["tipo"] == "collisione" for e in eventi),
            }
            if corpi.PER_ID_TUTTI[sid]["padre"]:
                voce["orbita"] = x["orbita"]
            uscita.append(voce)
        inizio, fine = effemeridi.intervallo()
        return {
            "jd_tdb": jd, "data_utc": effemeridi.jd_a_iso(jd), "anno": effemeridi.anno(jd),
            "regime": "secolare", "sistema": effemeridi.SISTEMA, "corpi": uscita,
            "integratore": "secolare", "n_corpi": len(uscita), "con_satelliti": self.con_satelliti,
            "effetti": self.effetti, "modifiche": self.modifiche, "eventi": eventi,
            "dissipativo": False, "errore_energia": None, "dentro_de440": inizio <= jd <= fine,
            "limite_traccia": self.al_limite,
        }
