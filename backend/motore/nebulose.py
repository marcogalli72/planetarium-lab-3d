# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Nebulose della Via Lattea da cataloghi pubblicati (servizio VizieR del CDS).

TIPI E CATALOGHI
- a emissione (regioni HII): catalogo WISE delle regioni HII galattiche, Anderson e colleghi
  (2014, ApJS 212, 1), solo le regioni confermate (classe K) e quelle di un gruppo con una
  regione confermata (classe G); raggio angolare e, dove misurata, distanza con il metodo;
- a riflessione: catalogo riunito di Magakian (2003, A&A 399, 141);
- oscure: catalogo di Lynds (1962, ApJS 7, 1), area e opacita' da 1 a 6;
- planetarie: le nebulose della banca dati HASH (Parker, Bojicic e Frew 2016) per cui Chornay e
  Walton (2021, A&A 656, A110) hanno individuato la stella centrale in Gaia EDR3, con lo stato
  HASH (vera, probabile, possibile) e, dove calcolata, la distanza dalla parallasse;
- resti di supernova: catalogo di Green (2025, VizieR VII/297) con le distanze, le eta' e il tipo
  di supernova di Ranasinghe e Leahy (2023, ApJS 265, 53) dove presenti.

DISTANZE. Solo misurate e pubblicate. Una regione HII senza distanza nel catalogo WISE prende
la distanza di un ammasso giovane di Kuhn e colleghi (2019, ApJ 870, 32, parallassi Gaia DR2) se
il centro dell'ammasso cade entro il raggio della regione; una nebulosa a riflessione prende
la distanza della stella che la illumina (numero HD nel catalogo di Magakian) se la stella e'
nel catalogo HYG del planetario. Le altre restano senza distanza: nella scena compaiono solo
come direzioni sul cielo visto dal Sole.

CATALOGHI APERTI (versione distribuibile). Senza i cataloghi protetti (nebulose.npz, dati.DATI_PROTETTI)
si usa nebulose_aperte.npz, con gli stessi campi, costruito da scarica_aperte e converti_aperte:
- OpenNGC (Mattia Verga, CC BY-SA 4.0), file NGC.csv e addendum.csv: planetarie (PN), a emissione
  (HII, EmN), a riflessione (RfN), oscure (DrkN) e nebulose diffuse (Neb, Cl+N: OpenNGC vi riunisce
  nebulose a emissione e a riflessione senza distinguerle). Esclusi gli oggetti di altre galassie:
  entro il semiasse maggiore di una galassia di OpenNGC, entro 8 gradi dal centro della Grande Nube di
  Magellano o 4 da quello della Piccola, o attribuiti alle Nubi dalle note di NED;
- resti di supernova: Ranasinghe e Leahy (2023, ApJS 265, 53, CC BY 4.0), con i nomi dei resti di
  OpenNGC il cui centro cade dentro il resto.
Distanze: Ranasinghe e Leahy per i resti (non i limiti); per gli altri l'inverso della parallasse
riportata da OpenNGC (di origine Gaia, senza errore), solo da 0,5 mas per le planetarie (una stella
centrale debole, errore fino a circa 0,1 mas) e da 0,2 mas per gli altri tipi (media sulle stelle
di un ammasso). Regole fissate prima del calcolo.

