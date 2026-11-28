# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Asteroidi e comete conosciuti: elementi orbitali del JPL (Solar System Dynamics).

Fonte: le tabelle ELEMENTS.NUMBR (asteroidi numerati), ELEMENTS.UNNUM (asteroidi non numerati)
ed ELEMENTS.COMET (comete) del JPL, elementi osculanti eliocentrici nell'eclittica e
all'equinozio J2000, epoca in MJD (TDB). Citazione richiesta: «NASA/JPL Solar System Dynamics».

MODELLO di disegno: ogni corpo segue l'orbita kepleriana a due corpi intorno al Sole definita
dai suoi elementi osculanti all'epoca della tabella; non si integrano le perturbazioni dei
pianeti, per cui la posizione e' tanto piu' accurata quanto piu' la data e' vicina a
quell'epoca (verifica piccoli_corpi_horizons). Il corpo 134340 Plutone e' escluso: la scena lo
disegna gia' dalle effemeridi DE440.

Gruppi (filtri dell'interfaccia), con le definizioni fissate qui:
- maggiori: asteroidi numerati grandi, cioe' entro 6 UA con magnitudine assoluta H <= 6 (da
  Cerere a Ercolina, dodici corpi) e oltre 30 UA con H <= 4 (Eris, Makemake, Haumea, Sedna,
  Quaoar, Gonggong, Orco e gli altri grandi transnettuniani);
- fascia: fascia principale secondo la classe MBA del JPL, 2,0 < a < 3,2 UA e q > 1,666 UA;
- comete_principali: comete periodiche numerate (designazione «nP/», «nD/», «nI/»);
- comete: tutte le comete della tabella;
- numerati, non_numerati: tutti gli asteroidi delle due tabelle.
"""
import gzip
import math
import re
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

URL = {
    "numerati": "https://ssd.jpl.nasa.gov/dat/ELEMENTS.NUMBR.gz",
    "non_numerati": "https://ssd.jpl.nasa.gov/dat/ELEMENTS.UNNUM.gz",
    "comete": "https://ssd.jpl.nasa.gov/dat/ELEMENTS.COMET",
}
CITAZIONE = "NASA/JPL Solar System Dynamics, tabelle ELEMENTS.NUMBR, ELEMENTS.UNNUM ed ELEMENTS.COMET"
K_GAUSS = 0.01720209895            # costante gravitazionale di Gauss, rad/giorno (UA, masse solari)
MJD_RIF = 61200.0                  # riferimento dei tempi del binario (2026-06-09, epoca dei numerati)
NUMERO_PLUTONE = 134340
MBA = {"a_min": 2.0, "a_max": 3.2, "q_min": 1.666}   # classe MBA del JPL (SBDB, classi orbitali)
MAGGIORI = {"interni_a_max": 6.0, "interni_H_max": 6.0, "esterni_a_min": 30.0, "esterni_H_max": 4.0}
TIPI = ("numerato", "non_numerato", "cometa")
GRUPPI = ("maggiori", "fascia", "comete_principali", "comete", "numerati", "non_numerati")
COLONNE_BINARIO = ["q_ua", "e", "i_rad", "nodo_rad", "peri_rad", "tp_giorni_da_rif", "indice", "segni"]
# segni: 1 asteroide maggiore, 2 cometa principale (se ne disegna l'orbita)


# ---------- lettura delle tabelle ----------
def _colonne(trattini: str):
    """Intervalli delle colonne dalla riga di trattini sotto l'intestazione."""
    return [(m.start(), m.end()) for m in re.finditer(r"-+", trattini)]


def _righe(percorso: Path):
    apri = gzip.open if percorso.suffix == ".gz" else open
    with apri(percorso, "rt", encoding="utf-8", errors="replace") as f:
        f.readline()
        spazi = _colonne(f.readline().rstrip("\n"))
        for riga in f:
            if riga.strip():
                yield [riga[a:b].strip() for a, b in spazi[:-1]] + [riga[spazi[-1][0]:].strip()]


def _mjd_da_data(testo: str) -> float:
    """AAAAMMGG.ggg (passaggio al perielio delle comete) -> MJD. Anni astronomici (-146 e' il
    147 a.C.); calendario giuliano prima del 15 ottobre 1582, gregoriano da allora (Meeus,
    Astronomical Algorithms, cap. 7)."""
    segno = -1 if testo.startswith("-") else 1
    cifre, _, frazione = testo.lstrip("-").partition(".")
    anno = segno * int(cifre[:-4])
    mese = int(cifre[-4:-2])
    giorno = int(cifre[-2:]) + float("0." + (frazione or "0"))
    if mese <= 2:
        anno -= 1
        mese += 12
    b = 0
    if (anno, mese, giorno) >= (1582, 10, 15):
        c = math.floor(anno / 100)
        b = 2 - c + math.floor(c / 4)
    jd = math.floor(365.25 * (anno + 4716)) + math.floor(30.6001 * (mese + 1)) + giorno + b - 1524.5
    return jd - 2400000.5


