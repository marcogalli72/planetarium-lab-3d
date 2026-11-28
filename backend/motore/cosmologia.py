# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Espansione dell'universo: ΛCDM di Planck 2018 e w0waCDM di DESI DR2, con astropy.cosmology.

Modelli piatti. Energia oscura con equazione di stato w(a) = w0 + wa (1 - a) (Chevallier e
Polarski 2001; Linder 2003), la parametrizzazione usata da DESI. Per il futuro (a > 1) la
formula si estende oltre i dati che la misurano: e' un'estrapolazione del modello.

- Planck 2018: realizzazione Planck18 di astropy, cioe' Planck Collaboration 2020 (A&A 641,
  A6), tabella 2, colonna TT,TE,EE+lowE+lensing+BAO.
- DESI DR2: DESI Collaboration 2025 (Phys. Rev. D, arXiv 2503.14738), tabella 5, modello
  w0waCDM, combinazioni con la radiazione cosmica di fondo (CMB) e con tre cataloghi di
  supernove. Omega_m di DESI comprende i neutrini (somma delle masse 0,06 eV); astropy vuole
  la materia senza neutrini massivi, quindi si sottrae Omega_nu = 0,06 / (93,14 h^2).

- Einstein e de Sitter (1932, PNAS 18, 213): universo piatto di sola materia, senza energia
  oscura e senza radiazione, con la H0 di Planck 2018. L'eta' e' 2/(3 H0), circa 9,6 miliardi
  di anni: meno dell'eta' degli ammassi globulari piu' vecchi, 13,32 ± 0,1 (statistico)
  ± 0,5 (sistematico) miliardi di anni (Valcin e colleghi 2020, JCAP 12, 002).

L'energia oscura non agisce sui sistemi legati (Sistema Solare, Galassia, Gruppo Locale): cambia
l'allontanamento delle galassie lontane e il futuro dell'espansione.

Funzioni con ingressi e uscite numeriche semplici (regola 6 del piano).
"""
import math

import numpy as np

MODELLI = {
    "planck18": {"tipo": "LCDM", "fonte": "Planck Collaboration 2020, A&A 641, A6, tab. 2 (TT,TE,EE+lowE+lensing+BAO)",
                 "H0": 67.66, "Om": 0.3111, "w0": -1.0, "wa": 0.0},
    "desi_cmb": {"tipo": "w0waCDM", "fonte": "DESI Collaboration 2025, tab. 5 (DESI+CMB)",
                 "H0": 63.6, "Om": 0.353, "w0": -0.42, "wa": -1.75, "significativita_sigma": 3.1},
    "desi_cmb_pantheon": {"tipo": "w0waCDM", "fonte": "DESI Collaboration 2025, tab. 5 (DESI+CMB+Pantheon+)",
                          "H0": 67.51, "Om": 0.3114, "w0": -0.838, "wa": -0.62, "significativita_sigma": 2.8},
    "desi_cmb_union3": {"tipo": "w0waCDM", "fonte": "DESI Collaboration 2025, tab. 5 (DESI+CMB+Union3)",
                        "H0": 65.91, "Om": 0.3275, "w0": -0.667, "wa": -1.09, "significativita_sigma": 3.8},
    "desi_cmb_desy5": {"tipo": "w0waCDM", "fonte": "DESI Collaboration 2025, tab. 5 (DESI+CMB+DESY5)",
                       "H0": 66.74, "Om": 0.3191, "w0": -0.752, "wa": -0.86, "significativita_sigma": 4.2},
    "einstein_de_sitter": {"tipo": "EdS", "fonte": "Einstein & de Sitter 1932, PNAS 18, 213; H0: Planck 2018",
                           "H0": 67.66, "Om": 1.0, "w0": None, "wa": 0.0},
}
# Eta' degli ammassi globulari piu' vecchi: statistico e sistematico (Gyr)
AMMASSI_GLOBULARI = {"eta_gyr": 13.32, "stat_gyr": 0.1, "sist_gyr": 0.5,
                     "fonte": "Valcin et al. 2020, JCAP 12, 002 (arXiv 2007.06594)"}
# Valori pubblicati per la verifica (Planck 2020, tab. 2, stessa colonna)
PLANCK18_PUBBLICATO = {"eta_gyr": (13.787, 0.020), "H0": (67.66, 0.42)}
FUTURO_GYR = 50.0
KM_PER_MPC = 3.0856775814913673e19
GYR_S = 365.25 * 86400.0 * 1e9

_cache = {}


def modello(nome: str):
    """L'oggetto cosmologia di astropy per il modello richiesto."""
    if nome not in MODELLI:
        raise ValueError("modello_cosmologico_sconosciuto")
    import astropy.units as u
    from astropy.cosmology import FlatLambdaCDM, Flatw0waCDM, Planck18
    if nome == "planck18":
        return Planck18
    p = MODELLI[nome]
    if p["tipo"] == "EdS":
        # sola materia: senza radiazione (Tcmb0 = 0) l'energia oscura risulta nulla
        return FlatLambdaCDM(H0=p["H0"], Om0=1.0, Tcmb0=0.0 * u.K, name=nome)
    h = p["H0"] / 100.0
    onu = 0.06 / 93.14 / h ** 2
    return Flatw0waCDM(H0=p["H0"], Om0=p["Om"] - onu, w0=p["w0"], wa=p["wa"], Tcmb0=2.7255 * u.K,
                       Neff=3.044, m_nu=[0.0, 0.0, 0.06] * u.eV, name=nome)


