# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Temperatura efficace delle stelle dal colore, senza la sequenza di Mamajek (dato protetto,
dati.DATI_PROTETTI): il sostituto della versione distribuibile. Quando la sequenza di Mamajek e'
installata, cataloghi.py e gaia_dr3.py usano quella.

BP-RP (stelle Gaia). Tre tratti, raccordati linearmente:
- da 0,30 a 1,60: relazione di Casagrande e colleghi (2021, MNRAS 507, 2684), per la fotometria
  Gaia DR3, ricavata con il metodo del flusso infrarosso; coefficienti dal codice di riferimento
  casaluca/colte (licenza MIT, avviso sotto), con log g = 4,5, [Fe/H] = 0 e arrossamento nullo.
  La relazione vale per le nane fra BP-RP 0,20 e 2,00;
- sotto 0,20 e sopra 2,00: mediana delle temperature GSP-Phot di Gaia DR3 (Andrae e colleghi 2023,
  A&A 674, A27) delle stelle di sequenza principale entro 100 pc, per intervalli di colore; sopra
  1,6 solo le soluzioni con la libreria MARCS. Tabella GSP_* ricavata da
  strumenti/relazione_temperatura.py;
- fra 0,20 e 0,30 e fra 1,60 e 2,00 il peso passa linearmente da un tratto all'altro.
Vale per le stelle di sequenza principale; per giganti e nane bianche e' indicativa, come la
sequenza di Mamajek che sostituisce. L'arrossamento interstellare non e' corretto.

B-V (stelle solo Hipparcos): formula del corpo nero di Ballesteros (2012, EPL 97, 34008),
T = 4600 K [1/(0,92 (B-V) + 1,7) + 1/(0,92 (B-V) + 0,62)].