def _asteroidi(percorso: Path, numerati: bool):
    nomi, numeri, ep, a, e, i, w, nodo, M, H, G = ([] for _ in range(11))
    for c in _righe(percorso):
        if numerati:
            numeri.append(int(c[0]))
            nomi.append(c[1])
            c = c[2:]
        else:
            numeri.append(0)
            nomi.append(c[0])
            c = c[1:]
        ep.append(float(c[0])); a.append(float(c[1])); e.append(float(c[2])); i.append(float(c[3]))
        w.append(float(c[4])); nodo.append(float(c[5])); M.append(float(c[6]))
        H.append(float(c[7]) if c[7] else 99.0)
        G.append(float(c[8]) if c[8] else np.nan)
    a = np.array(a); e = np.array(e); ep = np.array(ep)
    n = K_GAUSS / np.abs(a) ** 1.5                     # moto medio, rad/giorno
    tp = ep - np.radians(np.array(M)) / n              # passaggio al perielio: M = n (t - tp)
    H = np.array(H, dtype=np.float32)
    H[H >= 99] = np.nan                                # 99 nella tabella: magnitudine sconosciuta
    return {"nome": nomi, "numero": numeri, "epoca": ep, "q": np.abs(a * (1 - e)), "e": e,
            "i": np.array(i), "peri": np.array(w), "nodo": np.array(nodo), "tp": tp,
            "H": H, "G": np.array(G, dtype=np.float32)}


def _comete(percorso: Path):
    nomi, numeri, ep, q, e, i, w, nodo, tp = ([] for _ in range(9))
    for c in _righe(percorso):
        nomi.append(c[0])
        m = re.match(r"(\d+)[PDI][/-]", c[0])
        numeri.append(int(m.group(1)) if m else 0)
        ep.append(float(c[1])); q.append(float(c[2])); e.append(float(c[3])); i.append(float(c[4]))
        w.append(float(c[5])); nodo.append(float(c[6])); tp.append(_mjd_da_data(c[7]))
    k = len(nomi)
    return {"nome": nomi, "numero": numeri, "epoca": np.array(ep), "q": np.array(q), "e": np.array(e),
            "i": np.array(i), "peri": np.array(w), "nodo": np.array(nodo), "tp": np.array(tp),
            "H": np.full(k, np.nan, dtype=np.float32), "G": np.full(k, np.nan, dtype=np.float32)}


def converti(file_numerati: Path, file_non_numerati: Path, file_comete: Path, dest: Path):
    """Le tre tabelle del JPL -> un npz compatto (una riga per corpo)."""
    parti = [_asteroidi(file_numerati, True), _asteroidi(file_non_numerati, False), _comete(file_comete)]
    uscita = {}
    for chiave in ("epoca", "q", "e", "i", "peri", "nodo", "tp"):
        uscita[chiave] = np.concatenate([p[chiave] for p in parti]).astype(np.float64)
    for chiave in ("H", "G"):
        uscita[chiave] = np.concatenate([p[chiave] for p in parti]).astype(np.float32)
    uscita["numero"] = np.concatenate([np.array(p["numero"], dtype=np.int32) for p in parti])
    uscita["tipo"] = np.concatenate([np.full(len(p["nome"]), k, dtype=np.int8) for k, p in enumerate(parti)])
    uscita["nome"] = np.array([n for p in parti for n in p["nome"]], dtype=np.str_)
    # il primo campo e' quello che conta le righe nei controlli di dati.py
    with open(dest, "wb") as f:
        np.savez_compressed(f, **{"tipo": uscita.pop("tipo")}, **uscita)


def scarica(dest: Path, scarica_url) -> str:
    """Scarica le tre tabelle e prepara dest; restituisce l'impronta della tabella dei numerati."""
    from .dati import _sha256
    grezzi = {}
    try:
        for chiave, url in URL.items():
            p = dest.with_name(f"{dest.stem}.{chiave}{'.gz' if url.endswith('.gz') else ''}")
            scarica_url(url, p, nome=url.rsplit("/", 1)[1])
            grezzi[chiave] = p
        impronta = _sha256(grezzi["numerati"])
        converti(grezzi["numerati"], grezzi["non_numerati"], grezzi["comete"], dest)
        return impronta
    finally:
        for p in grezzi.values():
            p.unlink(missing_ok=True)


