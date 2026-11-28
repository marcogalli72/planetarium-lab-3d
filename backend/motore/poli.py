# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Poli nord di rotazione secondo il rapporto IAU WGCCRE 2015 (Archinal e colleghi, 2018).

Ascensione retta e declinazione nel sistema ICRF, in gradi, funzione del tempo:
d = giorni dal J2000 (TDB), T = secoli giuliani dal J2000. Sono incluse tutte le
correzioni lineari e periodiche del rapporto, comprese quelle grandi della Luna,
di Marte e di Nettuno.
"""
import math

J2000 = 2451545.0
# I modelli IAU descrivono l'orientamento attuale: lontano nel tempo (regime secolare)
# l'asse resta quello del limite di DE440s (dal 1849 al 2150) invece di essere estrapolato.
D_MIN, D_MAX = 2396758.5 - J2000, 2506331.5 - J2000


def _s(gradi):
    return math.sin(math.radians(gradi))


def _c(gradi):
    return math.cos(math.radians(gradi))


def _luna(d, T):
    E = {
        1: 125.045 - 0.0529921 * d, 2: 250.089 - 0.1059842 * d,
        3: 260.008 + 13.0120009 * d, 4: 176.625 + 13.3407154 * d,
        6: 311.589 + 26.4057084 * d, 7: 134.963 + 13.0649930 * d,
        10: 15.134 - 0.1589763 * d, 13: 25.053 + 12.9590088 * d,
    }
    ra = (269.9949 + 0.0031 * T - 3.8787 * _s(E[1]) - 0.1204 * _s(E[2]) + 0.0700 * _s(E[3])
          - 0.0172 * _s(E[4]) + 0.0072 * _s(E[6]) - 0.0052 * _s(E[10]) + 0.0043 * _s(E[13]))
    dec = (66.5392 + 0.0130 * T + 1.5419 * _c(E[1]) + 0.0239 * _c(E[2]) - 0.0278 * _c(E[3])
           + 0.0068 * _c(E[4]) - 0.0029 * _c(E[6]) + 0.0009 * _c(E[7]) + 0.0008 * _c(E[10])
           - 0.0009 * _c(E[13]))
    return ra, dec


def _marte(d, T):
    ra = (317.269202 - 0.10927547 * T
          + 0.000068 * _s(198.991226 + 19139.4819985 * T)
          + 0.000238 * _s(226.292679 + 38280.8511281 * T)
          + 0.000052 * _s(249.663391 + 57420.7251593 * T)
          + 0.000009 * _s(266.183510 + 76560.6367950 * T)
          + 0.419057 * _s(79.398797 + 0.5042615 * T))
    dec = (54.432516 - 0.05827105 * T
           + 0.000051 * _c(122.433576 + 19139.9407476 * T)
           + 0.000141 * _c(43.058401 + 38280.8753272 * T)
           + 0.000031 * _c(57.663379 + 57420.7517205 * T)
           + 0.000005 * _c(79.476401 + 76560.6495004 * T)
           + 1.591274 * _c(166.325722 + 0.5042615 * T))
    return ra, dec


def _giove(d, T):
    Ja, Jb, Jc = 99.360714 + 4850.4046 * T, 175.895369 + 1191.9605 * T, 300.323162 + 262.5475 * T
    Jd, Je = 114.012305 + 6070.2476 * T, 49.511251 + 64.3000 * T
    ra = (268.056595 - 0.006499 * T + 0.000117 * _s(Ja) + 0.000938 * _s(Jb)
          + 0.001432 * _s(Jc) + 0.000030 * _s(Jd) + 0.002150 * _s(Je))
    dec = (64.495303 + 0.002413 * T + 0.000050 * _c(Ja) + 0.000404 * _c(Jb)
           + 0.000617 * _c(Jc) - 0.000013 * _c(Jd) + 0.000926 * _c(Je))
    return ra, dec


def _nettuno(d, T):
    N = 357.85 + 52.316 * T
    return 299.36 + 0.70 * _s(N), 43.46 - 0.51 * _c(N)


MODELLI = {
    "sole": lambda d, T: (286.13, 63.87),
    "mercurio": lambda d, T: (281.0103 - 0.0328 * T, 61.4155 - 0.0049 * T),
    "venere": lambda d, T: (272.76, 67.16),
    "terra": lambda d, T: (0.00 - 0.641 * T, 90.00 - 0.557 * T),
    "luna": _luna,
    "marte": _marte,
    "giove": _giove,
    "saturno": lambda d, T: (40.589 - 0.036 * T, 83.537 - 0.004 * T),
    "urano": lambda d, T: (257.311, -15.175),
    "nettuno": _nettuno,
    "plutone": lambda d, T: (132.993, -6.163),
}


def polo(id_corpo: str, jd_tdb: float):
    """(ascensione retta, declinazione) del polo nord IAU, gradi, ICRF."""
    d = min(max(jd_tdb - J2000, D_MIN), D_MAX)
    return MODELLI[id_corpo](d, d / 36525.0)


def versore(id_corpo: str, jd_tdb: float):
    ra, dec = (math.radians(x) for x in polo(id_corpo, jd_tdb))
    return (math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec))


# ---------------------------------------------------------------------------
# Meridiano zero W (gradi): angolo, lungo l'equatore del corpo, dal nodo ascendente
# dell'equatore del corpo sull'equatore ICRF fino al meridiano zero. IAU WGCCRE 2015.
# Per Sole, giganti gassosi e Venere (nubi) la longitudine della mappa e' convenzionale:
# le loro superfici visibili non hanno dettagli fissi.

def _w_luna(d, T):
    E = {
        1: 125.045 - 0.0529921 * d, 2: 250.089 - 0.1059842 * d, 3: 260.008 + 13.0120009 * d,
        4: 176.625 + 13.3407154 * d, 5: 357.529 + 0.9856003 * d, 6: 311.589 + 26.4057084 * d,
        7: 134.963 + 13.0649930 * d, 8: 276.617 + 0.3287146 * d, 9: 34.226 + 1.7484877 * d,
        10: 15.134 - 0.1589763 * d, 11: 119.743 + 0.0036096 * d, 12: 239.961 + 0.1643573 * d,
        13: 25.053 + 12.9590088 * d,
    }
    return (38.3213 + 13.17635815 * d - 1.4e-12 * d * d
            + 3.5610 * _s(E[1]) + 0.1208 * _s(E[2]) - 0.0642 * _s(E[3]) + 0.0158 * _s(E[4])
            + 0.0252 * _s(E[5]) - 0.0066 * _s(E[6]) - 0.0047 * _s(E[7]) - 0.0046 * _s(E[8])
            + 0.0028 * _s(E[9]) + 0.0052 * _s(E[10]) + 0.0040 * _s(E[11]) + 0.0019 * _s(E[12])
            - 0.0044 * _s(E[13]))


def _w_marte(d, T):
    return (176.049863 + 350.891982443297 * d
            + 0.000145 * _s(129.071773 + 19140.0328244 * T)
            + 0.000157 * _s(36.352167 + 38281.0473591 * T)
            + 0.000040 * _s(56.668646 + 57420.9295360 * T)
            + 0.000001 * _s(67.364003 + 76560.2552215 * T)
            + 0.000001 * _s(104.792680 + 95700.4387578 * T)
            + 0.584542 * _s(95.391654 + 0.5042615 * T))


MERIDIANI = {
    "sole": lambda d, T: 84.176 + 14.1844000 * d,
    "mercurio": lambda d, T: 329.5988 + 6.1385108 * d,
    "venere": lambda d, T: 160.20 - 1.4813688 * d,
    "terra": lambda d, T: 190.147 + 360.9856235 * d,
    "luna": _w_luna,
    "marte": _w_marte,
    "giove": lambda d, T: 284.95 + 870.5360000 * d,
    "saturno": lambda d, T: 38.90 + 810.7939024 * d,
    "urano": lambda d, T: 203.81 - 501.1600928 * d,
    "nettuno": lambda d, T: 249.978 + 541.1397757 * d - 0.48 * _s(357.85 + 52.316 * T),
    "plutone": lambda d, T: 302.695 + 56.3625225 * d,
}


def meridiano(id_corpo: str, jd_tdb: float) -> float:
    d = jd_tdb - J2000
    if not D_MIN <= d <= D_MAX:
        d = d % 36525.0   # solo per il disegno: su tempi cosi' lunghi la fase di rotazione non ha valore
    return MERIDIANI[id_corpo](d, d / 36525.0) % 360.0


def assi(id_corpo: str, jd_tdb: float):
    """Assi del sistema solidale al corpo, in ICRF: X verso il meridiano zero
    (longitudine 0, latitudine 0), Z verso il polo nord IAU, Y = Z x X (longitudine 90 E)."""
    ra, dec = (math.radians(v) for v in polo(id_corpo, jd_tdb))
    W = math.radians(meridiano(id_corpo, jd_tdb))
    Z = (math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec))
    N = (-math.sin(ra), math.cos(ra), 0.0)  # nodo ascendente dell'equatore del corpo
    ZxN = (Z[1] * N[2] - Z[2] * N[1], Z[2] * N[0] - Z[0] * N[2], Z[0] * N[1] - Z[1] * N[0])
    X = tuple(N[i] * math.cos(W) + ZxN[i] * math.sin(W) for i in range(3))
    Y = (Z[1] * X[2] - Z[2] * X[1], Z[2] * X[0] - Z[0] * X[2], Z[0] * X[1] - Z[1] * X[0])
    return X, Y, Z
