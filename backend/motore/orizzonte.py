# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""L'orizzonte degli eventi: raggi di luce intorno a un buco nero di Schwarzschild.

GEOMETRIA (Schwarzschild 1916). Unita' geometriche G = c = 1, lunghezze in unita' di M
(r_g = G M / c^2): orizzonte r = 2, sfera dei fotoni r = 3, ultima orbita circolare stabile
r = 6. Un raggio di luce resta nel piano che contiene il centro; con u = 1/r e l'angolo phi nel
piano vale l'equazione dell'orbita
    d^2u/dphi^2 = -u + 3 u^2,
con (du/dphi)^2 = 1/b^2 - u^2 (1 - 2u), b parametro d'impatto. Raggio della cattura (ombra
vista dall'infinito): b_c = sqrt(27) r_g (EHT Collaboration 2019, ApJL 875, L1, sez. 1).

INTEGRATORE. Lo stesso dello shader della finestra (frontend/js/orizzonte.js): Runge e Kutta
del quarto ordine in phi, passo PASSO_PHI; il raggio e' catturato quando u supera 1/2
(orizzonte), sfugge quando, allontanandosi, supera la distanza R_LONTANO; un raggio che dopo
PASSI_MAX passi (30 radianti, quasi cinque giri) non e' ne' catturato ne' sfuggito si conta
come catturato.

SFONDO. Le stelle del catalogo HYG (entro 150 pc) piu' brillanti della magnitudine 6,5, nelle
loro direzioni vere, come se il buco nero fosse vicino al Sole; colore del corpo nero alla
temperatura stimata dall'indice B-V con la formula di Ballesteros (2012, EPL 97, 34008).

VERIFICA (criteri fissati prima del calcolo):
1. parametro d'impatto critico: bisezione fra raggi catturati e sfuggiti, partenza da r = 1000;
   scarto relativo da sqrt(27) entro 1e-4;
2. deviazione della luce per b = 6, 10, 100 e 1000: integratore contro la quadratura
   indipendente dell'integrale esatto
       alpha = 2 * integrale da 0 a u0 di du / sqrt(1/b^2 - u^2 + 2u^3) - pi,
   con u0 radice piu' piccola di 1/b^2 - u^2 + 2u^3 = 0 (perielio); scarto relativo entro 1e-4.

CONFRONTO (non una soglia): diametro angolare dell'ombra 2 sqrt(27) G M / (c^2 D) per M87* e
Sgr A*, contro il diametro dell'anello misurato dall'Event Horizon Telescope.
"""
import math

import numpy as np

PASSO_PHI = 0.01
R_LONTANO = 2000.0
PASSI_MAX = 3000        # come lo shader: un raggio non risolto in 30 radianti si considera catturato
SOGLIA_BC = 1e-4
SOGLIA_DEVIAZIONE = 1e-4
B_DEVIAZIONE = (6.0, 10.0, 100.0, 1000.0)

G_SI = 6.67430e-11
C_M_S = 299792458.0
M_SOLE_KG = 1.988409870698051e30
PC_M = 3.0856775814913673e16
RAD_MICROARCSEC = 180 / math.pi * 3600e6

EHT = [
    {"id": "m87", "nome": "M87*", "massa": 6.5e9, "massa_errore": 0.7e9, "distanza_pc": 16.8e6, "distanza_errore_pc": 0.8e6,
     "anello_microarcsec": 42.0, "anello_errore": 3.0,
     "fonte": "Event Horizon Telescope Collaboration (2019), ApJL 875, L1"},
    {"id": "sgra", "nome": "Sgr A*", "massa": 4.297e6, "massa_errore": 0.012e6, "distanza_pc": 8277.0, "distanza_errore_pc": 9.0,
     "anello_microarcsec": 51.8, "anello_errore": 2.3,
     "fonte": ("Event Horizon Telescope Collaboration (2022), ApJL 930, L12; "
               "GRAVITY Collaboration (2022), A&A 657, L12")},
]


def _derivate(u, v):
    return v, -u + 3 * u * u


def raggio(b: float, r0: float, uscente: bool = False):
    """Integra un raggio da r0 con parametro d'impatto b. Restituisce (catturato, phi_totale)."""
    u = 1.0 / r0
    q = 1.0 / (b * b) - u * u * (1 - 2 * u)
    v = math.sqrt(max(q, 0.0)) * (-1 if uscente else 1)   # u cresce se il raggio va verso il centro
    phi = 0.0
    h = PASSO_PHI
    for _ in range(PASSI_MAX):
        k1u, k1v = _derivate(u, v)
        k2u, k2v = _derivate(u + 0.5 * h * k1u, v + 0.5 * h * k1v)
        k3u, k3v = _derivate(u + 0.5 * h * k2u, v + 0.5 * h * k2v)
        k4u, k4v = _derivate(u + h * k3u, v + h * k3v)
        un = u + h / 6 * (k1u + 2 * k2u + 2 * k3u + k4u)
        vn = v + h / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        if un > 0.5:
            return True, phi + h
        if un < 1.0 / R_LONTANO and vn < 0:
            # ultimo tratto: si interpola il punto in cui u torna al valore di partenza
            return False, phi + h
        u, v = un, vn
        phi += h
    return True, phi


