# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Buchi neri misurati: il buco nero supermassiccio al centro della Galassia e nove buchi neri
di massa stellare in sistemi binari, con massa e distanza dai lavori originali.

Posizioni (ICRS): per Gaia BH1, BH2 e BH3 le coordinate delle tabelle dei lavori (epoca Gaia
DR3, J2016,0); per gli altri SIMBAD tramite il risolutore Sesame del CDS
(SkyCoord.from_name), consultato il 26/11/2026. Distanze dai lavori: parallasse radio (VLBA,
VLBI, EVN) o di Gaia, oppure orbite stellari intorno a Sgr A*; per A0620-00 da un modello
fotometrico della stella compagna. Gaia BH3: 590,6 ± 5,7 pc, inverso della parallasse
della soluzione combinata (1,6933 ± 0,0164 mas; il lavoro scrive circa 590 pc).

Sgr A* si disegna alla sua posizione misurata (8277 pc, GRAVITY 2022); il modello della
Galassia (McMillan 2017) pone il centro a 8210 pc: i due punti distano circa 67 pc.

Raggio di Schwarzschild: r_s = 2 G M / c^2 (orizzonte di un buco nero senza rotazione).

VERIFICA (criterio fissato prima del calcolo): per Gaia BH1, BH2 e BH3 la massa del buco nero
si ricava con la terza legge di Keplero dal periodo, dal semiasse e dalla massa della stella
compagna pubblicati, e deve cadere entro un sigma pubblicato della massa del lavoro.
In unita' di UA, anni e masse solari: a^3 / P^2 = M_tot (BH1, BH2: a e' il semiasse
dell'orbita relativa); per BH3 il lavoro da' il semiasse a1 dell'orbita della gigante, per cui
a1^3 / P^2 = M_bh^3 / (M_bh + M_stella)^2, risolta per M_bh.
"""
import math

import numpy as np

from . import cataloghi

G_SI = 6.67430e-11            # CODATA 2018
C_M_S = 299792458.0
M_SOLE_KG = 1.988409870698051e30
# a^3 / P^2 = M vale esatta con l'anno definito dalla costante di Gauss (365,2569 giorni); con
# l'anno giuliano l'errore relativo e' 4e-5, trascurabile rispetto agli errori delle masse
ANNO_GIORNI = 365.25

F = {
    "gravity2022": "GRAVITY Collaboration (2022), A&A 657, L12",
    "elbadry2023a": "El-Badry K. et al. (2023), MNRAS 518, 1057",
    "elbadry2023b": "El-Badry K. et al. (2023), MNRAS 521, 4323",
    "panuzzo2024": "Gaia Collaboration, Panuzzo P. et al. (2024), A&A 686, L2",
    "millerjones2021": "Miller-Jones J. C. A. et al. (2021), Science 371, 1046",
    "millerjones2009": "Miller-Jones J. C. A. et al. (2009), ApJ 706, L230",
    "khargharia2010": "Khargharia J., Froning C. S., Robinson E. L. (2010), ApJ 716, 1105",
    "cantrell2010": "Cantrell A. G. et al. (2010), ApJ 710, 1127",
    "reid2014": "Reid M. J. et al. (2014), ApJ 796, 2",
    "atri2020": "Atri P. et al. (2020), MNRAS 493, 81",
    "simbad": "SIMBAD (CDS), Sesame, 2026-11-26",
}

# massa e distanza: [valore, errore in meno, errore in piu']; distanza in pc
BUCHI_NERI = [
    {"id": "sgra", "nome": "Sgr A*", "classe": "supermassiccio", "ra": 266.41681662, "dec": -29.00782497,
     "fonte_posizione": "simbad", "massa": [4.297e6, 0.012e6, 0.012e6], "fonte_massa": "gravity2022",
     "nota_massa": "errore statistico; sistematico circa 40.000 masse solari",
     "distanza": [8277.0, 9.0, 9.0], "fonte_distanza": "gravity2022", "metodo": "orbite_stellari",
     "compagna": None, "periodo_giorni": None},
    {"id": "gaiabh1", "nome": "Gaia BH1", "classe": "binaria_quieta", "ra": 262.17120816, "dec": -0.58109202,
     "fonte_posizione": "elbadry2023a", "massa": [9.62, 0.18, 0.18], "fonte_massa": "elbadry2023a",
     "distanza": [477.0, 4.0, 4.0], "fonte_distanza": "elbadry2023a", "metodo": "parallasse_gaia",
     "compagna": {"tipo": "nana_g", "massa": [0.93, 0.05]}, "periodo_giorni": 185.59,
     "orbita": {"P_giorni": [185.59, 0.05], "a_ua": [1.40, 0.01], "a_tipo": "relativa"}},
    {"id": "gaiabh2", "nome": "Gaia BH2", "classe": "binaria_quieta", "ra": 207.56971624, "dec": -59.2390050,
     "fonte_posizione": "elbadry2023b", "massa": [8.94, 0.34, 0.34], "fonte_massa": "elbadry2023b",
     "distanza": [1160.0, 20.0, 20.0], "fonte_distanza": "elbadry2023b", "metodo": "parallasse_gaia",
     "compagna": {"tipo": "gigante_rossa", "massa": [1.07, 0.19]}, "periodo_giorni": 1276.7,
     "orbita": {"P_giorni": [1276.7, 0.6], "a_ua": [4.96, 0.08], "a_tipo": "relativa"}},
    {"id": "gaiabh3", "nome": "Gaia BH3", "classe": "binaria_quieta", "ra": 294.8278625082, "dec": 14.9309796086,
     "fonte_posizione": "panuzzo2024", "massa": [32.70, 0.82, 0.82], "fonte_massa": "panuzzo2024",
     "distanza": [590.6, 5.7, 5.7], "fonte_distanza": "panuzzo2024", "metodo": "parallasse_gaia",
     "compagna": {"tipo": "gigante_alone", "massa": [0.76, 0.05]}, "periodo_giorni": 4253.1,
     "orbita": {"P_giorni": [4253.1, 98.5], "a_ua": [16.17, 0.27], "a_tipo": "stella"}},
    {"id": "cygx1", "nome": "Cygnus X-1", "classe": "binaria_x", "ra": 299.59031556, "dec": 35.20160681,
     "fonte_posizione": "simbad", "massa": [21.2, 2.2, 2.2], "fonte_massa": "millerjones2021",
     "distanza": [2220.0, 170.0, 180.0], "fonte_distanza": "millerjones2021", "metodo": "parallasse_radio",
     "compagna": {"tipo": "supergigante_o", "massa": None}, "periodo_giorni": 5.6},
    {"id": "v404cyg", "nome": "V404 Cygni", "classe": "binaria_x", "ra": 306.01593627, "dec": 33.86721143,
     "fonte_posizione": "simbad", "massa": [9.0, 0.6, 0.2], "fonte_massa": "khargharia2010",
     "distanza": [2390.0, 140.0, 140.0], "fonte_distanza": "millerjones2009", "metodo": "parallasse_radio",
     "compagna": {"tipo": "gigante_k", "massa": None}, "periodo_giorni": None},
    {"id": "a0620", "nome": "A0620-00 (V616 Mon)", "classe": "binaria_x", "ra": 95.68559327, "dec": -0.34563624,
     "fonte_posizione": "simbad", "massa": [6.61, 0.25, 0.25], "fonte_massa": "cantrell2010",
     "distanza": [1060.0, 120.0, 120.0], "fonte_distanza": "cantrell2010", "metodo": "fotometrico",
     "compagna": None, "periodo_giorni": None},
    {"id": "grs1915", "nome": "GRS 1915+105", "classe": "binaria_x", "ra": 288.798149, "dec": 10.945807,
     "fonte_posizione": "simbad", "massa": [12.4, 1.8, 2.0], "fonte_massa": "reid2014",
     "distanza": [8600.0, 1600.0, 2000.0], "fonte_distanza": "reid2014", "metodo": "parallasse_radio",
     "compagna": {"tipo": "gigante_k", "massa": None}, "periodo_giorni": None},
    {"id": "maxij1820", "nome": "MAXI J1820+070", "classe": "binaria_x", "ra": 275.09142659, "dec": 7.18535691,
     "fonte_posizione": "simbad", "massa": [9.2, 1.3, 1.3], "fonte_massa": "atri2020",
     "distanza": [2960.0, 330.0, 330.0], "fonte_distanza": "atri2020", "metodo": "parallasse_radio",
     "compagna": None, "periodo_giorni": None},
]


def raggio_schwarzschild_km(massa_msole: float) -> float:
    return 2 * G_SI * massa_msole * M_SOLE_KG / C_M_S ** 2 / 1000.0


def elenco() -> dict:
    ra = np.array([b["ra"] for b in BUCHI_NERI])
    dec = np.array([b["dec"] for b in BUCHI_NERI])
    d = np.array([b["distanza"][0] for b in BUCHI_NERI])
    xyz = cataloghi._cartesiane(ra, dec, d)
    uscita = []
    for b, p in zip(BUCHI_NERI, xyz):
        voce = {k: v for k, v in b.items() if k not in ("orbita",)}
        voce["pos_pc"] = [float(x) for x in p]
        voce["raggio_schwarzschild_km"] = raggio_schwarzschild_km(b["massa"][0])
        voce["fonte_massa"] = F[b["fonte_massa"]]
        voce["fonte_distanza"] = F[b["fonte_distanza"]]
        voce["fonte_posizione"] = F[b["fonte_posizione"]]
        uscita.append(voce)
    return {"tipo": "buchi_neri", "buchi_neri": uscita, "sistema": "eclittica J2000, eliocentrica, parsec"}


def _massa_keplero(o: dict, m_stella: float) -> float:
    P = o["P_giorni"][0] / ANNO_GIORNI
    a = o["a_ua"][0]
    k = a ** 3 / P ** 2
    if o["a_tipo"] == "relativa":
        return k - m_stella
    # a1 e' il semiasse dell'orbita della stella: M^3 / (M + m)^2 = a1^3 / P^2, per bisezione
    lo, hi = 0.0, 1000.0
    for _ in range(200):
        m = (lo + hi) / 2
        if m ** 3 / (m + m_stella) ** 2 < k:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def verifica() -> dict:
    righe = []
    for b in BUCHI_NERI:
        if "orbita" not in b:
            continue
        m = _massa_keplero(b["orbita"], b["compagna"]["massa"][0])
        pub, sigma = b["massa"][0], b["massa"][1]
        righe.append({"corpo": b["nome"], "massa_keplero": m, "massa_pubblicata": pub, "sigma": sigma,
                      "scarto_sigma": (m - pub) / sigma, "P_giorni": b["orbita"]["P_giorni"][0],
                      "a_ua": b["orbita"]["a_ua"][0], "a_tipo": b["orbita"]["a_tipo"],
                      "massa_stella": b["compagna"]["massa"][0], "fonte": F[b["fonte_massa"]]})
    return {"superata": all(abs(r["scarto_sigma"]) <= 1 for r in righe), "righe": righe, "soglia_sigma": 1.0}
