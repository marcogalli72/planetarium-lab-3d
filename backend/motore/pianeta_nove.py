# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Pianeta Nove: l'ipotesi e la misura dell'allineamento sulle orbite del catalogo JPL.

IPOTESI. Batygin e Brown (2016, AJ 151, 22) notano che le orbite dei transnettuniani piu'
lontani hanno perieli e poli raggruppati: longitudine del perielio 71 ± 16 gradi, nodo
113 ± 13 gradi, con una probabilita' dello 0,007% che il raggruppamento sia casuale; lo
spiegano con un pianeta lontano non ancora osservato, il cui perielio sta dalla parte opposta.
Brown e Batygin (2021, AJ 162, 219) ne stimano l'orbita: massa 6,2 (+2,2 −1,3) masse
terrestri, semiasse 380 (+140 −80) UA, perielio 300 (+85 −60) UA, inclinazione 16 ± 5 gradi;
il modello di massima verosimiglianza ha M = 5 masse terrestri, a = 300 UA, e = 0,15,
i = 17 gradi, longitudine del perielio 254 gradi e nodo 108 gradi. Il pianeta non e' stato
osservato: la scena ne disegna solo l'orbita, non una posizione.

OBIEZIONE. Napier e colleghi (2021, PSJ 2, 59) confrontano 14 oggetti estremi di tre
rassegne con le distorsioni di ciascuna rassegna (dove e quando ha guardato il cielo) e
concludono che il campione e' compatibile con una popolazione uniforme a un livello fra il
17% e il 94%: «no evidence for angular clustering».

MISURA (definita qui prima del calcolo). Si selezionano gli asteroidi del catalogo JPL con il
criterio di Brown e Batygin (2021): 150 < a < 1000 UA e perielio q > 42 UA. Si misura:
- per la longitudine del perielio ϖ = Ω + ω, la lunghezza R del vettore medio dei versori
  (1 = tutti allineati, circa 1/sqrt(n) per angoli a caso) e la sua direzione;
- per i poli delle orbite, la componente media nel piano dell'eclittica dei versori dei poli,
  sin i (sin Ω, −cos Ω), e la sua direzione (il nodo medio).
Ipotesi nulla: angoli uniformi (ϖ uniforme; Ω uniforme con l'inclinazione di ciascun corpo
lasciata com'e'). La probabilita' p e' la frazione di 200.000 campioni a caso con un valore
almeno uguale a quello misurato. Questa ipotesi nulla NON tiene conto delle distorsioni delle
rassegne, che e' proprio il punto di Napier e colleghi: un p piccolo dice che gli angoli non
sono uniformi nel catalogo, non che lo sono nel cielo.
Il campione si divide per anno della designazione provvisoria: fino al 2021 e dal 2022, cioe'
dopo il lavoro di Brown e Batygin (2021), che usa gli oggetti noti al 20 agosto 2021. I corpi
numerati con un nome proprio, senza anno nel nome, si contano fra i primi (nel catalogo di oggi
sono Sedna, designato nel 2003, e Alicanto, nel 2004).
"""
import math
import re

import numpy as np

from . import piccoli_corpi

SELEZIONE = {"a_min": 150.0, "a_max": 1000.0, "q_min": 42.0}   # Brown e Batygin (2021), sez. II
ANNO_DIVISIONE = 2022
CAMPIONI = 200_000
SEME = 9

FONTE_2016 = "Batygin K., Brown M. E. (2016), Evidence for a distant giant planet in the solar system, AJ 151, 22"
FONTE_2021 = "Brown M. E., Batygin K. (2021), The orbit of Planet Nine, AJ 162, 219"
FONTE_NAPIER = ("Napier K. J. et al. (2021), No evidence for orbital clustering in the extreme "
                "trans-Neptunian objects, PSJ 2, 59")

# Brown e Batygin (2021): stime con intervalli (abstract) e modello di massima verosimiglianza
# (sez. IV.3); argomento del perielio ω = ϖ − Ω
PIANETA_NOVE = {
    "stima": {"massa_terre": [6.2, 4.9, 8.4], "a_ua": [380.0, 300.0, 520.0], "q_ua": [300.0, 240.0, 385.0],
              "i_gradi": [16.0, 11.0, 21.0]},
    "massima_verosimiglianza": {"massa_terre": 5.0, "a_ua": 300.0, "e": 0.15, "i_gradi": 17.0,
                                "varpi_gradi": 254.0, "nodo_gradi": 108.0, "peri_gradi": 146.0},
    "fonte": FONTE_2021,
}
# Batygin e Brown (2016), sez. II: i sei oggetti stabili
BATYGIN_BROWN_2016 = {"varpi_gradi": 71.0, "varpi_errore": 16.0, "nodo_gradi": 113.0, "nodo_errore": 13.0,
                      "probabilita_caso": 0.00007, "fonte": FONTE_2016}
NAPIER = {"oggetti": 14, "compatibilita_uniforme": [0.17, 0.94], "fonte": FONTE_NAPIER}

_DESIGNAZIONE = re.compile(r"^(\d{4}) [A-Z]{2}")
_cache = None


def _anno(nome: str):
    m = _DESIGNAZIONE.match(nome)
    return int(m.group(1)) if m else None


def _media_angoli(gradi: np.ndarray):
    r = np.radians(gradi)
    x, y = np.cos(r).mean(), np.sin(r).mean()
    return math.hypot(x, y), math.degrees(math.atan2(y, x)) % 360


def _poli(i_gradi: np.ndarray, nodo_gradi: np.ndarray):
    """Componente media nel piano dell'eclittica dei versori dei poli e nodo medio."""
    s = np.sin(np.radians(i_gradi))
    o = np.radians(nodo_gradi)
    x, y = (s * np.sin(o)).mean(), (-s * np.cos(o)).mean()
    return math.hypot(x, y), math.degrees(math.atan2(x, -y)) % 360