def b_critico(r0: float = 1000.0) -> float:
    a, c = 4.0, 7.0       # 4 catturato, 7 sfuggito
    for _ in range(60):
        m = (a + c) / 2
        if raggio(m, r0)[0]:
            a = m
        else:
            c = m
    return (a + c) / 2


def deviazione_integratore(b: float) -> float:
    """Deviazione per un raggio che arriva dall'infinito: si parte molto lontano e si segue fino
    a quando torna alla stessa distanza; la deviazione e' phi totale meno pi, piu' i due tratti
    mancanti fra la distanza di partenza e l'infinito (integrale esatto, piccolo)."""
    r0 = 1e5 * b
    u0 = 1.0 / r0
    u = u0
    q = 1.0 / (b * b) - u * u * (1 - 2 * u)
    v = math.sqrt(q)
    phi = 0.0
    h = PASSO_PHI
    while True:
        k1u, k1v = _derivate(u, v)
        k2u, k2v = _derivate(u + 0.5 * h * k1u, v + 0.5 * h * k1v)
        k3u, k3v = _derivate(u + 0.5 * h * k2u, v + 0.5 * h * k2v)
        k4u, k4v = _derivate(u + h * k3u, v + h * k3v)
        un = u + h / 6 * (k1u + 2 * k2u + 2 * k3u + k4u)
        vn = v + h / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        if vn < 0 and un < u0:
            # interpolazione lineare del punto in cui u = u0
            f = (u - u0) / (u - un)
            phi += f * h
            break
        u, v = un, vn
        phi += h
    # tratti fra r0 e l'infinito: per u piccolo phi ~ b u, uno per lato
    coda = 2 * math.asin(min(1.0, b * u0))
    return phi + coda - math.pi


def deviazione_esatta(b: float) -> float:
    """Quadratura dell'integrale esatto con la sostituzione u = u0 (1 - t^2), che toglie la
    singolarita' al perielio."""
    radici = np.roots([2.0, -1.0, 0.0, 1.0 / (b * b)])
    reali = sorted(r.real for r in radici if abs(r.imag) < 1e-12 and r.real > 0)
    u0 = reali[0]
    f = lambda u: 1.0 / (b * b) - u * u + 2 * u ** 3
    # Gauss e Legendre su t in (0, 1): du = -2 u0 t dt
    t, w = np.polynomial.legendre.leggauss(400)
    t = 0.5 * (t + 1)
    w = 0.5 * w
    u = u0 * (1 - t * t)
    integrando = 2 * u0 * t / np.sqrt(np.maximum(f(u), 1e-300))
    return float(2 * np.sum(w * integrando) - math.pi)


def ombre() -> list:
    uscita = []
    for e in EHT:
        rg = G_SI * e["massa"] * M_SOLE_KG / C_M_S ** 2
        theta = 2 * math.sqrt(27) * rg / (e["distanza_pc"] * PC_M) * RAD_MICROARCSEC
        # errore propagato da massa e distanza (relativi, in quadratura)
        err = theta * math.hypot(e["massa_errore"] / e["massa"], e["distanza_errore_pc"] / e["distanza_pc"])
        uscita.append({**e, "ombra_microarcsec": theta, "ombra_errore": err,
                       "raggio_gravitazionale_km": rg / 1000})
    return uscita