# ---------- uso ----------
_cache = None
_ultimo_binario = None   # (gruppi, catalogo, binario) dell'ultima richiesta
_blocco = threading.Lock()


def _carica():
    global _cache
    with _blocco:
        if _cache is None:
            from . import dati
            with np.load(dati.percorso("piccoli_corpi.npz")) as z:
                d = {k: z[k] for k in z.files}
            e = d["e"]
            a = np.where(e < 1, d["q"] / np.where(e < 1, 1 - e, 1), np.nan)
            d["a"] = a
            asteroide = d["tipo"] < 2
            valido = ~((d["tipo"] == 0) & (d["numero"] == NUMERO_PLUTONE))
            d["gruppi"] = {
                "maggiori": (d["tipo"] == 0) & valido & (
                    ((a < MAGGIORI["interni_a_max"]) & (d["H"] <= MAGGIORI["interni_H_max"]))
                    | ((a >= MAGGIORI["esterni_a_min"]) & (d["H"] <= MAGGIORI["esterni_H_max"]))),
                "fascia": asteroide & (a > MBA["a_min"]) & (a < MBA["a_max"]) & (d["q"] > MBA["q_min"]),
                "comete_principali": (d["tipo"] == 2) & (d["numero"] > 0),
                "comete": d["tipo"] == 2,
                "numerati": (d["tipo"] == 0) & valido,
                "non_numerati": d["tipo"] == 1,
            }
            d["minuscoli"] = np.char.lower(d["nome"])
            _cache = d
        return _cache


def azzera():
    global _cache
    with _blocco:
        _cache = None


def disponibile() -> bool:
    from . import dati
    return dati.disponibile("piccoli_corpi.npz")


def descrizione() -> dict:
    d = _carica()
    return {
        "tipo": "piccoli_corpi",
        "totale": int(len(d["tipo"])),
        "gruppi": {g: int(m.sum()) for g, m in d["gruppi"].items()},
        # gli indici seguono l'ordine delle tabelle: numerati, non numerati, comete
        "conteggi": {nome: int((d["tipo"] == k).sum()) for k, nome in enumerate(TIPI)},
        "maggiori": [{"indice": int(k), "titolo": f"({int(d['numero'][k])}) {d['nome'][k]}"}
                     for k in np.nonzero(d["gruppi"]["maggiori"])[0]],
        "definizioni": {"maggiori": MAGGIORI, "fascia": MBA},
        "mjd_rif": MJD_RIF,
        "jd_rif": MJD_RIF + 2400000.5,
        "binario": "/api/piccoli_corpi.bin?gruppi=",
        "colonne_binario": COLONNE_BINARIO,
        "fonte": CITAZIONE,
        "url": list(URL.values()),
        "modello": "kepleriano_due_corpi_osculante",
    }


def _riduci_tp(q, e, tp):
    """Perielio piu' vicino al riferimento, per le orbite chiuse: numeri piccoli in singola precisione."""
    a = q / np.where(e < 1, 1 - e, 1)
    periodo = np.where(e < 1, 2 * np.pi / (K_GAUSS / a ** 1.5), np.inf)
    giri = np.where(e < 1, np.round((MJD_RIF - tp) / np.where(e < 1, periodo, 1)), 0)
    return tp + giri * np.where(e < 1, periodo, 0) - MJD_RIF


def binario(gruppi: list) -> bytes:
    """Corpi dell'unione dei gruppi scelti, float32 a 8 colonne (COLONNE_BINARIO)."""
    global _ultimo_binario
    d = _carica()
    sconosciuti = [g for g in gruppi if g not in GRUPPI]
    if sconosciuti:
        raise ValueError("gruppo_sconosciuto")
    chiave = tuple(sorted(set(gruppi)))
    if _ultimo_binario and _ultimo_binario[0] == chiave and _ultimo_binario[1] is d:
        return _ultimo_binario[2]
    scelta = np.zeros(len(d["tipo"]), dtype=bool)
    for g in gruppi:
        scelta |= d["gruppi"][g]
    j = np.nonzero(scelta)[0]
    q = d["q"][j]; e = d["e"][j]
    uscita = np.column_stack([q, e, np.radians(d["i"][j]), np.radians(d["nodo"][j]), np.radians(d["peri"][j]),
                              _riduci_tp(q, e, d["tp"][j]), j,
                              d["gruppi"]["maggiori"][j] * 1 + d["gruppi"]["comete_principali"][j] * 2]).astype(np.float32)
    _ultimo_binario = (chiave, d, uscita.tobytes())
    return _ultimo_binario[2]


