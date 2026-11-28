# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Esportazione di uno scenario in un notebook Jupyter autonomo.

Il notebook contiene lo stato iniziale esatto (dopo le modifiche dell'esperimento) e
ricostruisce la stessa simulazione con REBOUND e REBOUNDx, senza dipendere dal Planetarium:
chi lo riceve puo' ripetere, controllare e modificare il calcolo.
"""
import json

from . import effemeridi, fisica, poli
from .simulazione import Simulazione


def _cella_testo(testo: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": testo.strip("\n").splitlines(keepends=True)}


def _cella_codice(codice: str) -> dict:
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": codice.strip("\n").splitlines(keepends=True)}


def notebook(scenario: dict, lingua: str = "it") -> dict:
    jd = effemeridi.tempo(scenario.get("data_utc")).tdb
    from .evoluzione import Stella
    from .sessione import stella_valida
    massa_stella = stella_valida(scenario.get("stella"))
    stella = Stella(massa_stella) if massa_stella != 1.0 else None
    sim = Simulazione(jd, bool(scenario.get("satelliti")), scenario.get("effetti"), scenario.get("modifiche"), stella)
    e = sim.effetti
    en = lingua == "en"

    armoniche = {}
    if e["schiacciamento"]:
        for i, (j2, j4, r, fonte) in fisica.ARMONICHE.items():
            if i in sim.ids and i not in sim.baricentri:
                armoniche[i] = {"J2": j2, "J4": j4, "R_eq_km": r, "polo_icrf": list(poli.versore(i, jd)), "fonte": fonte}
    maree = None
    if e["maree"] and "terra" in sim.ids:
        maree = {"k2": fisica.MAREE_TERRA["k2"], "tau_s": fisica.ritardo_mareale_s(), "rotazione_h": 23.9345}

    dati = {
        "data_utc": effemeridi.jd_a_iso(jd), "jd_tdb": jd,
        "unita": "UA, giorni, G = 1 (massa = GM in UA^3/giorno^2); ICRF, origine nel baricentro del Sistema Solare",
        "effetti": e, "modifiche": sim.modifiche, "stella_massa_iniziale": massa_stella,
        "c_ua_giorno": fisica.C_UA_G, "armoniche": armoniche, "maree": maree,
        "corpi": sim.iniziale,
    }
    titolo = "Planetarium: scenario exported" if en else "Planetarium: scenario esportato"
    intro = (f"""# {titolo}

Start: **{dati['data_utc']}** (JD TDB {jd:.6f}). Bodies: {len(sim.ids)}.
Initial state: JPL DE440{' + JPL Horizons for the moons' if scenario.get('satelliti') else ''}, then the experiment's changes.
Physics: REBOUND IAS15; relativity `{e['relativita']}`; J2/J4 {'yes' if e['schiacciamento'] else 'no'}; Earth tides {'yes' if e['maree'] else 'no'} (REBOUNDx).
Changes: `{json.dumps(sim.modifiche)}`

Requirements: `pip install rebound==5.2.3 reboundx==5.1.0 numpy matplotlib`""" if en else f"""# {titolo}

Partenza: **{dati['data_utc']}** (JD TDB {jd:.6f}). Corpi: {len(sim.ids)}.
Stato iniziale: JPL DE440{' + JPL Horizons per i satelliti' if scenario.get('satelliti') else ''}, poi le modifiche dell'esperimento.
Fisica: REBOUND IAS15; relativita' `{e['relativita']}`; J2/J4 {'si' if e['schiacciamento'] else 'no'}; maree terrestri {'si' if e['maree'] else 'no'} (REBOUNDx).
Modifiche: `{json.dumps(sim.modifiche)}`

Requisiti: `pip install rebound==5.2.3 reboundx==5.1.0 numpy matplotlib`""")

    costruzione = f'''import json, math
import numpy as np
import rebound, reboundx

DATI = json.loads(r"""{json.dumps(dati)}""")

sim = rebound.Simulation()
sim.G = 1.0
sim.integrator = "ias15"
for c in DATI["corpi"]:
    sim.add(m=c["m"], r=c["r"], x=c["xyz"][0], y=c["xyz"][1], z=c["xyz"][2],
            vx=c["vxyz"][0], vy=c["vxyz"][1], vz=c["vxyz"][2])
    sim.particles[-1].name = c["id"]
sim.collision = "line"
sim.collision_resolve = "merge"

rx = reboundx.Extras(sim)
UA_KM = 149597870.7
e = DATI["effetti"]
if e["relativita"] != "nessuna":
    gr = rx.load_force("gr_full" if e["relativita"] == "completa" else "gr")
    rx.add_force(gr)
    gr.params["c"] = DATI["c_ua_giorno"]
if DATI["armoniche"]:
    h = rx.load_force("gravitational_harmonics")
    rx.add_force(h)
    for nome, a in DATI["armoniche"].items():
        p = sim.particles[nome]
        p.params["J2"], p.params["J4"] = a["J2"], a["J4"]
        p.params["R_eq"] = a["R_eq_km"] / UA_KM
        p.params["Omega"] = rebound.Vec3d(a["polo_icrf"])
if DATI["maree"]:
    m = rx.load_force("tides_constant_time_lag")
    rx.add_force(m)
    p = sim.particles["terra"]
    p.params["tctl_k2"] = DATI["maree"]["k2"]
    p.params["tctl_tau"] = DATI["maree"]["tau_s"] / 86400
    p.params["OmegaMag"] = 2 * math.pi / (DATI["maree"]["rotazione_h"] / 24)

def energia():
    if e["relativita"] == "completa":
        en = rx.gr_full_hamiltonian(gr)
    elif e["relativita"] == "sole":
        en = rx.gr_hamiltonian(gr)
    else:
        en = sim.energy()
    if DATI["armoniche"]:
        en += rx.gravitational_harmonics_potential()
    return en

E0 = energia()
print(sim.N, [p.name for p in sim.particles])
'''
    integrazione = '''ANNI = 10          # durata della simulazione / duration (years)
PUNTI = 2000
eps = math.radians(84381.448 / 3600)          # ICRF -> eclittica J2000 / ecliptic J2000
R = np.array([[1, 0, 0], [0, math.cos(eps), math.sin(eps)], [0, -math.sin(eps), math.cos(eps)]])
tracce = {p.name: [] for p in sim.particles}
for t in np.linspace(0, ANNI * 365.25, PUNTI):
    sim.integrate(t)
    for p in sim.particles:
        tracce[p.name].append(R @ np.array(p.xyz))
print("errore relativo sull'energia / relative energy error:", abs((energia() - E0) / E0))
'''
    grafico = '''import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(8, 8))
for nome, punti in tracce.items():
    if not punti:
        continue
    P = np.array(punti)
    ax.plot(P[:, 0], P[:, 1], lw=0.8, label=nome)
ax.set_aspect("equal"); ax.set_xlabel("x [UA / AU]"); ax.set_ylabel("y [UA / AU]")
ax.set_title("Eclittica J2000, baricentro / J2000 ecliptic, barycentre")
ax.legend(fontsize=7, ncol=2); plt.show()
'''
    celle = [_cella_testo(intro), _cella_codice(costruzione), _cella_codice(integrazione), _cella_codice(grafico)]
    return {
        "nbformat": 4, "nbformat_minor": 5,
        "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                     "language_info": {"name": "python"}},
        "cells": celle,
    }
