# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Elementi orbitali osculanti (problema dei due corpi), formule classiche
(Murray e Dermott, Solar System Dynamics, 1999, cap. 2).

Il piano di riferimento e' l'eclittica J2000 per i corpi che orbitano attorno al Sole e
per la Luna; l'equatore del pianeta per gli altri satelliti (convenzione JPL SSD per gli
elementi medi dei satelliti).
"""
import math

import numpy as np

from . import effemeridi, poli

_M_ECL = np.array(effemeridi.ICRF_A_ECLITTICA)


def matrice_piano(id_corpo: str, padre: str, jd_tdb: float) -> tuple[np.ndarray, str]:
    """Matrice ICRF -> sistema del piano di riferimento, e nome del piano."""
    if padre in (None, "sole", "terra"):
        return _M_ECL, "eclittica"
    X, Y, Z = (np.array(a) for a in poli.assi(padre, jd_tdb))
    N = np.cross([0.0, 0.0, 1.0], Z)
    N /= np.linalg.norm(N)
    return np.array([N, np.cross(Z, N), Z]), f"equatore_{padre}"


def elementi(r: np.ndarray, v: np.ndarray, gm: float) -> dict | None:
    """r (km), v (km/s) relativi al primario, gia' nel sistema del piano; gm in km^3/s^2."""
    rn = np.linalg.norm(r)
    h = np.cross(r, v)
    hn = np.linalg.norm(h)
    energia = v @ v / 2 - gm / rn
    if energia >= 0 or hn == 0 or gm <= 0:
        return None                      # orbita non legata
    a = -gm / (2 * energia)
    ev = np.cross(v, h) / gm - r / rn
    e = float(np.linalg.norm(ev))
    inc = math.acos(max(-1.0, min(1.0, h[2] / hn)))
    n = np.array([-h[1], h[0], 0.0])
    nn = np.linalg.norm(n)
    Omega = math.atan2(n[1], n[0]) if nn > 1e-12 else 0.0
    if e > 1e-12:
        omega_tot = math.atan2(ev[1], ev[0]) if nn <= 1e-12 else None
        if nn > 1e-12:
            cosw = (n @ ev) / (nn * e)
            omega = math.acos(max(-1.0, min(1.0, cosw)))
            if ev[2] < 0:
                omega = 2 * math.pi - omega
        else:
            omega = omega_tot - Omega
        cosf = (ev @ r) / (e * rn)
        f = math.acos(max(-1.0, min(1.0, cosf)))
        if r @ v < 0:
            f = 2 * math.pi - f
    else:
        omega = 0.0
        ref = n / nn if nn > 1e-12 else np.array([1.0, 0.0, 0.0])
        f = math.atan2(np.cross(ref, r) @ (h / hn), ref @ r)
    return {"a_km": a, "e": e, "i": inc, "Omega": Omega, "omega": omega, "f": f,
            "periodo_g": 2 * math.pi * math.sqrt(a ** 3 / gm) / 86400.0}


def stato(el: dict, gm: float) -> tuple[np.ndarray, np.ndarray]:
    """Inverso di elementi(): posizione e velocita' nel sistema del piano."""
    a, e, i, O, w, f = el["a_km"], el["e"], el["i"], el["Omega"], el["omega"], el["f"]
    p = a * (1 - e * e)
    rn = p / (1 + e * math.cos(f))
    r_pf = np.array([rn * math.cos(f), rn * math.sin(f), 0.0])
    v_pf = math.sqrt(gm / p) * np.array([-math.sin(f), e + math.cos(f), 0.0])
    cO, sO, ci, si, cw, sw = math.cos(O), math.sin(O), math.cos(i), math.sin(i), math.cos(w), math.sin(w)
    R = np.array([
        [cO * cw - sO * sw * ci, -cO * sw - sO * cw * ci, sO * si],
        [sO * cw + cO * sw * ci, -sO * sw + cO * cw * ci, -cO * si],
        [sw * si, cw * si, ci],
    ])
    return R @ r_pf, R @ v_pf


def descrizione(el: dict | None, piano: str) -> dict | None:
    """Forma trasmessa all'interfaccia (gradi)."""
    if el is None:
        return None
    return {"a_km": el["a_km"], "e": el["e"], "i_gradi": math.degrees(el["i"]),
            "periodo_g": el["periodo_g"], "piano": piano}