def _data_mjd(mjd: float) -> str:
    """MJD -> data del calendario gregoriano (AAAA-MM-GG)."""
    from datetime import timedelta
    try:
        return (datetime(1858, 11, 17) + timedelta(days=mjd)).strftime("%Y-%m-%d")
    except OverflowError:
        return f"MJD {mjd:.1f}"


def scheda(indice: int) -> dict:
    d = _carica()
    if not 0 <= indice < len(d["tipo"]):
        raise ValueError("corpo_sconosciuto")
    k = int(indice)
    e = float(d["e"][k]); q = float(d["q"][k])
    a = q / (1 - e) if e < 1 else None
    tipo = TIPI[int(d["tipo"][k])]
    numero = int(d["numero"][k])
    nome = str(d["nome"][k])
    titolo = f"({numero}) {nome}" if tipo == "numerato" else nome
    gruppi = [g for g in GRUPPI if d["gruppi"][g][k]]
    return {
        "tipo": "piccolo_corpo", "indice": k, "nome": nome, "titolo": titolo, "classe": tipo,
        "numerato": numero > 0, "numero": numero or None, "gruppi": gruppi,
        "a_ua": a, "e": e, "q_ua": q, "Q_ua": a * (1 + e) if a else None,
        "i_gradi": float(d["i"][k]), "nodo_gradi": float(d["nodo"][k]), "peri_gradi": float(d["peri"][k]),
        "periodo_anni": a ** 1.5 * 2 * math.pi / K_GAUSS / 365.25 if a else None,
        "tp_mjd": float(d["tp"][k]), "tp_data": _data_mjd(float(d["tp"][k])),
        "tp_rif_giorni": float(_riduci_tp(np.array([q]), np.array([e]), np.array([d["tp"][k]]))[0]),
        "epoca_mjd": float(d["epoca"][k]), "epoca_data": _data_mjd(float(d["epoca"][k])),
        "H": None if np.isnan(d["H"][k]) else float(d["H"][k]),
        "G": None if np.isnan(d["G"][k]) else float(d["G"][k]),
        "mjd_rif": MJD_RIF, "fonte": CITAZIONE,
    }


def cerca(testo: str, massimo: int = 20) -> list:
    """Corpi il cui nome o numero comincia con il testo; prima i nomi esatti."""
    d = _carica()
    t = testo.strip().lower()
    if not t or (len(t) < 2 and not t.isdigit()):
        return []
    numero = int(t) if t.isdigit() else None
    risultati = []
    if numero is not None:
        j = np.nonzero((d["numero"] == numero) & (d["tipo"] == 0))[0]
        risultati += j.tolist()
    esatti = np.nonzero(d["minuscoli"] == t)[0]
    risultati += [k for k in esatti.tolist() if k not in risultati]
    if len(risultati) < massimo:
        inizio = np.nonzero(np.char.startswith(d["minuscoli"], t))[0]
        # i corpi numerati e brillanti prima: sono quelli che si cercano di solito
        ordine = np.lexsort((np.nan_to_num(d["H"][inizio], nan=99.0), d["tipo"][inizio]))
        for k in inizio[ordine].tolist():
            if len(risultati) >= massimo:
                break
            if k not in risultati:
                risultati.append(k)
    if len(risultati) < massimo and len(t) >= 3:
        # nome dentro la designazione, come «Hale-Bopp» in «C/1995 O1 (Hale-Bopp)»
        dentro = np.nonzero(np.char.find(d["minuscoli"], t) >= 0)[0]
        for k in dentro[np.argsort(d["tipo"][dentro], kind="stable")].tolist():
            if len(risultati) >= massimo:
                break
            if k not in risultati:
                risultati.append(k)
    uscita = []
    for k in risultati[:massimo]:
        if d["tipo"][k] == 0 and d["numero"][k] == NUMERO_PLUTONE:
            continue
        n = int(d["numero"][k])
        uscita.append({"indice": int(k), "titolo": f"({n}) {d['nome'][k]}" if d["tipo"][k] == 0 else str(d["nome"][k])})
    return uscita


