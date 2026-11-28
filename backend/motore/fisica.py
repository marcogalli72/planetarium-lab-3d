# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Effetti fisici oltre la gravita' newtoniana, tramite REBOUNDx (Tamayo e colleghi, 2020).

- Relativita' generale: "gr_full" (equazioni post-newtoniane di Einstein, Infeld e Hoffmann
  per tutti i corpi; Newhall, Standish e Williams 1983, come nelle effemeridi JPL) oppure
  "gr" (solo il campo del Sole; Anderson e colleghi 1975), piu' veloce.
- Schiacciamento: "gravitational_harmonics" con J2 e J4 lungo l'asse di rotazione IAU di
  ciascun corpo (Tamayo e colleghi, 2020).
- Maree: "tides_constant_time_lag" (modello di Hut 1981) sulla Terra.

La perdita di massa del Sole (GMSDOT di DE440, -9e-14 all'anno) sposta le orbite di pochi
metri in tre secoli: entra con l'evoluzione stellare (tappa 3), sui tempi in cui conta.

Costanti: intestazione ufficiale di DE440 (header.440, JPL) per Sole, Terra e Luna;
articoli delle missioni per i pianeti giganti (valori arrotondati alla quarta cifra
significativa del coefficiente, ben oltre la sensibilita' delle simulazioni).
"""
import math

import rebound
import reboundx

from . import poli

UA_KM = 149597870.7
C_KM_S = 299792.458                         # CLIGHT in DE440
C_UA_G = C_KM_S * 86400.0 / UA_KM           # velocita' della luce in UA/giorno

# Cambia quando cambia la fisica: invalida le verifiche lunghe conservate in dati/verifiche
VERSIONE = "2.0"

FONTE_DE440 = "JPL DE440 header.440"

# id: (J2, J4, raggio di riferimento km, fonte)
ARMONICHE = {
    "sole": (2.19613915165298248e-7, 0.0, 696000.0, FONTE_DE440),
    "terra": (1.08262539e-3, -1.619898e-6, 6378.1366, FONTE_DE440),
    "luna": (2.03214360135e-4, -9.70439002440e-6, 1738.0, FONTE_DE440),
    "giove": (14696.5e-6, -586.61e-6, 71492.0, "Iess et al. 2018, Nature 555, 220"),
    "saturno": (16290.57e-6, -935.31e-6, 60330.0, "Iess et al. 2019, Science 364, eaat2965"),
    "urano": (3510.68e-6, -34.17e-6, 25559.0, "Jacobson 2014, AJ 148, 76"),
    "nettuno": (3408.43e-6, -33.40e-6, 25225.0, "Jacobson 2009, AJ 137, 4322"),
}

# Maree sulla Terra: numero di Love k2 (termine semidiurno K2E2 di DE440) e ritardo
# costante calibrato perche' la Luna si allontani di 38,30 mm/anno, il valore misurato
# con il laser lunare (Williams e Boggs 2016, Celest. Mech. Dyn. Astr. 126, 89).
MAREE_TERRA = {"k2": 0.283, "ritardo_s": None, "fonte": "DE440 K2E2; Williams & Boggs 2016"}

# Relativita' predefinita: completa senza satelliti; con i satelliti solo il campo del Sole,
# perche' gr_full cresce con il cubo del numero di corpi (circa 50 volte piu' lento con 29
# corpi) e il contributo relativistico dei pianeti sulle lune e' trascurabile rispetto al
# loro schiacciamento (per Io circa un milionesimo).
EFFETTI_PREDEFINITI = {
    "relativita": None,         # "completa" | "sole" | "nessuna"; None: scelta automatica
    "schiacciamento": True,
    "maree": True,
}


def effetti_validi(effetti: dict | None, con_satelliti: bool = False) -> dict:
    e = dict(EFFETTI_PREDEFINITI)
    for k, v in (effetti or {}).items():
        if k not in e:
            raise ValueError("effetto_sconosciuto")
        e[k] = v
    if e["relativita"] is None:
        e["relativita"] = "sole" if con_satelliti else "completa"
    if e["relativita"] not in ("completa", "sole", "nessuna"):
        raise ValueError("effetto_sconosciuto")
    return e


class Effetti:
    """Applica gli effetti a una simulazione REBOUND e ne calcola l'energia conservata."""

    def __init__(self, sim: rebound.Simulation, indice: dict, jd_tdb: float, effetti: dict,
                 raggi_km: dict, fattori_raggio: dict, rotazioni_h: dict):
        self.sim = sim
        self.effetti = effetti
        self.rx = reboundx.Extras(sim)
        self.gr = None
        self.armoniche = None
        self.dissipativi = False

        if effetti["relativita"] != "nessuna":
            self.gr = self.rx.load_force("gr_full" if effetti["relativita"] == "completa" else "gr")
            self.rx.add_force(self.gr)
            self.gr.params["c"] = C_UA_G

        if effetti["schiacciamento"]:
            presenti = [i for i in ARMONICHE if i in indice and not indice[i][1]]
            if presenti:
                self.armoniche = self.rx.load_force("gravitational_harmonics")
                self.rx.add_force(self.armoniche)
                for i in presenti:
                    j2, j4, r, _ = ARMONICHE[i]
                    p = sim.particles[indice[i][0]]
                    p.params["J2"] = j2
                    p.params["J4"] = j4
                    # raggio di riferimento fisso: se l'esperimento cambia il raggio, il
                    # momento di quadrupolo misurato (J2 R^2) resta quello reale
                    p.params["R_eq"] = r / UA_KM
                    p.params["Omega"] = rebound.Vec3d(list(poli.versore(i, jd_tdb)))

        if effetti["maree"] and "terra" in indice:
            m = self.rx.load_force("tides_constant_time_lag")
            self.rx.add_force(m)
            p = sim.particles[indice["terra"][0]]
            p.params["tctl_k2"] = MAREE_TERRA["k2"]
            p.params["tctl_tau"] = ritardo_mareale_s() / 86400.0
            p.params["OmegaMag"] = 2 * math.pi / (abs(rotazioni_h["terra"]) / 24.0)
            self.dissipativi = True

    def energia(self) -> float:
        """Energia totale conservata dalla dinamica scelta (newtoniana o post-newtoniana)."""
        if self.gr is not None and self.effetti["relativita"] == "completa":
            e = self.rx.gr_full_hamiltonian(self.gr)
        elif self.gr is not None:
            e = self.rx.gr_hamiltonian(self.gr)
        else:
            e = self.sim.energy()
        if self.armoniche is not None:
            e += self.rx.gravitational_harmonics_potential()
        return e


_ritardo_cache = []


def ritardo_mareale_s() -> float:
    """Ritardo mareale della Terra che riproduce l'allontanamento misurato della Luna.

    Nel modello a ritardo costante il ritmo di allontanamento e' proporzionale al ritardo:
    si misura il ritmo con un ritardo di prova di 600 s (sistema Terra-Luna isolato, 20 anni)
    e si scala.
    """
    if _ritardo_cache:
        return _ritardo_cache[0]
    from . import corpi
    GM_CONV = 86400.0 ** 2 / UA_KM ** 3
    terra, luna = corpi.PER_ID["terra"], corpi.PER_ID["luna"]

    def ritmo(ritardo_s):
        sim = rebound.Simulation()
        sim.G = 1.0
        sim.integrator = "ias15"
        sim.add(m=terra["gm"] * GM_CONV, r=terra["r_eq"] / UA_KM)
        sim.add(primary=sim.particles[0], m=luna["gm"] * GM_CONV, a=384400.0 / UA_KM, e=0.0)
        sim.move_to_com()
        if ritardo_s:
            rx = reboundx.Extras(sim)
            f = rx.load_force("tides_constant_time_lag")
            rx.add_force(f)
            p = sim.particles[0]
            p.params["tctl_k2"] = MAREE_TERRA["k2"]
            p.params["tctl_tau"] = ritardo_s / 86400.0
            p.params["OmegaMag"] = 2 * math.pi / (terra["rot_h"] / 24.0)
        a0 = sim.particles[1].orbit(primary=sim.particles[0]).a
        sim.integrate(20 * 365.25)
        a1 = sim.particles[1].orbit(primary=sim.particles[0]).a
        return (a1 - a0) * UA_KM * 1e6 / 20.0   # mm/anno

    prova = 600.0
    netto = ritmo(prova) - ritmo(0.0)
    _ritardo_cache.append(prova * 38.30 / netto)
    return _ritardo_cache[0]