def _statistiche(i_gradi, nodo_gradi, varpi_gradi, rng):
    n = len(varpi_gradi)
    if n < 2:
        return {"n": int(n)}
    R, varpi_medio = _media_angoli(varpi_gradi)
    P, nodo_medio = _poli(i_gradi, nodo_gradi)
    # campioni a caso: ϖ uniforme; Ω uniforme con le inclinazioni misurate
    a = rng.uniform(0, 2 * np.pi, (CAMPIONI, n))
    R_caso = np.hypot(np.cos(a).mean(1), np.sin(a).mean(1))
    b = rng.uniform(0, 2 * np.pi, (CAMPIONI, n))
    s = np.sin(np.radians(i_gradi))
    P_caso = np.hypot((s * np.sin(b)).mean(1), (s * np.cos(b)).mean(1))
    dv = (varpi_medio - PIANETA_NOVE["massima_verosimiglianza"]["varpi_gradi"] + 180) % 360 - 180
    return {
        "n": int(n),
        "varpi_R": R, "varpi_medio_gradi": varpi_medio, "varpi_p": float((R_caso >= R).mean()),
        "varpi_R_caso_mediana": float(np.median(R_caso)),
        "poli_P": P, "nodo_medio_gradi": nodo_medio, "poli_p": float((P_caso >= P).mean()),
        "poli_P_caso_mediana": float(np.median(P_caso)),
        "distanza_da_pianeta_nove_gradi": dv,
    }


def misura() -> dict:
    global _cache
    d = piccoli_corpi._carica()
    if _cache is not None and _cache[0] is d:
        return _cache[1]
    s = SELEZIONE
    a = d["a"]
    scelta = (d["tipo"] < 2) & np.isfinite(a) & (a > s["a_min"]) & (a < s["a_max"]) & (d["q"] > s["q_min"])
    j = np.nonzero(scelta)[0]
    oggetti = []
    for k in j:
        nome = str(d["nome"][k])
        numero = int(d["numero"][k])
        oggetti.append({
            "indice": int(k), "titolo": f"({numero}) {nome}" if d["tipo"][k] == 0 else nome,
            "anno": _anno(nome), "a_ua": float(a[k]), "q_ua": float(d["q"][k]), "e": float(d["e"][k]),
            "i_gradi": float(d["i"][k]), "nodo_gradi": float(d["nodo"][k]), "peri_gradi": float(d["peri"][k]),
            "varpi_gradi": float((d["nodo"][k] + d["peri"][k]) % 360),
            "tp_rif_giorni": float(piccoli_corpi._riduci_tp(d["q"][k:k + 1], d["e"][k:k + 1], d["tp"][k:k + 1])[0]),
            "epoca_data": piccoli_corpi._data_mjd(float(d["epoca"][k])),
            "epoca_catalogo": bool(d["epoca"][k] == piccoli_corpi.MJD_RIF),
        })
    oggetti.sort(key=lambda o: o["a_ua"])
    for o in oggetti:
        o["gruppo"] = "dopo" if o["anno"] is not None and o["anno"] >= ANNO_DIVISIONE else "prima"
    rng = np.random.default_rng(SEME)
    campioni = {}
    for nome, filtro in (("tutti", lambda o: True), ("prima", lambda o: o["gruppo"] == "prima"),
                         ("dopo", lambda o: o["gruppo"] == "dopo")):
        sotto = [o for o in oggetti if filtro(o)]
        campioni[nome] = _statistiche(np.array([o["i_gradi"] for o in sotto]), np.array([o["nodo_gradi"] for o in sotto]),
                                      np.array([o["varpi_gradi"] for o in sotto]), rng)
    risultato = {
        "tipo": "pianeta_nove", "selezione": SELEZIONE, "anno_divisione": ANNO_DIVISIONE,
        "campioni_caso": CAMPIONI, "oggetti": oggetti, "statistiche": campioni,
        "fuori_epoca": sum(not o["epoca_catalogo"] for o in oggetti),
        "pianeta_nove": PIANETA_NOVE, "batygin_brown_2016": BATYGIN_BROWN_2016, "napier": NAPIER,
        "fonte_dati": piccoli_corpi.CITAZIONE, "mjd_rif": piccoli_corpi.MJD_RIF,
    }
    _cache = (d, risultato)
    return risultato