# ---------- posizione kepleriana (stesso modello del disegno) ----------
def posizione_eliocentrica(indice: int, mjd: float) -> np.ndarray:
    """Posizione eliocentrica (UA, eclittica J2000) all'istante mjd (TDB), orbita a due corpi."""
    d = _carica()
    k = int(indice)
    q, e = float(d["q"][k]), float(d["e"][k])
    i, nodo, w = (math.radians(float(d[c][k])) for c in ("i", "nodo", "peri"))
    dt = mjd - float(d["tp"][k])
    if abs(e - 1.0) < 1e-6:
        # parabola: equazione di Barker
        W = 1.5 * K_GAUSS * dt / math.sqrt(2 * q ** 3)
        y = math.cbrt(W + math.sqrt(W * W + 1))
        tv = y - 1 / y
        nu = 2 * math.atan(tv)
        r = q * (1 + tv * tv)
    elif e < 1:
        a = q / (1 - e)
        M = math.remainder(K_GAUSS / a ** 1.5 * dt, 2 * math.pi)
        E = M if e < 0.8 else math.copysign(math.pi, M)
        for _ in range(50):
            E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
        nu = 2 * math.atan2(math.sqrt(1 + e) * math.sin(E / 2), math.sqrt(1 - e) * math.cos(E / 2))
        r = a * (1 - e * math.cos(E))
    else:
        a = q / (e - 1)
        M = K_GAUSS / a ** 1.5 * dt
        F = math.asinh(M / e)
        for _ in range(50):
            F -= (e * math.sinh(F) - F - M) / (e * math.cosh(F) - 1)
        nu = 2 * math.atan2(math.sqrt(e + 1) * math.sinh(F / 2), math.sqrt(e - 1) * math.cosh(F / 2))
        r = a * (e * math.cosh(F) - 1)
    u = w + nu
    return r * np.array([
        math.cos(nodo) * math.cos(u) - math.sin(nodo) * math.sin(u) * math.cos(i),
        math.sin(nodo) * math.cos(u) + math.cos(nodo) * math.sin(u) * math.cos(i),
        math.sin(u) * math.sin(i),
    ])


# ---------- lacune di Kirkwood: misura sulla distribuzione dei semiassi ----------
# Semiasse maggiore medio di Giove: Standish, «Keplerian Elements for Approximate Positions of
# the Major Planets» (JPL SSD), tabella 1, elementi J2000 validi dal 1800 al 2050.
A_GIOVE_UA = 5.20288700
# risonanze di moto medio p:q (l'asteroide compie p orbite mentre Giove ne compie q): le prime
# svuotano la fascia (lacune), le ultime due raccolgono asteroidi (gruppi di Hilda e Troiani)
RISONANZE = [(4, 1, "lacuna"), (3, 1, "lacuna"), (5, 2, "lacuna"), (7, 3, "lacuna"), (2, 1, "lacuna"),
             (3, 2, "gruppo"), (1, 1, "gruppo")]
KIRKWOOD = {"a_min": 1.5, "a_max": 5.5, "passo": 0.005, "finestra_lacuna": 0.05, "finestra_gruppo": 0.1}


def kirkwood() -> dict:
    """Istogramma dei semiassi di tutti gli asteroidi e posizione delle risonanze con Giove:
    a = a_Giove (q/p)^(2/3) dalla terza legge di Keplero. Per ogni lacuna si misura il minimo
    dell'istogramma entro la finestra intorno alla posizione prevista, per ogni gruppo il massimo."""
    d = _carica()
    k = KIRKWOOD
    a = d["a"][(d["tipo"] < 2) & np.isfinite(d["a"])]
    bordi = np.arange(k["a_min"], k["a_max"] + k["passo"] / 2, k["passo"])
    conteggi, _ = np.histogram(a, bordi)
    centri = (bordi[:-1] + bordi[1:]) / 2
    risonanze = []
    for p, q, tipo in RISONANZE:
        prevista = A_GIOVE_UA * (q / p) ** (2 / 3)
        w = k["finestra_lacuna"] if tipo == "lacuna" else k["finestra_gruppo"]
        dentro = np.nonzero(np.abs(centri - prevista) <= w)[0]
        j = dentro[np.argmin(conteggi[dentro])] if tipo == "lacuna" else dentro[np.argmax(conteggi[dentro])]
        risonanze.append({"p": p, "q": q, "tipo": tipo, "a_prevista_ua": prevista, "a_misurata_ua": float(centri[j]),
                          "scarto_ua": float(centri[j] - prevista), "conteggio": int(conteggi[j]), "finestra_ua": w})
    return {"tipo": "kirkwood", "asteroidi": int(len(a)), "bordi": [k["a_min"], k["a_max"]], "passo_ua": k["passo"],
            "conteggi": conteggi.tolist(), "risonanze": risonanze, "a_giove_ua": A_GIOVE_UA,
            "fonte_giove": "Standish, Keplerian Elements for Approximate Positions of the Major Planets, JPL SSD, tab. 1",
            "troiani": int(((a > A_GIOVE_UA - 0.15) & (a < A_GIOVE_UA + 0.15)).sum()),
            "hilda": int(((a > 3.7) & (a < 4.2)).sum())}