VERIFICA (criterio fissato prima del calcolo): le distanze delle nebulose planetarie usate nella
scena (Chornay e Walton 2021) contro quelle calcolate in modo indipendente da Gonzalez-Santamaria
e colleghi (2021, A&A 656, A51) con la stessa missione, per le nebulose comuni ai due cataloghi
con parallasse misurata almeno al 20% (parallasse diviso errore di almeno 5): mediana del
rapporto delle distanze fra 0,95 e 1,05 e almeno il 90% delle nebulose entro il 20%.
"""
import math
import re
import threading
from pathlib import Path

import numpy as np

TIPI = ("emissione", "riflessione", "oscura", "planetaria", "resto_supernova", "diffusa")

SERVIZI = ("https://vizier.cds.unistra.fr", "https://vizier.cfa.harvard.edu")
RICHIESTA = "/viz-bin/asu-tsv?-source={}&-out.max=unlimited&-out.all&-oc.form=dec"

# tabella VizieR, righe minime attese (controllo di formato)
TABELLE = {
    "wise": ("J/ApJS/212/1/wisecat", 8000),
    "kuhn": ("J/ApJ/870/32/table1", 30),
    "magakian": ("J/A+A/399/141/table1", 900),
    "lynds": ("VII/7A/ldn", 1700),
    "chornay": ("J/A+A/656/A110/tablea1", 2000),
    "gonzalez": ("J/A+A/656/A51/tablea2", 300),
    "green": ("VII/297/snrs", 300),
    "ranasinghe": ("J/ApJS/265/53/table1", 350),
}

FONTI = {
    "wise": "Anderson L. D. et al. (2014), ApJS 212, 1",
    "kuhn": "Kuhn M. A. et al. (2019), ApJ 870, 32",
    "magakian": "Magakian T. Yu. (2003), A&A 399, 141",
    "lynds": "Lynds B. T. (1962), ApJS 7, 1",
    "hash": "Parker Q. A., Bojicic I. S., Frew D. J. (2016), J. Phys. Conf. Ser. 728, 032008",
    "chornay": "Chornay N., Walton N. A. (2021), A&A 656, A110",
    "gonzalez": "Gonzalez-Santamaria I. et al. (2021), A&A 656, A51",
    "green": "Green D. A. (2025), A Catalogue of Galactic Supernova Remnants, VizieR VII/297",
    "ranasinghe": "Ranasinghe S., Leahy D. (2023), ApJS 265, 53",
    "hyg": "HYG v4.1 (astronexus)",
    "vizier": "Ochsenbein F., Bauer P., Marcout J. (2000), A&AS 143, 23 (VizieR)",
}

# nomi comuni: parola del catalogo -> chiave dei testi (neb_nome_<chiave>)
NOMI_COMUNI = {
    "Orion A": "orione", "M16": "aquila", "M8": "laguna", "M20": "trifida", "M17": "omega",
    "Rosette": "rosetta", "Carina": "carena", "NGC 2264": "cono",
    "NGC 6720": "anello", "NGC 7293": "elica", "NGC 6853": "manubrio", "NGC 6543": "occhio_di_gatto",
    "NGC 2392": "eschimese", "NGC 3132": "anello_australe",
    "Crab Nebula": "granchio", "Cygnus Loop": "velo", "Cas A": "cas_a", "Tycho": "tycho",
    "Kepler": "kepler", "SN1006": "sn1006", "Vela (XYZ)": "vela", "IC443": "medusa", "Cassiopeia A": "cas_a",
    "NGC2024": "fiamma",
    "Orion Nebula": "orione", "Rosette Nebula": "rosetta", "Carina Nebula": "carena", "Veil Nebula": "velo",
    "NGC 2024": "fiamma", "IC 443": "medusa", "NGC 1909": "testa_di_strega",
    "SNR G184.6-05.8": "granchio", "SNR G111.7-02.1": "cas_a", "SNR G120.1+01.4": "tycho", "SNR G004.5+06.8": "kepler",
    "SNR G327.6+14.6": "sn1006", "SNR G263.9-03.3": "vela", "SNR G189.1+03.0": "medusa", "SNR G074.0-08.5": "velo",
    "NGC 7023": "iris", "NGC 2068": "m78", "NGC 1435": "merope", "IC 2118": "testa_di_strega",
    "B33": "testa_di_cavallo", "B72": "serpente",
}

SOGLIA_MEDIANA = (0.95, 1.05)
SOGLIA_SCARTO = 0.20
SOGLIA_FRAZIONE = 0.90
PARALLASSE_SU_ERRORE = 5.0

# ---------- cataloghi aperti (versione distribuibile) ----------
OPENNGC = ("https://raw.githubusercontent.com/mattiaverga/OpenNGC/master/database_files/NGC.csv",
           "https://raw.githubusercontent.com/mattiaverga/OpenNGC/master/database_files/addendum.csv")
SERVIZI_APERTI = ("https://vizier.cds.unistra.fr", "https://vizier.idia.ac.za", "https://vizier.cfa.harvard.edu")
RANASINGHE = ("J/ApJS/265/53/table1", 350)
TIPI_OPENNGC = {"PN": 3, "HII": 0, "EmN": 0, "RfN": 1, "DrkN": 2, "Neb": 5, "Cl+N": 5}
GALASSIE_OPENNGC = ("G", "GPair", "GTrpl", "GGroup")
NUBI_MAGELLANO = ((80.894, -69.756, 8.0), (13.187, -72.829, 4.0))      # ra, dec, raggio in gradi
PARALLASSE_MINIMA = {3: 0.5}             # mas: planetarie; gli altri tipi PARALLASSE_MINIMA_ALTRI
PARALLASSE_MINIMA_ALTRI = 0.2
FONTI_APERTE = {
    "openngc": "OpenNGC, M. Verga (CC BY-SA 4.0), github.com/mattiaverga/OpenNGC",
    "ranasinghe": FONTI["ranasinghe"] + " (CC BY 4.0)",
    "vizier": FONTI["vizier"],
}


# ---------- scaricamento ed elaborazione ----------
def _leggi_tsv(percorso: Path) -> list:
    linee = [l for l in percorso.read_text(encoding="latin-1").splitlines() if l and not l.startswith("#")]
    if len(linee) < 4:
        return []
    testa = linee[0].split("\t")
    return [dict(zip(testa, (c.strip() for c in l.split("\t")))) for l in linee[3:]]


def _numero(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


def _sessagesimale(testo: str, ore: bool) -> float:
    """'16 28 51.5' (ore) o '-16 06 34' (gradi) in gradi; accetta anche due soli campi."""
    t = testo.strip()
    if not t:
        return math.nan
    segno = -1.0 if t.startswith("-") else 1.0
    parti = [abs(float(p)) for p in t.replace("+", "").replace("-", "").split()]
    v = sum(p / 60 ** i for i, p in enumerate(parti))
    return segno * v * (15.0 if ore else 1.0)


def scarica(dest: Path, scarica_url) -> str:
    """Scarica le tabelle VizieR (servizio del CDS, poi il mirror di Harvard) e prepara dest."""
    from .dati import _sha256
    grezzi = {}
    try:
        for chiave, (tabella, minimo) in TABELLE.items():
            p = dest.with_name(f"{dest.stem}.{chiave}.tsv")
            errore = None
            for servizio in SERVIZI:
                try:
                    scarica_url(servizio + RICHIESTA.format(tabella), p, nome=tabella)
                    if len(_leggi_tsv(p)) < minimo:
                        raise IOError(f"{tabella}: meno di {minimo} righe")
                    errore = None
                    break
                except Exception as e:          # si prova il servizio seguente
                    errore = e
            if errore:
                raise errore
            grezzi[chiave] = p
        converti(grezzi, dest)
        return _sha256(dest)
    finally:
        for p in grezzi.values():
            p.unlink(missing_ok=True)


def _alias(*testi) -> list:
    """Parole di un campo di nomi ('G016.995+00.868; M16' -> ['M16']), senza le coordinate."""
    uscita = []
    for t in testi:
        for p in re.split(r"[;,]", t or ""):
            p = p.strip()
            if p and not re.fullmatch(r"G\d{3}\.\d+[+-]\d{2}\.\d+[A-Z]?", p) and p not in uscita:
                uscita.append(p)
    return uscita


def converti(grezzi: dict, dest: Path):
    t = {k: _leggi_tsv(p) for k, p in grezzi.items()}
    voci = []   # dizionari con i campi del file compatto

    def voce(**k):
        base = {"tipo": 0, "nome": "", "alias": "", "ra": math.nan, "dec": math.nan, "raggio_arcmin": math.nan,
                "dist_pc": math.nan, "dist_meno": math.nan, "dist_piu": math.nan, "metodo": "", "classe": "",
                "eta_kanni": math.nan, "tipo_sn": "", "hd": 0.0, "png": ""}
        base.update(k)
        voci.append(base)

    # a emissione: WISE, classi K e G
    for r in t["wise"]:
        if r["Cl"] not in ("K", "G"):
            continue
        d = _numero(r["Dist"]) * 1000
        e = _numero(r["e_Dist"]) * 1000
        voce(tipo=0, nome=r["WISE"], alias="; ".join(_alias(r["HIIName"], r["Group"], r["Name"])),
             ra=_numero(r["_RA.icrs"]), dec=_numero(r["_DE.icrs"]), raggio_arcmin=_numero(r["Rad"]) / 60,
             dist_pc=d, dist_meno=e, dist_piu=e, metodo=r["Meth"] if math.isfinite(d) else "", classe=r["Cl"])
    # distanza dagli ammassi di Kuhn per le regioni che non l'hanno
    ammassi = [(_sessagesimale(r["RAJ2000"], True), _sessagesimale(r["DEJ2000"], False), _numero(r["Dist"]),
                _numero(r["e_Dist"]), _numero(r["E_Dist"]), r["Reg"]) for r in t["kuhn"]]
    for v in voci:
        if v["tipo"] != 0 or math.isfinite(v["dist_pc"]):
            continue
        for ra, dec, d, em, ep, reg in ammassi:
            if _separazione(v["ra"], v["dec"], ra, dec) * 60 <= v["raggio_arcmin"]:
                v.update(dist_pc=d, dist_meno=em, dist_piu=ep, metodo=f"kuhn:{reg}")
                break
    # a riflessione: Magakian
    for r in t["magakian"]:
        nomi = []
        if r["VdB"]:
            nomi.append(f"vdB {r['VdB']}")
        for x in re.split(r"[,;]", r["NGC/IC"] or ""):
            m = re.fullmatch(r"\s*(NGC|N|IC|I)\s*(\d+)\s*", x)
            if m:
                nomi.append(f"{'IC' if m.group(1) in ('IC', 'I') else 'NGC'} {m.group(2)}")
        if r["DG"]:
            nomi.append(f"DG {r['DG']}")
        hd = re.match(r"\s*(\d+)", r["HD"] or "")
        voce(tipo=1, nome=nomi[0] if nomi else f"Magakian {r['Seq']}", alias="; ".join(nomi[1:]),
             ra=_sessagesimale(r["RAJ2000"], True), dec=_sessagesimale(r["DEJ2000"], False),
             classe=r["Class"], hd=float(hd.group(1)) if hd else 0.0)
    # oscure: Lynds
    for r in t["lynds"]:
        area = _numero(r["Area"])
        barn = [f"B{b.strip()}" for b in re.split(r"[,\s]+", r["Barn"] or "") if b.strip()]
        voce(tipo=2, nome=f"LDN {r['LDN']}", alias="; ".join(barn),
             ra=_sessagesimale(r["_RA.icrs"], True), dec=_sessagesimale(r["_DE.icrs"], False),
             raggio_arcmin=math.sqrt(area / math.pi) * 60 if area > 0 else math.nan, classe=r["Opacity"])
    # planetarie: HASH tramite Chornay e Walton
    for r in t["chornay"]:
        d = _numero(r["rcomb"])
        voce(tipo=3, nome=r["Name"], alias=f"PN G{r['PNG']}", ra=_numero(r["pnRAdeg"]), dec=_numero(r["pnDEdeg"]),
             raggio_arcmin=_numero(r["pnRad"]) / 60, dist_pc=d, dist_meno=d - _numero(r["b_rcomb"]),
             dist_piu=_numero(r["B_rcomb"]) - d, metodo="gaia_edr3" if math.isfinite(d) else "", classe=r["pnStat"],
             png=r["PNG"])
    # resti di supernova: Green, con Ranasinghe e Leahy
    rana = {r["SNR"]: r for r in t["ranasinghe"]}
    for r in t["green"]:
        q = rana.get(r["SNR"], {})
        d = _numero(q.get("X")) * 1000 if q and not q.get("l_X") else math.nan
        maj, mi = _numero(r["MajDiam"]), _numero(r["MinDiam"])
        diam = math.sqrt(maj * mi) if math.isfinite(mi) else maj
        voce(tipo=4, nome=f"SNR {r['SNR']}", alias="; ".join(_alias(r["Names"])),
             ra=_sessagesimale(r["RAJ2000"], True), dec=_sessagesimale(r["DEJ2000"], False), raggio_arcmin=diam / 2,
             dist_pc=d, dist_meno=_numero(q.get("e_X")) * 1000, dist_piu=_numero(q.get("E_X")) * 1000,
             metodo="ranasinghe" if math.isfinite(d) else "", classe=r["type"],
             eta_kanni=_numero(q.get("Age")) if q and not q.get("l_Age") else math.nan, tipo_sn=q.get("SN", "") if q else "")
    uscita = {}
    for c in voci[0]:
        valori = [v[c] for v in voci]
        uscita[c] = np.array(valori, dtype="U120" if isinstance(valori[0], str) else np.float64)
    uscita["tipo"] = uscita["tipo"].astype(np.int8)
    g = t["gonzalez"]
    uscita["gs_png"] = np.array([r["PNG"].replace("PN G", "").strip() for r in g], dtype="U16")
    uscita["gs_dist"] = np.array([_numero(r["Dist"]) for r in g])
    uscita["gs_plx"] = np.array([_numero(r["Plx"]) for r in g])
    uscita["gs_eplx"] = np.array([_numero(r["e_Plx"]) for r in g])
    np.savez_compressed(dest, **uscita)


def _nome_openngc(nome: str) -> str:
    """'NGC0040' -> 'NGC 40', 'IC0443' -> 'IC 443', 'B033' -> 'B33', 'C099' -> 'C 99'."""
    m = re.fullmatch(r"(NGC|IC|C|B)0*(\d+)([A-Z]?)", nome.strip())
    if not m:
        return nome.strip()
    pref, num, suf = m.groups()
    return f"{pref}{num}{suf}" if pref == "B" else f"{pref} {num}{suf}"


def _sessagesimale_due_punti(testo: str, ore: bool) -> float:
    return _sessagesimale(testo.replace(":", " "), ore)


def scarica_aperte(dest: Path, scarica_url) -> str:
    """Scarica OpenNGC (GitHub) e la tabella di Ranasinghe e Leahy (VizieR e specchi) e prepara dest."""
    from .dati import _sha256
    grezzi = {}
    try:
        for chiave, url in zip(("ngc", "addendum"), OPENNGC):
            p = dest.with_name(f"{dest.stem}.{chiave}.csv")
            scarica_url(url, p, nome=url.rsplit("/", 1)[1])
            if not p.read_text(encoding="utf-8").startswith("Name;Type;RA;Dec"):
                raise IOError(f"OpenNGC {chiave}: formato non riconosciuto")
            grezzi[chiave] = p
        p = dest.with_name(f"{dest.stem}.ranasinghe.tsv")
        errore = None
        for servizio in SERVIZI_APERTI:
            try:
                scarica_url(servizio + RICHIESTA.format(RANASINGHE[0]), p, nome=RANASINGHE[0])
                if len(_leggi_tsv(p)) < RANASINGHE[1]:
                    raise IOError(f"{RANASINGHE[0]}: meno di {RANASINGHE[1]} righe")
                errore = None
                break
            except Exception as e:              # si prova il servizio seguente
                errore = e
        if errore:
            raise errore
        grezzi["ranasinghe"] = p
        converti_aperte(grezzi, dest)
        return _sha256(dest)
    finally:
        for p in grezzi.values():
            p.unlink(missing_ok=True)


def converti_aperte(grezzi: dict, dest: Path):
    import csv
    righe = []
    for chiave in ("ngc", "addendum"):
        with open(grezzi[chiave], encoding="utf-8", newline="") as f:
            righe += list(csv.DictReader(f, delimiter=";"))
    for r in righe:
        r["_ra"] = _sessagesimale_due_punti(r["RA"], True)
        r["_dec"] = _sessagesimale_due_punti(r["Dec"], False)
    galassie = [(r["_ra"], r["_dec"], _numero(r["MajAx"]) / 120.0) for r in righe
                if r["Type"] in GALASSIE_OPENNGC and math.isfinite(_numero(r["MajAx"])) and math.isfinite(r["_ra"])]

    def esterna(r) -> bool:
        if re.search(r"Magellanic|\bLMC\b|\bSMC\b", r["NED notes"] or ""):
            return True
        if any(_separazione(r["_ra"], r["_dec"], a, d) <= rag for a, d, rag in NUBI_MAGELLANO):
            return True
        return any(abs(r["_dec"] - d) <= rag and _separazione(r["_ra"], r["_dec"], a, d) <= rag for a, d, rag in galassie)

    voci = []

    def voce(**k):
        base = {"tipo": 0, "nome": "", "alias": "", "ra": math.nan, "dec": math.nan, "raggio_arcmin": math.nan,
                "dist_pc": math.nan, "dist_meno": math.nan, "dist_piu": math.nan, "metodo": "", "classe": "",
                "eta_kanni": math.nan, "tipo_sn": "", "hd": 0.0, "png": "", "catalogo": ""}
        base.update(k)
        voci.append(base)

    def alias_openngc(r) -> list:
        nomi = []
        if r["M"]:
            nomi.append(f"M{int(r['M'])}")
        nomi += [x.strip() for x in (r["Common names"] or "").split(",") if x.strip()]
        nomi += [x.strip() for x in (r["Identifiers"] or "").split(",") if x.strip()]
        return nomi

    resti_openngc = []
    for r in righe:
        if r["Type"] == "SNR" and math.isfinite(r["_ra"]) and not esterna(r):
            resti_openngc.append(r)
        k = TIPI_OPENNGC.get(r["Type"])
        if k is None or not math.isfinite(r["_ra"]) or esterna(r):
            continue
        pax = _numero(r["Pax"])
        minima = PARALLASSE_MINIMA.get(k, PARALLASSE_MINIMA_ALTRI)
        d = 1000.0 / pax if math.isfinite(pax) and pax >= minima else math.nan
        nomi = alias_openngc(r)
        png = next((x[4:].strip() for x in nomi if x.startswith("PN G")), "")
        voce(tipo=k, nome=_nome_openngc(r["Name"]), alias="; ".join(nomi), ra=r["_ra"], dec=r["_dec"],
             raggio_arcmin=_numero(r["MajAx"]) / 2, dist_pc=d,
             metodo="openngc_parallasse" if math.isfinite(d) else "", classe=r["Type"], png=png, catalogo="openngc")
    # resti di supernova: Ranasinghe e Leahy, con i nomi dei resti di OpenNGC che cadono dentro
    for q in _leggi_tsv(grezzi["ranasinghe"]):
        ra, dec = _numero(q["_RA.icrs"]), _numero(q["_DE.icrs"])
        s1, s2 = _numero(q["Size1"]), _numero(q["Size2"])
        raggio = (math.sqrt(s1 * s2) if math.isfinite(s2) else s1) / 2
        nomi = []
        for r in resti_openngc:
            if _separazione(ra, dec, r["_ra"], r["_dec"]) * 60 <= max(raggio, 1.0):
                nomi += [_nome_openngc(r["Name"])] + alias_openngc(r)
        d = _numero(q["X"]) * 1000 if not q["l_X"] else math.nan
        voce(tipo=4, nome=f"SNR {q['SNR']}", alias="; ".join(dict.fromkeys(nomi)), ra=ra, dec=dec,
             raggio_arcmin=raggio, dist_pc=d, dist_meno=_numero(q["e_X"]) * 1000 if math.isfinite(d) else math.nan,
             dist_piu=_numero(q["E_X"]) * 1000 if math.isfinite(d) else math.nan,
             metodo="ranasinghe" if math.isfinite(d) else "", classe=q["Type"],
             eta_kanni=_numero(q["Age"]) if not q["l_Age"] else math.nan, tipo_sn=q["SN"], catalogo="ranasinghe")
    uscita = {}
    for c in voci[0]:
        valori = [v[c] for v in voci]
        uscita[c] = np.array(valori, dtype="U400" if c == "alias" else "U120") if isinstance(valori[0], str) \
            else np.array(valori, dtype=np.float64)
    uscita["tipo"] = uscita["tipo"].astype(np.int8)
    np.savez_compressed(dest, **uscita)


def _separazione(ra1, de1, ra2, de2) -> float:
    """Separazione angolare in gradi."""
    a1, d1, a2, d2 = map(math.radians, (ra1, de1, ra2, de2))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(a1 - a2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ---------- uso ----------
_cache = None
_blocco = threading.Lock()


def completo() -> bool:
    """True con i cataloghi protetti installati (nebulose.npz), False con i cataloghi aperti."""
    from . import dati
    return dati.disponibile("nebulose.npz")


def disponibile() -> bool:
    from . import dati
    return completo() or dati.disponibile("nebulose_aperte.npz")


def _carica() -> dict:
    global _cache
    with _blocco:
        if _cache is None:
            from . import dati
            with np.load(dati.percorso("nebulose.npz" if completo() else "nebulose_aperte.npz")) as z:
                d = {k: z[k] for k in z.files}
            # nebulose a riflessione: distanza della stella che le illumina, se e' nel catalogo HYG
            d["metodo"] = d["metodo"].astype("U120")
            if dati.disponibile("hyg.npz"):
                with np.load(dati.percorso("hyg.npz")) as h:
                    per_hd = {int(x): float(dd) for x, dd in zip(h["hd"], h["dist"]) if np.isfinite(x) and x > 0}
                for i in np.nonzero((d["tipo"] == 1) & (d["hd"] > 0))[0]:
                    dd = per_hd.get(int(d["hd"][i]))
                    if dd:
                        d["dist_pc"][i] = dd
                        d["metodo"][i] = f"hyg:HD {int(d['hd'][i])}"
            _cache = d
    return _cache


def azzera():
    global _cache
    _cache = None


def _nome_comune(nome: str, alias: str, metodo: str = ""):
    # le regioni HII con la distanza di un ammasso di Kuhn si riconoscono anche dal nome dell'ammasso
    ammasso = [metodo[5:]] if metodo.startswith("kuhn:") else []
    for parola in [nome] + [a.strip() for a in alias.split(";")] + ammasso:
        if parola in NOMI_COMUNI:
            return NOMI_COMUNI[parola]
    return None


def elenco() -> dict:
    """Tutte le nebulose: posizione (con distanza) o direzione (senza), dimensioni e dati."""
    from .cataloghi import _cartesiane
    if not disponibile():
        raise ValueError("nebulose_non_disponibili")
    d = _carica()
    n = len(d["tipo"])
    ha = np.isfinite(d["dist_pc"]) & (d["dist_pc"] > 0)
    pos = _cartesiane(d["ra"], d["dec"], np.where(ha, d["dist_pc"], 1.0))
    raggio_pc = np.where(ha & np.isfinite(d["raggio_arcmin"]),
                         d["dist_pc"] * np.tan(np.radians(d["raggio_arcmin"] / 60)), np.nan)

    def r(x, c=4):
        return None if not np.isfinite(x) else round(float(x), c)
    voci = []
    for i in range(n):
        voci.append({
            "i": i, "tipo": TIPI[d["tipo"][i]], "nome": str(d["nome"][i]), "alias": str(d["alias"][i]),
            "comune": _nome_comune(str(d["nome"][i]), str(d["alias"][i]), str(d["metodo"][i])),
            "ra": r(d["ra"][i], 5), "dec": r(d["dec"][i], 5),
            "pos_pc": [round(float(x), 3 if ha[i] else 6) for x in pos[i]], "con_distanza": bool(ha[i]),
            "dist_pc": r(d["dist_pc"][i], 1), "dist_meno": r(d["dist_meno"][i], 1), "dist_piu": r(d["dist_piu"][i], 1),
            "metodo": str(d["metodo"][i]), "raggio_arcmin": r(d["raggio_arcmin"][i], 3),
            "raggio_pc": r(raggio_pc[i], 4), "classe": str(d["classe"][i]),
            "eta_kanni": r(d["eta_kanni"][i], 3), "tipo_sn": str(d["tipo_sn"][i]),
            "catalogo": str(d["catalogo"][i]) if "catalogo" in d else "",
        })
    # un nome comune a una sola voce: piu' regioni dello stesso complesso (per esempio tre regioni HII
    # WISE con alias «Orion A») lo darebbero piu' volte; resta alla piu' estesa, le altre col nome del catalogo
    migliore = {}
    for v in voci:
        if v["comune"]:
            k = migliore.get(v["comune"])
            if k is None or (v["raggio_arcmin"] or -1) > (k["raggio_arcmin"] or -1):
                migliore[v["comune"]] = v
    for v in voci:
        if v["comune"] and migliore[v["comune"]] is not v:
            v["comune"] = None
    conti = {t: {"totale": int(np.sum(d["tipo"] == k)), "con_distanza": int(np.sum((d["tipo"] == k) & ha))}
             for k, t in enumerate(TIPI)}
    return {"nebulose": voci, "conti": conti, "fonti": FONTI if completo() else FONTI_APERTE,
            "completo": completo()}


def verifica() -> dict:
    if not completo():
        # il riferimento (Gonzalez-Santamaria e colleghi 2021) fa parte dei cataloghi protetti
        raise ValueError("nebulose_verifica_protetta")
    d = _carica()
    gs = {str(p): (dd, pl, e) for p, dd, pl, e in zip(d["gs_png"], d["gs_dist"], d["gs_plx"], d["gs_eplx"])}
    righe = []
    for i in np.nonzero(d["tipo"] == 3)[0]:
        g = gs.get(str(d["png"][i]).strip())
        if not g or not np.isfinite(d["dist_pc"][i]):
            continue
        dd, pl, e = g
        if not (np.isfinite(dd) and np.isfinite(pl) and np.isfinite(e) and e > 0 and pl / e >= PARALLASSE_SU_ERRORE):
            continue
        righe.append({"png": str(d["png"][i]), "nome": str(d["nome"][i]), "chornay": float(d["dist_pc"][i]),
                      "gonzalez": float(dd), "rapporto": float(d["dist_pc"][i] / dd)})
    rapporti = np.array([x["rapporto"] for x in righe])
    mediana = float(np.median(rapporti)) if len(rapporti) else math.nan
    entro = float(np.mean(np.abs(rapporti - 1) <= SOGLIA_SCARTO)) if len(rapporti) else 0.0
    peggiori = sorted(righe, key=lambda x: -abs(x["rapporto"] - 1))[:8]
    return {
        "superata": bool(len(rapporti) > 0 and SOGLIA_MEDIANA[0] <= mediana <= SOGLIA_MEDIANA[1] and entro >= SOGLIA_FRAZIONE),
        "n": len(righe), "mediana": mediana, "frazione_entro": entro,
        "soglia_mediana": list(SOGLIA_MEDIANA), "soglia_scarto": SOGLIA_SCARTO, "soglia_frazione": SOGLIA_FRAZIONE,
        "parallasse_su_errore": PARALLASSE_SU_ERRORE, "peggiori": peggiori,
        "esempi": [x for x in righe if x["nome"] in ("NGC 7293", "NGC 6720", "NGC 6853", "NGC 6543")],
        "fonte": f"{FONTI['chornay']}; {FONTI['gonzalez']}",
    }