Avviso di licenza del codice colte (coefficienti della relazione di Casagrande):
MIT License. Copyright (c) 2020 Luca Casagrande. Permission is hereby granted, free of charge, to
any person obtaining a copy of this software and associated documentation files (the "Software"),
to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
persons to whom the Software is furnished to do so, subject to the following conditions: The above
copyright notice and this permission notice shall be included in all copies or substantial portions
of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED,
INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
"""
import numpy as np

FONTE = ("Casagrande L. et al. (2021), MNRAS 507, 2684 (codice colte, MIT); temperature GSP-Phot di "
         "Gaia DR3, Andrae R. et al. (2023), A&A 674, A27; Ballesteros F. J. (2012), EPL 97, 34008")

# Casagrande e colleghi 2021, Gaia DR3, indice BP-RP (colte.py, cpol[0] del ramo DR3)
CASAGRANDE_BP_RP = (7980.8845, -4138.3457, 1264.9366, -130.4388, 0.0, 285.8393, -324.2196, 106.8511,
                    -4.9825, 0.0, 4.5138, -203.7774, 126.6981, -14.7442, 40.7376)
LOGG = 4.5
FEH = 0.0
RACCORDO_CALDO = (0.20, 0.30)
RACCORDO_FREDDO = (1.60, 2.00)

# Mediane GSP-Phot per intervallo di BP-RP, da strumenti/relazione_temperatura.py (28 novembre 2026):
# 768 zone entro 100 pc (118.031 stelle) piu' le stelle calde fino a 500 pc con A_G < 0,1.
# 113813 stelle di sequenza principale, 90 intervalli
GSP_BP_RP = np.array([-0.267, -0.223, -0.173, -0.123, -0.074, -0.025, 0.018, 0.076, 0.119, 0.182, 0.228, 0.279, 0.323, 0.378, 0.428, 0.478, 0.529, 0.579, 0.627, 0.677, 0.726, 0.776, 0.825, 0.874, 0.924, 0.974, 1.025, 1.074, 1.125, 1.175, 1.225, 1.275, 1.325, 1.375, 1.424, 1.473, 1.524, 1.575, 1.624, 1.675, 1.725, 1.774, 1.825, 1.872, 1.927, 1.976, 2.027, 2.077, 2.126, 2.175, 2.226, 2.276, 2.324, 2.376, 2.426, 2.475, 2.525, 2.575, 2.624, 2.675, 2.725, 2.775, 2.824, 2.875, 2.924, 2.974, 3.025, 3.075, 3.124, 3.175, 3.224, 3.273, 3.324, 3.374, 3.424, 3.475, 3.525, 3.574, 3.626, 3.676, 3.722, 3.776, 3.824, 3.873, 3.923, 3.973, 4.024, 4.074, 4.127, 4.168])
GSP_TEFF = np.array([17252, 15224, 13929, 12383, 11128, 10344, 9753, 8880, 8613, 8273, 8035, 7811, 7545, 7303, 7095, 6886, 6687, 6491, 6303, 6120, 5961, 5813, 5676, 5615, 5467, 5291, 5162, 5015, 4903, 4801, 4708, 4625, 4572, 4524, 4502, 4491, 4441, 4387, 4322, 4289, 4235, 4165, 4107, 4053, 3990, 3926, 3868, 3823, 3778, 3732, 3684, 3635, 3595, 3577, 3550, 3522, 3493, 3470, 3444, 3418, 3389, 3365, 3338, 3316, 3285, 3266, 3235, 3214, 3167, 3064, 3043, 3022, 3006, 2989, 2974, 2956, 2941, 2921, 2909, 2888, 2880, 2862, 2780, 2730, 2717, 2717, 2716, 2700, 2683, 2683])
GSP_N = (49, 124, 204, 309, 506, 787, 542, 550, 251, 485, 1071, 1936, 140, 211, 298, 375, 603, 1139, 1639, 2188, 2581, 3093, 3334, 3025, 2631, 2292, 2224, 2124, 1949, 1795, 1672, 1522, 1404, 1423, 1329, 1121, 1085, 973, 673, 706, 665, 906, 933, 766, 617, 832, 1050, 1359, 1757, 1851, 1944, 2247, 2524, 2727, 3058, 3235, 3263, 3275, 3215, 2897, 2751, 2411, 2159, 2049, 1908, 1626, 1564, 1395, 1240, 1009, 924, 750, 622, 539, 503, 439, 401, 338, 270, 284, 220, 165, 142, 108, 91, 100, 67, 58, 47, 32)


def casagrande_bp_rp(x, logg=LOGG, feh=FEH):
    """Temperatura (K) dalla relazione di Casagrande e colleghi 2021 per BP-RP senza arrossamento."""
    p = CASAGRANDE_BP_RP
    x = np.asarray(x, dtype=float)
    return (p[0] + p[1] * x + p[2] * x ** 2 + p[3] * x ** 3 + p[4] * x ** 5
            + p[5] * logg + p[6] * logg * x + p[7] * logg * x ** 2 + p[8] * logg * x ** 3 + p[9] * logg * x ** 5
            + p[10] * feh + p[11] * feh * x + p[12] * feh * x ** 2 + p[13] * feh * x ** 3 + p[14] * feh * logg * x)


def gspphot_bp_rp(x):
    """Temperatura (K) dalla tabella delle mediane GSP-Phot; agli estremi resta il valore del bordo."""
    return np.interp(np.asarray(x, dtype=float), GSP_BP_RP, GSP_TEFF)


def _peso(x, lo, hi):
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def teff_bp_rp(x):
    """Temperatura efficace (K) dal colore Gaia BP-RP; NaN dove il colore manca."""
    x = np.asarray(x, dtype=float)
    cas = casagrande_bp_rp(np.clip(x, RACCORDO_CALDO[0], RACCORDO_FREDDO[1]))
    gsp = gspphot_bp_rp(x)
    w_caldo = _peso(x, *RACCORDO_CALDO)           # 0 sotto 0,20, 1 sopra 0,30
    w_freddo = _peso(x, *RACCORDO_FREDDO)         # 0 sotto 1,60, 1 sopra 2,00
    w_cas = w_caldo * (1.0 - w_freddo)
    t = w_cas * cas + (1.0 - w_cas) * gsp
    return np.where(np.isfinite(x), t, np.nan)


def teff_b_v(bv):
    """Temperatura (K) dal colore B-V, formula di Ballesteros 2012; NaN dove il colore manca."""
    # sotto B-V = -0,4 (piu' blu delle stelle O) la formula va verso il polo in -0,674: si ferma li'
    bv = np.maximum(np.asarray(bv, dtype=float), -0.4)
    return 4600.0 * (1.0 / (0.92 * bv + 1.7) + 1.0 / (0.92 * bv + 0.62))