def espansione(nome: str) -> dict:
    """Fattore di scala a(t) e parametro di Hubble H(t) dal Big Bang a FUTURO_GYR dopo oggi.

    t(a) = integrale da 0 ad a di da' / (a' H(a')), calcolato per tratti con scipy.quad su una
    griglia logaritmica in a; H(a) dalla funzione E(z) di astropy (materia, radiazione con
    neutrini, energia oscura). Eta' e H di oggi si ricavano dalla tabella (a = 1).
    """
    if nome in _cache:
        return _cache[nome]
    from scipy.integrate import quad
    cosmo = modello(nome)
    H0_s = cosmo.H0.value / KM_PER_MPC                       # 1/s

    def H(a):
        return H0_s * float(cosmo.efunc(1.0 / a - 1.0))

    def integrando(lna):
        return 1.0 / H(math.exp(lna)) / GYR_S                # dt = d(ln a) / H

    lna = np.linspace(math.log(1e-8), math.log(200.0), 3000)
    t = np.zeros_like(lna)
    a_0 = math.exp(lna[0])
    if cosmo.Ogamma0 > 0:   # era della radiazione
        t[0] = a_0 ** 2 / (2 * H0_s * math.sqrt(cosmo.Ogamma0 * (1 + 0.2271 * cosmo.Neff))) / GYR_S
    else:                   # sola materia: t = 2/3 a^(3/2) / (H0 sqrt(Om))
        t[0] = 2 / 3 * a_0 ** 1.5 / (H0_s * math.sqrt(cosmo.Om0)) / GYR_S
    for k in range(1, len(lna)):
        t[k] = t[k - 1] + quad(integrando, lna[k - 1], lna[k], epsabs=0, epsrel=1e-10)[0]
    # eta' di oggi (a = 1): dal punto della griglia che precede a = 1, con lo stesso integrale
    k0 = int(np.searchsorted(lna, 0.0)) - 1
    eta = float(t[k0] + quad(integrando, lna[k0], 0.0, epsabs=0, epsrel=1e-12)[0])
    # H di oggi dalla tabella t(a): derivata di ln a rispetto a t in a = 1 (differenze centrate)
    h = 1e-4
    t_meno = eta - quad(integrando, -h, 0.0, epsabs=0, epsrel=1e-12)[0]
    t_piu = eta + quad(integrando, 0.0, h, epsabs=0, epsrel=1e-12)[0]
    H0_tabella = 2 * h / (t_piu - t_meno) / GYR_S * KM_PER_MPC
    # tabella per l'interfaccia: dal Big Bang a oggi + FUTURO_GYR, 400 punti in t
    tt = np.linspace(0.0, eta + FUTURO_GYR, 401)[1:]
    ok = tt <= t[-1]
    tt = tt[ok]
    aa = np.exp(np.interp(tt, t, lna))
    HH = np.array([H(x) * KM_PER_MPC for x in aa])
    # parametro di decelerazione oggi: q = -1 - (dH/dt) / H^2
    dH_dt = (H(math.exp(h)) - H(math.exp(-h))) / ((t_piu - t_meno) * GYR_S)
    q0 = -1.0 - dH_dt / H(1.0) ** 2
    p = MODELLI[nome]
    uscita = {
        "nome": nome, "tipo": p["tipo"], "fonte": p["fonte"], "parametri": p,
        "eta_gyr": eta, "H0_tabella_km_s_mpc": float(H0_tabella), "H0_km_s_mpc": float(cosmo.H0.value),
        "Ode0": float(cosmo.Ode0), "q0": float(q0),
        "eta_astropy_gyr": float(cosmo.age(0).value),
        "t_gyr": tt.round(5).tolist(), "a": aa.tolist(), "H_km_s_mpc": HH.round(4).tolist(),
        "futuro_gyr": FUTURO_GYR,
    }
    _cache[nome] = uscita
    return uscita


def descrizione(nome: str = "planck18") -> dict:
    """Modello richiesto e, per confronto, Planck 2018."""
    return {"modello": espansione(nome), "riferimento": espansione("planck18") if nome != "planck18" else None,
            "modelli": {k: {"tipo": v["tipo"], "fonte": v["fonte"]} for k, v in MODELLI.items()}}
