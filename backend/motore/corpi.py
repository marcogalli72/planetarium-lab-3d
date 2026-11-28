# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Dati fisici dei corpi del Sistema Solare, ciascuno con la propria fonte.

Fonti:
- GM (parametro gravitazionale, km^3/s^2): JPL DE440 (Park e colleghi, 2021, AJ 161, 105)
  per Sole, Mercurio, Venere, Terra, Luna e per i sistemi Marte..Plutone; per il solo
  pianeta (senza satelliti) dalle soluzioni JPL dei satelliti: JUP310, SAT427, URA111,
  NEP097, PLU058 (JPL Solar System Dynamics, parametri fisici dei pianeti).
- Raggi e poli di rotazione: rapporto IAU WGCCRE 2015 (Archinal e colleghi, 2018,
  Celest. Mech. Dyn. Astr. 130, 22). Polo al J2000, senza i termini di precessione lenta.
- Periodi di rotazione siderali: NASA Planetary Fact Sheet (Williams, NSSDCA).
- Raggio nominale del Sole: risoluzione IAU 2015 B3.
La massa in kg si ricava da GM / G, con G = 6,67430e-11 (CODATA 2018): GM e' misurato
con precisione molto maggiore di G.
"""
import math

from . import poli, satelliti

G_SI = 6.67430e-11  # m^3 kg^-1 s^-2, CODATA 2018

FONTI = {
    "de440": "JPL DE440 (Park et al. 2021)",
    "jpl_sat": "JPL SSD (JUP310, SAT427, URA111, NEP097, PLU058)",
    "iau2015": "IAU WGCCRE 2015 (Archinal et al. 2018)",
    "iau_b3": "IAU 2015 Resolution B3",
    "nasa_fs": "NASA Planetary Fact Sheet",
    "jpl_sat_fis": "JPL SSD Planetary Satellite Physical Parameters",
}

# id: chiave del corpo nel protocollo
# efem: nome del bersaglio nel file DE440 (Skyfield)
# baricentro: True se DE440 fornisce solo il baricentro del sistema pianeta + satelliti
# padre: corpo attorno al quale si disegna l'orbita
# gm_sistema: GM del sistema (pianeta + satelliti), usato dalla dinamica
# gm: GM del solo corpo, usato per gravita' superficiale e velocita' di fuga
# r_eq, r_pol, r_medio: km
# polo di rotazione: modulo poli.py (IAU 2015, dipendente dalla data)
# rot_h: periodo di rotazione siderale in ore, negativo se retrogrado
# colore: colore indicativo per il disegno (non e' un dato misurato)
CORPI = [
    dict(id="sole", efem="sun", baricentro=False, padre=None, tipo="stella",
         gm=132712440041.279419, gm_sistema=None, fonte_gm="de440",
         r_eq=695700.0, r_pol=695700.0, r_medio=695700.0, fonte_r="iau_b3",
         rot_h=609.12, colore="#fff4d6"),
    dict(id="mercurio", efem="mercury", baricentro=False, padre="sole", tipo="pianeta",
         gm=22031.868551, gm_sistema=None, fonte_gm="de440",
         r_eq=2440.53, r_pol=2438.26, r_medio=2439.4, fonte_r="iau2015",
         rot_h=1407.6, colore="#9c958d", periodo_orb_g=87.969),
    dict(id="venere", efem="venus", baricentro=False, padre="sole", tipo="pianeta",
         gm=324858.592000, gm_sistema=None, fonte_gm="de440",
         r_eq=6051.8, r_pol=6051.8, r_medio=6051.8, fonte_r="iau2015",
         rot_h=-5832.6, colore="#e3c98f", periodo_orb_g=224.701),
    dict(id="terra", efem="earth", baricentro=False, padre="sole", tipo="pianeta",
         gm=398600.435507, gm_sistema=None, fonte_gm="de440",
         r_eq=6378.1366, r_pol=6356.7519, r_medio=6371.0084, fonte_r="iau2015",
         rot_h=23.9345, colore="#4f7fd1", periodo_orb_g=365.256),
    dict(id="luna", efem="moon", baricentro=False, padre="terra", tipo="satellite",
         gm=4902.800118, gm_sistema=None, fonte_gm="de440",
         r_eq=1737.4, r_pol=1737.4, r_medio=1737.4, fonte_r="iau2015",
         rot_h=655.72, colore="#b8b5ae", periodo_orb_g=27.3217),
    dict(id="marte", efem="mars barycenter", baricentro=True, padre="sole", tipo="pianeta",
         gm=42828.375, gm_sistema=42828.375816, fonte_gm="jpl_sat",
         r_eq=3396.19, r_pol=3376.20, r_medio=3389.50, fonte_r="iau2015",
         rot_h=24.6229, colore="#c1663f", periodo_orb_g=686.980),
    dict(id="giove", efem="jupiter barycenter", baricentro=True, padre="sole", tipo="pianeta",
         gm=126686531.9, gm_sistema=126712764.1, fonte_gm="jpl_sat",
         r_eq=71492.0, r_pol=66854.0, r_medio=69911.0, fonte_r="iau2015",
         rot_h=9.9250, colore="#c9a77c", periodo_orb_g=4332.59),
    dict(id="saturno", efem="saturn barycenter", baricentro=True, padre="sole", tipo="pianeta",
         gm=37931206.234, gm_sistema=37940584.8418, fonte_gm="jpl_sat",
         r_eq=60268.0, r_pol=54364.0, r_medio=58232.0, fonte_r="iau2015",
         rot_h=10.656, colore="#e0cd95", periodo_orb_g=10759.22),
    dict(id="urano", efem="uranus barycenter", baricentro=True, padre="sole", tipo="pianeta",
         gm=5793951.256, gm_sistema=5794556.4, fonte_gm="jpl_sat",
         r_eq=25559.0, r_pol=24973.0, r_medio=25362.0, fonte_r="iau2015",
         rot_h=-17.24, colore="#9fd3dc", periodo_orb_g=30685.4),
    dict(id="nettuno", efem="neptune barycenter", baricentro=True, padre="sole", tipo="pianeta",
         gm=6835099.97, gm_sistema=6836527.10058, fonte_gm="jpl_sat",
         r_eq=24764.0, r_pol=24341.0, r_medio=24622.0, fonte_r="iau2015",
         rot_h=16.11, colore="#4b6fd6", periodo_orb_g=60189.0),
    dict(id="plutone", efem="pluto barycenter", baricentro=True, padre="sole", tipo="pianeta_nano",
         gm=869.6, gm_sistema=975.5, fonte_gm="jpl_sat",
         r_eq=1188.3, r_pol=1188.3, r_medio=1188.3, fonte_r="iau2015",
         rot_h=-153.29, colore="#cdb9a2", periodo_orb_g=90560.0),
]

PER_ID = {c["id"]: c for c in CORPI}
# corpi presenti solo nella simulazione (satelliti dei pianeti giganti e di Plutone)
CORPI_TUTTI = CORPI + satelliti.voci_catalogo()
PER_ID_TUTTI = {c["id"]: c for c in CORPI_TUTTI}

# Mappe della superficie (proiezione equirettangolare, longitudine 0 al centro).
# natura: "fotografica" = mosaico di immagini di missioni, longitudini reali;
#         "indicativa"  = aspetto realistico ma senza longitudini fisse (nubi e bande che
#                         si muovono, o dettagli in parte ricostruiti).
SSS = "Solar System Scope, CC BY 4.0, su dati NASA"
MAPPE = {
    "sole": dict(file="2k_sun.jpg", fonte=SSS, natura="indicativa"),
    "mercurio": dict(file="2k_mercury.jpg", fonte=SSS + " (MESSENGER)", natura="fotografica"),
    "venere": dict(file="2k_venus_atmosphere.jpg", fonte=SSS, natura="indicativa"),
    "terra": dict(file="2k_earth_daymap.jpg", fonte=SSS + " (NASA Blue Marble)", natura="fotografica"),
    "luna": dict(file="luna_lroc_2k.jpg", fonte="NASA LRO, LROC WAC (NASA SVS CGI Moon Kit)", natura="fotografica"),
    "marte": dict(file="2k_mars.jpg", fonte=SSS + " (Viking)", natura="fotografica"),
    "giove": dict(file="2k_jupiter.jpg", fonte=SSS + " (Cassini)", natura="indicativa"),
    "saturno": dict(file="2k_saturn.jpg", fonte=SSS + " (Cassini)", natura="indicativa",
                    anelli=dict(file="2k_saturn_ring_alpha.png", r_interno=74658.0, r_esterno=136775.0,
                                fonte="raggi: NASA Saturnian Rings Fact Sheet (anello C interno, anello A esterno)")),
    "urano": dict(file="2k_uranus.jpg", fonte=SSS, natura="indicativa"),
    "nettuno": dict(file="2k_neptune.jpg", fonte=SSS, natura="indicativa"),
}


def derivati(c: dict) -> dict:
    """Grandezze ricavate dai dati misurati, con la formula usata."""
    gm_m3 = c["gm"] * 1e9
    r_m = c["r_medio"] * 1e3
    massa = gm_m3 / G_SI
    volume = 4.0 / 3.0 * math.pi * r_m ** 3
    return {
        "massa_kg": massa,
        "gravita_superficiale_m_s2": gm_m3 / r_m ** 2,
        "velocita_fuga_km_s": math.sqrt(2 * gm_m3 / r_m) / 1e3,
        "densita_kg_m3": massa / volume,
        "schiacciamento": (c["r_eq"] - c["r_pol"]) / c["r_eq"],
    }


def catalogo() -> list:
    """Dati fisici completi per il protocollo."""
    uscita = []
    for c in CORPI_TUTTI:
        voce = {k: v for k, v in c.items() if k != "efem"}
        voce["polo_j2000_ra_dec"] = poli.polo(c["id"], poli.J2000) if c["id"] in poli.MODELLI else None
        voce["derivati"] = derivati(c)
        voce["mappa"] = MAPPE.get(c["id"])
        voce["fonti"] = {
            "gm": FONTI[c["fonte_gm"]],
            "raggi": FONTI[c["fonte_r"]],
            "polo": FONTI["iau2015"],
            "rotazione": FONTI["nasa_fs"],
            "posizione": FONTI["de440"] if c.get("efem") else "JPL Horizons (" + c.get("soluzione", "") + ") + REBOUND",
        }
        uscita.append(voce)
    return uscita