def verifica() -> dict:
    bc = b_critico()
    righe = []
    for b in B_DEVIAZIONE:
        a = deviazione_integratore(b)
        e = deviazione_esatta(b)
        righe.append({"b": b, "integratore": a, "esatta": e, "scarto_relativo": (a - e) / e})
    scarto_bc = (bc - math.sqrt(27)) / math.sqrt(27)
    return {
        "superata": abs(scarto_bc) <= SOGLIA_BC and all(abs(r["scarto_relativo"]) <= SOGLIA_DEVIAZIONE for r in righe),
        "b_critico": bc, "b_critico_esatto": math.sqrt(27), "scarto_b_critico": scarto_bc,
        "deviazioni": righe, "soglia_bc": SOGLIA_BC, "soglia_deviazione": SOGLIA_DEVIAZIONE,
        "passo_phi": PASSO_PHI, "ombre": ombre(),
        "fonte": "Schwarzschild (1916); b_c = sqrt(27) GM/c^2: Event Horizon Telescope Collaboration (2019), ApJL 875, L1, § 1",
    }


# tabella dei colori del corpo nero: N_COLORI temperature in scala logaritmica fra 10^LOG_T[0] e
# 10^LOG_T[1] kelvin; lo shader la legge come una texture
N_COLORI = 64
LOG_T = (3.0, 4.7)
MAG_SFONDO = 6.5


def tabella_colori() -> list:
    from .evoluzione import colore_corpo_nero
    return [colore_corpo_nero(10 ** x) for x in np.linspace(LOG_T[0], LOG_T[1], N_COLORI)]


def teff_ballesteros(bv):
    """Temperatura efficace dall'indice di colore B-V (Ballesteros 2012, EPL 97, 34008)."""
    return 4600.0 * (1.0 / (0.92 * bv + 1.7) + 1.0 / (0.92 * bv + 0.62))


def stelle_sfondo() -> list:
    """[ascensione retta, declinazione (gradi), magnitudine, indice nella tabella dei colori]."""
    from . import dati
    if not dati.disponibile("hyg.npz"):
        return []
    h = np.load(dati.percorso("hyg.npz"))
    m = h["mag"]
    ok = np.isfinite(m) & (m <= MAG_SFONDO)
    bv = np.where(np.isfinite(h["ci"]), h["ci"], 0.65)[ok]
    lt = np.log10(teff_ballesteros(np.clip(bv, -0.4, 2.0)))
    k = np.clip(np.round((lt - LOG_T[0]) / (LOG_T[1] - LOG_T[0]) * (N_COLORI - 1)), 0, N_COLORI - 1)
    return [[round(float(a), 4), round(float(d), 4), round(float(g), 2), int(c)]
            for a, d, g, c in zip(h["ra"][ok] * 15.0, h["dec"][ok], m[ok], k)]   # HYG: ascensione retta in ore


def masse_predefinite() -> list:
    """Masse dei buchi neri proposti nella finestra: due stellari dal catalogo del planetario, i
    due fotografati dall'Event Horizon Telescope."""
    from .buchi_neri import BUCHI_NERI
    per_id = {b["id"]: b for b in BUCHI_NERI}
    uscita = [{"id": k, "nome": per_id[k]["nome"], "massa": per_id[k]["massa"][0]} for k in ("cygx1", "gaiabh3")]
    return uscita + [{"id": e["id"], "nome": e["nome"], "massa": e["massa"]} for e in EHT]


def descrizione() -> dict:
    return {"tipo": "orizzonte", "ombre": ombre(), "masse": masse_predefinite(), "passo_phi": PASSO_PHI, "r_lontano": R_LONTANO,
            "passi_max": PASSI_MAX, "colori": tabella_colori(), "log_t": list(LOG_T),
            "stelle": stelle_sfondo(), "mag_sfondo": MAG_SFONDO,
            "fonte_disco": "Shakura N. I., Sunyaev R. A. (1973), A&A 24, 337",
            "fonte_ombra": "Event Horizon Telescope Collaboration (2019), ApJL 875, L1",
            "fonte_stelle": "HYG v4.1; Ballesteros F. J. (2012), EPL 97, 34008",
            "fonte_geometria": "Schwarzschild (1916); Misner, Thorne & Wheeler (1973), Gravitation, § 25, § 31"}
