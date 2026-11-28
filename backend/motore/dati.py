# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Gestione dei file di dati.

I file in uso stanno nella cartella dei dati (volume /dati), fuori dal repository.
Al primo avvio ogni file mancante si prende, nell'ordine:
1. dalla copia di riferimento inclusa nel programma (cartella dati_base, nell'immagine Docker);
2. dalla stessa copia pubblicata su Zenodo, se l'elenco ne indica il record;
3. dalla fonte originale.
Le copie 1 e 2 si accettano solo se l'impronta SHA-256 coincide con quella dell'elenco
dati_base/elenco.json; dalla fonte originale si accetta solo un file che supera i controlli
di formato e di numero di righe. Lo stato si legge con stato().

aggiorna_cataloghi() riscarica i cataloghi dalle fonti originali e sostituisce la copia in uso
solo con un file che supera gli stessi controlli: se qualcosa fallisce resta la copia di prima.
"""
import csv
import hashlib
import json
import os
import shutil
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

RADICE = Path(__file__).resolve().parents[2]
CARTELLA_DATI = Path(os.environ.get("PLANETARIUM_DATI", RADICE / "dati"))
CARTELLA_BASE = Path(os.environ.get("PLANETARIUM_DATI_BASE", RADICE / "dati_base"))
ZENODO = "https://zenodo.org/records/{record}/files/{nome}?download=1"

# Elenco dei file necessari: fonte originale, licenza, citazione richiesta.
# "ridistribuibile": la licenza permette di includerne una copia nel programma.
FILE_RICHIESTI = {
    "de440s.bsp": {
        "url": "https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp",
        "sottocartella": "effemeridi",
        "descrizione": "JPL DE440 (versione ridotta, dal 1849 al 2150)",
        "licenza": "NASA/JPL, nessuna condizione indicata dalla pagina di distribuzione",
        "citazione": "Park, R. S. et al. 2021, AJ 161, 105, doi:10.3847/1538-3881/abd414",
        "ridistribuibile": True,
    },
    # Satelliti dei pianeti giganti e di Plutone: estratti dei file SPK ufficiali del JPL
    # (satelliti.py), solo i corpi simulati e lo stesso intervallo di DE440s.
    **{nome: {
        "url": f"https://ssd.jpl.nasa.gov/ftp/eph/satellites/bsp/{origine}",
        "sottocartella": "effemeridi",
        "differito": True,
        "descrizione": descrizione,
        "elabora": "spk_estratto",
        "baricentro": baricentro,
        "bersagli": bersagli,
        "licenza": "NASA/JPL, nessuna condizione indicata dalla pagina di distribuzione",
        "citazione": citazione,
        "ridistribuibile": True,
        "satelliti": True,       # si riscarica con «Scarica i dati dei satelliti»
    } for nome, origine, baricentro, bersagli, descrizione, citazione in (
        ("satelliti_giove.bsp", "jup365.bsp", 5, (599, 501, 502, 503, 504),
         "JPL JUP365: Giove, Io, Europa, Ganimede, Callisto (dal 1849 al 2150)",
         "NASA/JPL Solar System Dynamics, effemeride dei satelliti JUP365 (ssd.jpl.nasa.gov, file jup365.bsp)"),
        ("satelliti_saturno.bsp", "sat441l.bsp", 6, (699, 601, 602, 603, 604, 605, 606, 608),
         "JPL SAT441: Saturno, Mimas, Encelado, Teti, Dione, Rea, Titano, Giapeto (dal 1849 al 2150)",
         "NASA/JPL Solar System Dynamics, effemeride dei satelliti SAT441 (ssd.jpl.nasa.gov, file sat441l.bsp)"),
        ("satelliti_urano.bsp", "ura184.bsp", 7, (799, 701, 702, 703, 704, 705),
         "JPL URA184: Urano, Ariel, Umbriel, Titania, Oberon, Miranda (dal 1849 al 2150)",
         "NASA/JPL Solar System Dynamics, effemeride dei satelliti URA184 (ssd.jpl.nasa.gov, file ura184.bsp)"),
        ("satelliti_nettuno.bsp", "nep098.bsp", 8, (899, 801),
         "JPL NEP098: Nettuno e Tritone (dal 1849 al 2150)",
         "NASA/JPL Solar System Dynamics, effemeride dei satelliti NEP098 (ssd.jpl.nasa.gov, file nep098.bsp)"),
        ("satelliti_plutone.bsp", "plu060.bsp", 9, (999, 901),
         "JPL PLU060: Plutone e Caronte (dal 1849 al 2150)",
         "NASA/JPL Solar System Dynamics, effemeride dei satelliti PLU060 (ssd.jpl.nasa.gov, file plu060.bsp)"),
    )},
    # Tracce evolutive MIST v1.2, metallicita' solare: si scarica l'archivio ufficiale,
    # se ne controlla l'impronta e lo si riduce a un file compatto (modulo mist.py).
    # Il sito non concede una licenza («All rights reserved»): non se ne include copia.
    "mist_feh0.npz": {
        "url": "https://mist.science/data/tarballs_v1.2/MIST_v1.2_feh_p0.00_afe_p0.0_vvcrit0.4_EEPS.txz",
        "sottocartella": "mist",
        "descrizione": "MIST v1.2, [Fe/H] = 0, v/vcrit = 0,4 (Choi et al. 2016)",
        "sha256": "64644c1be477ae72121bd822b5f0eb67538e7ad8e5374109f52bec8733f32fcb",
        "elabora": "mist",
        "licenza": "© MIST, all rights reserved (mist.science): nessuna licenza di ridistribuzione",
        "citazione": "Choi, J. et al. 2016, ApJ 823, 102; Dotter, A. 2016, ApJS 222, 8",
        "ridistribuibile": False,
        "protetto": "mist",
    },
    # Le stesse tracce MIST, per le stelle da 9 masse solari, con la massa del nucleo di carbonio
    # e ossigeno (esperimento dalla stella al buco nero): stesso archivio, altro file compatto.
    "mist_massicce_feh0.npz": {
        "url": "https://mist.science/data/tarballs_v1.2/MIST_v1.2_feh_p0.00_afe_p0.0_vvcrit0.4_EEPS.txz",
        "sottocartella": "mist",
        "differito": True,
        "descrizione": "MIST v1.2, [Fe/H] = 0, v/vcrit = 0,4, stelle da 9 masse solari con i nuclei (Choi et al. 2016)",
        "sha256": "64644c1be477ae72121bd822b5f0eb67538e7ad8e5374109f52bec8733f32fcb",
        "elabora": "mist_massicce",
        "licenza": "© MIST, all rights reserved (mist.science): nessuna licenza di ridistribuzione",
        "citazione": "Choi, J. et al. 2016, ApJ 823, 102; Dotter, A. 2016, ApJS 222, 8",
        "ridistribuibile": False,
        "protetto": "mist",
    },
    # Gaia Catalogue of Nearby Stars (Smart e colleghi 2021, A&A 649, A6): 331.312 stelle
    # entro 100 pc, dall'archivio Gaia dell'ESA (tabella external.gaiaedr3_gcns_main_1).
    "gcns.npz": {
        "url": "https://gea.esac.esa.int/tap-server/tap/sync",
        "post": {
            "REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "MAXREC": "400000",
            "QUERY": ("SELECT source_id, ra, dec, parallax, parallax_error, pmra, pmdec, "
                      "phot_g_mean_mag, phot_bp_mean_mag, phot_rp_mean_mag, adoptedrv, wd_prob, dist_50 "
                      "FROM external.gaiaedr3_gcns_main_1"),
        },
        "sottocartella": "stelle",
        "descrizione": "Gaia Catalogue of Nearby Stars (Smart et al. 2021), archivio Gaia ESA",
        "elabora": "gcns",
        "righe_attese": 331312,
        "licenza": "CC BY-NC 3.0 IGO (dati Gaia, ESA)",
        "citazione": ("Gaia Collaboration, Smart, R. L. et al. 2021, A&A 649, A6; dati della missione "
                      "Gaia dell'ESA, elaborati dal Gaia DPAC"),
        "ridistribuibile": True,
        "aggiornabile": True,
    },
    # HYG v4.1 (Hipparcos, Yale, Gliese; astronexus, CC BY-SA 4.0): nomi e stelle troppo
    # brillanti per Gaia.
    "hyg.npz": {
        "url": "https://raw.githubusercontent.com/astronexus/HYG-Database/main/hyg/CURRENT/hygdata_v41.csv",
        "sottocartella": "stelle",
        "descrizione": "HYG v4.1 (astronexus)",
        "elabora": "hyg",
        "licenza": "CC BY-SA 4.0",
        "citazione": "HYG Stellar Database v4.1, D. Nash (astronexus); Hipparcos, van Leeuwen 2007",
        "ridistribuibile": True,
        "aggiornabile": True,
    },
    # Sequenza media delle nane di Mamajek (Pecaut e Mamajek 2013, versione 2022.04.16):
    # temperatura efficace dal colore. Il file chiede la citazione ma non concede una licenza.
    "mamajek.txt": {
        "url": "https://www.pas.rochester.edu/~emamajek/EEM_dwarf_UBVIJHK_colors_Teff.txt",
        "sottocartella": "stelle",
        "descrizione": "E. Mamajek, A Modern Mean Dwarf Stellar Color and Effective Temperature Sequence",
        "licenza": "nessuna licenza indicata nel file: se ne chiede la citazione",
        "citazione": "Pecaut, M. J. & Mamajek, E. E. 2013, ApJS 208, 9",
        "ridistribuibile": False,
        "protetto": "mamajek",
    },
    # NASA Exoplanet Archive, tabella pscomppars (un pianeta per riga, parametri coerenti).
    "esopianeti.csv": {
        "url": "https://exoplanetarchive.ipac.caltech.edu/TAP/sync",
        "post": {
            "format": "csv",
            "query": ("select pl_name,hostname,gaia_dr3_id,sy_dist,ra,dec,sy_snum,sy_pnum,st_mass,st_rad,"
                      "st_teff,st_lum,st_age,sy_vmag,pl_orbper,pl_orbsmax,pl_orbeccen,pl_orbincl,pl_orblper,pl_bmasse,"
                      "pl_bmassprov,pl_rade,pl_tranmid,disc_year,discoverymethod,pl_orbper_reflink "
                      "from pscomppars"),
        },
        "sottocartella": "stelle",
        "descrizione": "NASA Exoplanet Archive, Planetary Systems Composite Parameters",
        "licenza": "NASA Exoplanet Archive (NASA/Caltech-IPAC), con il ringraziamento richiesto dall'archivio",
        "citazione": ("This research has made use of the NASA Exoplanet Archive, which is operated by the "
                      "California Institute of Technology, under contract with the National Aeronautics and "
                      "Space Administration under the Exoplanet Exploration Program; Christiansen et al. 2025, "
                      "PSJ, doi:10.3847/PSJ/ade3c2"),
        "ridistribuibile": True,
        "aggiornabile": True,
    },
    # Gaia DR3, stelle della Galassia con G < 12 e parallasse al 20% o meglio, oltre i 100 pc.
    # Si scarica per zone di cielo (gaia_dr3.py) dal servizio dell'ARI di Heidelberg, che
    # ospita la stessa tabella dell'archivio ESA; l'archivio ESA e' la seconda scelta.
    "gaia_dr3_g12.npz": {
        "url": "https://gaia.ari.uni-heidelberg.de/tap/sync",
        "url_alternativi": ["https://gea.esac.esa.int/tap-server/tap/sync"],
        "zone": True,
        "differito": True,       # si installa dopo l'avvio: il programma e' gia' utilizzabile
        "sottocartella": "stelle",
        "descrizione": "Gaia DR3, gaia_source: G < 12, parallax_over_error > 5, parallasse fino a 10 mas",
        "elabora": "gaia_dr3",
        "licenza": "CC BY-NC 3.0 IGO (dati Gaia, ESA)",
        "citazione": ("Gaia Collaboration, Vallenari, A. et al. 2023, A&A 674, A1; dati della missione "
                      "Gaia dell'ESA, elaborati dal Gaia DPAC"),
        "ridistribuibile": True,
        "aggiornabile": True,
    },
    # Nebulose della Via Lattea: otto tabelle del servizio VizieR del CDS (mirror di Harvard come
    # seconda scelta) riunite in un npz (modulo nebulose.py).
    "nebulose.npz": {
        "url": "https://vizier.cds.unistra.fr/viz-bin/asu-tsv",
        "differito": True,
        "sottocartella": "nebulose",
        "descrizione": ("Nebulose: regioni HII WISE, nebulose a riflessione di Magakian, oscure di Lynds, "
                        "planetarie HASH con Gaia EDR3, resti di supernova di Green, ammassi di Kuhn"),
        "elabora": "nebulose",
        "licenza": ("nessuna licenza aperta per WISE, Magakian, Lynds, HASH, Chornay e Walton, Gonzalez-Santamaria "
                    "e colleghi, Kuhn e colleghi: serve il permesso dei titolari"),
        "citazione": ("Anderson et al. 2014, ApJS 212, 1; Magakian 2003, A&A 399, 141; Lynds 1962, ApJS 7, 1; "
                      "Parker, Bojicic & Frew 2016, J. Phys. Conf. Ser. 728, 032008; Chornay & Walton 2021, A&A 656, A110; "
                      "Gonzalez-Santamaria et al. 2021, A&A 656, A51; Green 2025, VizieR VII/297; "
                      "Ranasinghe & Leahy 2023, ApJS 265, 53; Kuhn et al. 2019, ApJ 870, 32; "
                      "VizieR: Ochsenbein, Bauer & Marcout 2000, A&AS 143, 23"),
        "ridistribuibile": False,
        "protetto": "nebulose",
    },
    # Nebulose dai cataloghi aperti (versione distribuibile): OpenNGC da GitHub e la tabella di
    # Ranasinghe e Leahy 2023 da VizieR (modulo nebulose.py). Si usano quando nebulose.npz manca.
    "nebulose_aperte.npz": {
        "url": "https://raw.githubusercontent.com/mattiaverga/OpenNGC/master/database_files/NGC.csv",
        "differito": True,
        "sottocartella": "nebulose",
        "descrizione": "Nebulose: OpenNGC (NGC.csv e addendum.csv) e resti di supernova di Ranasinghe e Leahy 2023",
        "elabora": "nebulose_aperte",
        "licenza": ("OpenNGC: CC BY-SA 4.0; Ranasinghe e Leahy 2023: CC BY 4.0; le parallassi riportate da "
                    "OpenNGC sono di origine Gaia (CC BY-NC 3.0 IGO)"),
        "citazione": ("OpenNGC, M. Verga, github.com/mattiaverga/OpenNGC; Ranasinghe & Leahy 2023, ApJS 265, 53; "
                      "VizieR: Ochsenbein, Bauer & Marcout 2000, A&AS 143, 23"),
        "ridistribuibile": True,
        "aggiornabile": True,
    },
    # Asteroidi e comete conosciuti: elementi orbitali osculanti del JPL Solar System Dynamics,
    # tre tabelle (numerati, non numerati, comete) riunite in un npz (modulo piccoli_corpi.py).
    "piccoli_corpi.npz": {
        "url": "https://ssd.jpl.nasa.gov/dat/ELEMENTS.NUMBR.gz",
        "differito": True,
        "sottocartella": "piccoli_corpi",
        "descrizione": "JPL SSD, elementi orbitali di asteroidi numerati, non numerati e comete",
        "elabora": "piccoli_corpi",
        "licenza": "NASA/JPL, nessuna condizione indicata dalla pagina di distribuzione",
        "citazione": "NASA/JPL Solar System Dynamics (ssd.jpl.nasa.gov), tabelle ELEMENTS.NUMBR, ELEMENTS.UNNUM ed ELEMENTS.COMET",
        "ridistribuibile": True,
        "aggiornabile": True,
    },
}

# Un catalogo aggiornato non puo' perdere piu' del 5% delle righe della copia in uso
CALO_MASSIMO = 0.05

# intervallo degli estratti dei satelliti: lo stesso di DE440s, dal 26 dicembre 1849 al 22 gennaio 2150
# (giorni giuliani TDB letti dal file de440s.bsp)
INTERVALLO_SPK_JD = (2396752.5, 2506352.5)

# senza le effemeridi il programma non parte; gli altri file, se mancano, tolgono solo
# la parte che li usa e si riprovano al prossimo avvio
ESSENZIALI = {"de440s.bsp"}

# ---------- dati protetti ----------
# Dati senza licenza di ridistribuzione: il programma non li include e non li scarica da solo.
# Chi ha l'autorizzazione del titolare li scarica con il pulsante della finestra Info (dopo la
# dichiarazione) oppure deposita gli originali nella cartella dei dati aggiuntivi; il programma
# riconosce gli originali (impronta SHA-256 o formato), li converte e li usa, senza altri passaggi.
# I testi per l'interfaccia (condizioni, funzioni, sostituto) stanno nei file delle lingue,
# con le chiavi prot_<id>_...
CARTELLA_AGGIUNTIVI = Path(os.environ.get("PLANETARIUM_DATI_AGGIUNTIVI", RADICE / "dati_aggiuntivi"))
MIST_URL = "https://mist.science/data/tarballs_v1.2/MIST_v1.2_feh_p0.00_afe_p0.0_vvcrit0.4_EEPS.txz"
DATI_PROTETTI = {
    "mist": {
        "titolare": "MIST, MESA Isochrones and Stellar Tracks (J. Choi, A. Dotter e colleghi)",
        "pagina": "https://mist.science",
        "file": ["mist_feh0.npz", "mist_massicce_feh0.npz"],
        "elabora": "mist",
        "originali": [{"nome": MIST_URL.rsplit("/", 1)[1], "url": [MIST_URL], "byte": 112024408,
                       "sha256": "64644c1be477ae72121bd822b5f0eb67538e7ad8e5374109f52bec8733f32fcb"}],
    },
    "mamajek": {
        "titolare": "E. E. Mamajek (University of Rochester)",
        "pagina": "https://www.pas.rochester.edu/~emamajek/EEM_dwarf_UBVIJHK_colors_Teff.txt",
        "file": ["mamajek.txt"],
        "elabora": "copia",
        # il file cambia versione nel tempo: si riconosce dal formato, non dall'impronta
        "originali": [{"nome": "EEM_dwarf_UBVIJHK_colors_Teff.txt", "formato": "mamajek",
                       "url": ["https://www.pas.rochester.edu/~emamajek/EEM_dwarf_UBVIJHK_colors_Teff.txt"]}],
    },
    "nebulose": {
        "titolare": ("autori dei cataloghi: Anderson et al. 2014, Kuhn et al. 2019, Magakian 2003, Lynds 1962, "
                     "Chornay e Walton 2021, Gonzalez-Santamaria et al. 2021, Green 2025; distribuiti dal CDS (VizieR)"),
        "pagina": "https://vizier.cds.unistra.fr",
        "file": ["nebulose.npz"],
        "elabora": "nebulose",
        "originali": None,      # le otto tabelle VizieR, da nebulose.TABELLE (_originali)
    },
}


def _originali(id_dato: str) -> list:
    d = DATI_PROTETTI[id_dato]
    if d["originali"] is None:
        from . import nebulose
        # anche la tabella di Ranasinghe e Leahy (CC BY 4.0) serve alla conversione: si scarica con le altre
        d["originali"] = [{"nome": "vizier_" + tabella.replace("/", "_").replace("+", "_") + ".tsv",
                           "formato": "vizier", "tabella": tabella, "chiave": chiave, "minimo": minimo,
                           "url": [s + nebulose.RICHIESTA.format(tabella) for s in nebulose.SERVIZI]}
                          for chiave, (tabella, minimo) in nebulose.TABELLE.items()]
    return d["originali"]

_stato = {"fase": "attesa", "file": None, "scaricati": 0, "totale": 0, "errore": None, "mancanti": {}}
_aggiornamento = {"fase": "fermo", "file": None, "esiti": {}, "inizio": None, "fine": None}
_blocco = threading.Lock()
_blocco_manifesto = threading.RLock()


def percorso(nome: str) -> Path:
    voce = FILE_RICHIESTI[nome]
    return CARTELLA_DATI / voce["sottocartella"] / nome


def stato() -> dict:
    with _blocco:
        return json.loads(json.dumps(_stato))


def disponibile(nome: str) -> bool:
    return percorso(nome).exists()


_sottofondo = threading.local()


def _aggiorna(**kw):
    with _blocco:
        # i file differiti scrivono il loro avanzamento a parte: la fase del programma resta "pronto"
        if getattr(_sottofondo, "attivo", False):
            _stato.setdefault("sottofondo", {}).update(kw)
        else:
            _stato.update(kw)


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def elenco_base() -> dict:
    """Elenco della copia di riferimento: impronte, date, record Zenodo."""
    try:
        return json.loads((CARTELLA_BASE / "elenco.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"file": {}, "zenodo": None}


def manifesto() -> dict:
    try:
        return json.loads((CARTELLA_DATI / "manifesto.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _registra_manifesto(nome: str, p: Path, origine: str, impronta_sorgente: str | None = None,
                        data_dati: str | None = None):
    """Registra impronta, origine e data del file in uso, per controlli successivi."""
    voce = {
        "sha256": _sha256(p),
        "byte": p.stat().st_size,
        "origine": origine,                    # inclusa, zenodo, originale, aggiornamento
        "url": FILE_RICHIESTI[nome]["url"],
        "sha256_sorgente": impronta_sorgente,
        "data_dati": data_dati or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "installato": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    # il primo avvio e i file differiti registrano in parallelo: lettura e scrittura sotto un solo
    # blocco, e scrittura atomica (file temporaneo poi sostituito), cosi' nessuna voce va persa
    with _blocco_manifesto:
        dati = manifesto()
        dati[nome] = voce
        temporaneo = CARTELLA_DATI / "manifesto.json.tmp"
        temporaneo.write_text(json.dumps(dati, indent=2), encoding="utf-8")
        os.replace(temporaneo, CARTELLA_DATI / "manifesto.json")


# ---------- controlli ----------
def _righe(p: Path) -> int:
    """Numero di voci di un file di dati (righe di un csv, stelle di un npz, segmenti di un SPK)."""
    if p.suffix == ".bsp":
        from jplephem.spk import SPK
        k = SPK.open(str(p))
        try:
            return len(k.segments)
        finally:
            k.close()
    if p.suffix == ".npz":
        import numpy as np
        with np.load(p) as z:
            return len(z[z.files[0]])
    if p.name.startswith("mamajek"):
        from . import cataloghi
        return len(cataloghi.sequenza_mamajek(p)["bp_rp"][0])
    with open(p, encoding="utf-8") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def _controlla(nome: str, p: Path):
    """Controlli di formato su un file preparato dalla fonte originale."""
    if p.suffix == ".bsp":
        # file binario SPK: si apre come effemeride e si controllano i segmenti usati dal programma
        from jplephem.spk import SPK
        try:
            k = SPK.open(str(p))
        except Exception as e:
            raise IOError(f"{nome}: non e' un file SPK leggibile ({e})")
        try:
            coppie = {(s.center, s.target) for s in k.segments}
            voce = FILE_RICHIESTI[nome]
            if voce.get("bersagli"):
                # estratto dei satelliti: ogni corpo coperto per tutto l'intervallo di DE440s
                richieste = {(voce["baricentro"], b) for b in voce["bersagli"]}
                # ogni corpo si calcola davvero a date distribuite su tutto l'intervallo (circa ogni 10 anni)
                from .satelliti import _vettore
                date = [INTERVALLO_SPK_JD[0] + 1 + i * (INTERVALLO_SPK_JD[1] - INTERVALLO_SPK_JD[0] - 2) / 30 for i in range(31)]
                for c, b in richieste & coppie:
                    seg = [s for s in k.segments if (s.center, s.target) == (c, b)]
                    try:
                        for jd in date:
                            _vettore(seg, jd)
                    except ValueError:
                        raise IOError(f"{nome}: il corpo {b} non copre tutto l'intervallo")
            else:
                richieste = {(0, 10), (0, 3), (3, 399), (3, 301)}   # Sole, baricentro Terra-Luna, Terra, Luna
        finally:
            k.close()
        if not richieste <= coppie:
            raise IOError(f"{nome}: mancano segmenti dell'effemeride ({sorted(richieste - coppie)})")
        return
    if nome == "esopianeti.csv":
        with open(p, encoding="utf-8") as f:
            colonne = next(csv.reader(f), [])
        richieste = [c.strip() for c in FILE_RICHIESTI[nome]["post"]["query"].split("select ")[1].split(" from")[0].split(",")]
        mancano = [c for c in richieste if c not in colonne]
        if mancano:
            raise IOError(f"{nome}: risposta dell'archivio non valida (mancano {', '.join(mancano[:3])})")
    n = _righe(p)
    if n < 10:
        raise IOError(f"{nome}: file non valido ({n} righe)")
    in_uso = percorso(nome)
    if in_uso.exists() and in_uso != p:
        prima = _righe(in_uso)
        if n < (1 - CALO_MASSIMO) * prima:
            raise IOError(f"{nome}: {n} righe contro {prima} della copia in uso")


# ---------- sorgenti ----------
def _scarica_url(url: str, dest: Path, corpo: bytes | None = None, nome: str = ""):
    _aggiorna(fase="scaricamento", file=nome, scaricati=0, totale=0)
    richiesta = urllib.request.Request(url, data=corpo, headers={"User-Agent": "Planetarium/0.1"})
    with urllib.request.urlopen(richiesta, timeout=600) as r, open(dest, "wb") as f:
        totale = int(r.headers.get("Content-Length") or 0)
        _aggiorna(totale=totale)
        letti = 0
        while True:
            blocco = r.read(1 << 20)
            if not blocco:
                break
            f.write(blocco)
            letti += len(blocco)
            _aggiorna(scaricati=letti)
    if totale and dest.stat().st_size != totale:
        raise IOError(f"{nome}: scaricati {dest.stat().st_size} byte su {totale}")


def _da_copia(nome: str) -> bool:
    """Copia di riferimento inclusa nel programma, poi Zenodo; vero se installata."""
    base = elenco_base()
    attesa = base.get("file", {}).get(nome)
    if not attesa:
        return False
    dest = percorso(nome)
    dest.parent.mkdir(parents=True, exist_ok=True)
    parziale = dest.with_name(dest.name + ".part")
    inclusa = CARTELLA_BASE / nome
    origini = []
    if inclusa.exists():
        origini.append(("inclusa", lambda: shutil.copyfile(inclusa, parziale)))
    if base.get("zenodo"):
        url = ZENODO.format(record=base["zenodo"], nome=nome)
        origini.append(("zenodo", lambda: _scarica_url(url, parziale, nome=nome)))
    for origine, prendi in origini:
        try:
            _aggiorna(fase="copia" if origine == "inclusa" else "scaricamento", file=nome)
            prendi()
            if _sha256(parziale) != attesa["sha256"]:
                raise IOError("impronta diversa da quella dell'elenco")
            parziale.replace(dest)
            _registra_manifesto(nome, dest, origine, attesa.get("sha256_sorgente"), attesa.get("data_dati"))
            return True
        except Exception:
            parziale.unlink(missing_ok=True)
    return False


def _prepara_da_originale(nome: str, dest: Path) -> str:
    """Scarica dalla fonte originale ed elabora in dest; restituisce l'impronta della sorgente."""
    voce = FILE_RICHIESTI[nome]
    dest.parent.mkdir(parents=True, exist_ok=True)
    grezzo = dest.with_name(dest.name + ".scaricato")
    if voce.get("zone"):
        # scaricamento per zone di cielo: ogni zona e' una richiesta breve e si salva a parte
        from . import gaia_dr3
        cartella = dest.with_name(dest.stem + ".zone")
        # le zone gia' scaricate restano se qualcosa fallisce: il tentativo successivo riprende da li'
        _aggiorna(fase="scaricamento", file=nome, scaricati=0, totale=gaia_dr3.ZONE)
        unito = gaia_dr3.scarica([voce["url"]] + voce.get("url_alternativi", []), cartella,
                                 lambda fatte, tot: _aggiorna(scaricati=fatte, totale=tot))
        impronta = _sha256(unito)
        _aggiorna(fase="elaborazione", file=nome)
        gaia_dr3.converti(unito, dest)
        shutil.rmtree(cartella, ignore_errors=True)
        return impronta
    if voce.get("elabora") == "piccoli_corpi":
        # tre tabelle da scaricare e riunire
        from . import piccoli_corpi
        return piccoli_corpi.scarica(dest, _scarica_url)
    if voce.get("elabora") == "nebulose_aperte":
        # OpenNGC e Ranasinghe e Leahy da scaricare e riunire
        from . import nebulose
        return nebulose.scarica_aperte(dest, _scarica_url)
    if voce.get("elabora") == "nebulose":
        # otto tabelle VizieR da scaricare e riunire
        from . import nebulose
        return nebulose.scarica(dest, _scarica_url)
    if voce.get("elabora") == "spk_estratto":
        # dal file SPK del JPL si leggono solo i corpi e gli anni che servono (richieste parziali)
        from . import satelliti
        _aggiorna(fase="scaricamento", file=nome, scaricati=0, totale=0)
        satelliti.scarica_estratto(voce["url"], voce["bersagli"], dest)
        return None
    corpo = urllib.parse.urlencode(voce["post"]).encode() if voce.get("post") else None
    try:
        _scarica_url(voce["url"], grezzo, corpo, nome)
        impronta = _sha256(grezzo)
        if voce.get("sha256") and impronta != voce["sha256"]:
            raise IOError(f"{nome}: impronta SHA-256 diversa da quella attesa")
        if voce.get("elabora"):
            _aggiorna(fase="elaborazione", file=nome)
        if voce.get("elabora") == "mist":
            from . import mist
            mist.converti(grezzo, dest)
        elif voce.get("elabora") == "mist_massicce":
            from . import mist
            mist.converti_massicce(grezzo, dest)
        elif voce.get("elabora") in ("gcns", "hyg"):
            from . import cataloghi
            getattr(cataloghi, "converti_" + voce["elabora"])(grezzo, dest, voce.get("righe_attese"))
        else:
            grezzo.replace(dest)
        return impronta
    finally:
        grezzo.unlink(missing_ok=True)


def _temporaneo(nome: str) -> Path:
    d = percorso(nome)
    return d.with_name(d.stem + ".nuovo" + d.suffix)


def _installa(nome: str):
    """Primo avvio: copia inclusa, Zenodo, fonte originale."""
    if _da_copia(nome):
        return
    nuovo = _temporaneo(nome)
    try:
        impronta = _prepara_da_originale(nome, nuovo)
        _controlla(nome, nuovo)
        nuovo.replace(percorso(nome))
    finally:
        nuovo.unlink(missing_ok=True)
    _registra_manifesto(nome, percorso(nome), "originale", impronta)


def prepara(al_termine=None):
    """Installa i file mancanti, poi chiama al_termine(). Non blocca."""

    def lavoro():
        mancanti = {}
        differiti = [n for n, v in FILE_RICHIESTI.items() if v.get("differito") and not v.get("protetto")]
        for nome, voce in FILE_RICHIESTI.items():
            # i dati protetti non si scaricano mai da soli: vengono dalla cartella dei dati aggiuntivi
            if percorso(nome).exists() or nome in differiti or voce.get("protetto"):
                continue
            try:
                _installa(nome)
            except Exception as e:  # lo stato mostra l'errore nell'interfaccia
                if nome in ESSENZIALI:
                    _aggiorna(fase="errore", errore=f"{nome}: {e}")
                    return
                mancanti[nome] = str(e)[:300]
        da_fare = [n for n in differiti if not percorso(n).exists()]
        _aggiorna(fase="pronto", file=None, mancanti={**mancanti, **{n: "in_corso" for n in da_fare}})
        if al_termine:
            al_termine()
        # file grandi da preparare dopo l'avvio (catalogo Gaia DR3 della Galassia)
        _sottofondo.attivo = True
        for nome in da_fare:
            try:
                _installa(nome)
                esito = None
            except Exception as e:
                esito = str(e)[:300]
            with _blocco:
                if esito:
                    _stato["mancanti"][nome] = esito
                else:
                    _stato["mancanti"].pop(nome, None)
        # originali dei dati protetti depositati nella cartella dei dati aggiuntivi
        if _occupa():
            try:
                integra_cartella()
            except Exception as e:
                with _blocco:
                    _protetti.update(fase="concluso", errore=str(e)[:300])
        _aggiorna(fase="fatto", file=None)

    threading.Thread(target=lavoro, daemon=True).start()


# ---------- aggiornamento dei cataloghi ----------
def stato_aggiornamento() -> dict:
    with _blocco:
        return json.loads(json.dumps(_aggiornamento))


def aggiorna_cataloghi(al_termine=None, satelliti: bool = False) -> bool:
    """Riscarica dalle fonti originali i cataloghi aggiornabili, oppure (satelliti=True) i dati
    dei satelliti. Falso se un aggiornamento e' gia' in corso."""
    with _blocco:
        if _aggiornamento["fase"] == "in_corso" or _protetti["fase"] == "in_corso":
            return False
        _aggiornamento.update(fase="in_corso", file=None, esiti={}, inizio=time.time(), fine=None,
                              tipo="satelliti" if satelliti else "cataloghi")

    def lavoro():
        cambiati = []
        for nome, voce in FILE_RICHIESTI.items():
            if not (voce.get("satelliti") if satelliti else voce.get("aggiornabile")):
                continue
            with _blocco:
                _aggiornamento["file"] = nome
            nuovo = _temporaneo(nome)
            try:
                impronta = _prepara_da_originale(nome, nuovo)
                _controlla(nome, nuovo)
                if percorso(nome).exists() and _sha256(nuovo) == _sha256(percorso(nome)):
                    esito = {"esito": "invariato"}
                else:
                    prima = _righe(percorso(nome)) if percorso(nome).exists() else 0
                    dopo = _righe(nuovo)
                    nuovo.replace(percorso(nome))
                    _registra_manifesto(nome, percorso(nome), "aggiornamento", impronta)
                    esito = {"esito": "aggiornato", "righe_prima": prima, "righe_dopo": dopo}
                    cambiati.append(nome)
            except Exception as e:
                esito = {"esito": "non_riuscito", "errore": str(e)[:300]}
            finally:
                nuovo.unlink(missing_ok=True)
            with _blocco:
                _aggiornamento["esiti"][nome] = esito
        _aggiorna(fase="pronto", file=None)
        if cambiati and al_termine:
            try:
                al_termine(cambiati)
            except Exception:
                pass
        with _blocco:
            _aggiornamento.update(fase="concluso", file=None, fine=time.time())

    threading.Thread(target=lavoro, daemon=True).start()
    return True


def fonti() -> list:
    """Per l'interfaccia: file in uso, origine, data, impronta, licenza e citazione."""
    m = manifesto()
    base = elenco_base()
    uscita = []
    for nome, voce in FILE_RICHIESTI.items():
        r = m.get(nome, {})
        uscita.append({
            "nome": nome, "descrizione": voce["descrizione"], "licenza": voce["licenza"],
            "citazione": voce["citazione"], "url": voce["url"],
            "origine": r.get("origine") or ("originale" if r else None), "data_dati": r.get("data_dati") or r.get("scaricato"),
            "sha256": r.get("sha256"), "byte": r.get("byte"),
            "incluso": nome in base.get("file", {}), "aggiornabile": bool(voce.get("aggiornabile")),
            "satelliti": bool(voce.get("satelliti")), "protetto": voce.get("protetto"),
        })
    return uscita


# ---------- dati protetti: riconoscimento, integrazione, scaricamento ----------
_protetti = {"fase": "fermo", "dato": None, "file": None, "esiti": {}, "non_riconosciuti": [], "errore": None}
_impronte = {}            # (percorso, byte, data di modifica) -> SHA-256, per non rileggere i file grandi
al_integrazione = None    # funzione chiamata con i file cambiati (la imposta protocollo.py)
PREFISSI_IGNORATI = (".", "~")
NOMI_IGNORATI = {"LEGGIMI.txt", "README.txt", "dichiarazioni.txt"}


def _impronta(p: Path) -> str:
    s = p.stat()
    chiave = (str(p), s.st_size, s.st_mtime_ns)
    if chiave not in _impronte:
        _impronte[chiave] = _sha256(p)
    return _impronte[chiave]


def _riconosci(p: Path):
    """(id del dato, voce dell'originale) se p e' un originale di un dato protetto, altrimenti None."""
    byte = p.stat().st_size
    for id_dato in DATI_PROTETTI:
        for o in _originali(id_dato):
            if o.get("sha256"):
                if byte == o["byte"] and _impronta(p) == o["sha256"]:
                    return id_dato, o
            elif o["formato"] == "vizier":
                # intestazione delle tabelle VizieR (asu-tsv): una riga «#Name: <tabella>»
                if byte < 100 << 20:
                    with open(p, encoding="latin-1", errors="replace") as f:
                        testa = f.read(20000)
                    if f"\n#Name: {o['tabella']}\n" in testa.replace("\r\n", "\n"):
                        return id_dato, o
            elif o["formato"] == "mamajek":
                if byte < 2 << 20:
                    with open(p, encoding="utf-8", errors="replace") as f:
                        testo = f.read()
                    if "#SpT" in testo and "Teff" in testo and "Bp-Rp" in testo:
                        try:
                            from . import cataloghi
                            if len(cataloghi.sequenza_mamajek(p)["bp_rp"][0]) >= 10:
                                return id_dato, o
                        except Exception:
                            pass
    return None


def _integra(id_dato: str, presenti: dict, impronta: str):
    """Converte gli originali presenti nei file del programma, con gli stessi controlli dei file scaricati."""
    d = DATI_PROTETTI[id_dato]
    if d["elabora"] == "mist":
        from . import mist
        archivio = next(iter(presenti.values()))
        passi = [("mist_feh0.npz", mist.converti), ("mist_massicce_feh0.npz", mist.converti_massicce)]
    elif d["elabora"] == "copia":
        originale = next(iter(presenti.values()))
        passi = [(d["file"][0], lambda _a, dest: shutil.copyfile(originale, dest))]
        archivio = None
    else:
        from . import nebulose
        grezzi = {o["chiave"]: presenti[o["nome"]] for o in _originali(id_dato)}
        passi = [("nebulose.npz", lambda _a, dest: nebulose.converti(grezzi, dest))]
        archivio = None
    for nome, converti in passi:
        with _blocco:
            _protetti["file"] = nome
        nuovo = _temporaneo(nome)
        nuovo.parent.mkdir(parents=True, exist_ok=True)
        try:
            converti(archivio, nuovo)
            _controlla(nome, nuovo)
            nuovo.replace(percorso(nome))
        finally:
            nuovo.unlink(missing_ok=True)
        _registra_manifesto(nome, percorso(nome), "protetto", impronta)


def integra_cartella() -> list:
    """Cerca nella cartella dei dati aggiuntivi gli originali dei dati protetti e integra quelli nuovi.
    Restituisce i file del programma cambiati."""
    trovati, ignoti = {}, []
    if CARTELLA_AGGIUNTIVI.is_dir():
        for p in sorted(CARTELLA_AGGIUNTIVI.rglob("*")):
            if not p.is_file() or p.name.startswith(PREFISSI_IGNORATI) or p.name in NOMI_IGNORATI \
                    or p.name.endswith(".part"):
                continue
            r = _riconosci(p)
            if r:
                trovati.setdefault(r[0], {})[r[1]["nome"]] = p
            else:
                ignoti.append(str(p.relative_to(CARTELLA_AGGIUNTIVI)))
    esiti, cambiati = {}, []
    m = manifesto()
    for id_dato, d in DATI_PROTETTI.items():
        presenti = trovati.get(id_dato)
        if not presenti:
            continue
        mancano = [o["nome"] for o in _originali(id_dato) if o["nome"] not in presenti]
        if mancano:
            esiti[id_dato] = {"esito": "incompleto", "mancano": mancano}
            continue
        # impronta dell'insieme degli originali: se e' quella dei file in uso non c'e' nulla da fare
        impronta = hashlib.sha256("".join(sorted(_impronta(p) for p in presenti.values())).encode()).hexdigest()
        if all(disponibile(f) and m.get(f, {}).get("sha256_sorgente") == impronta for f in d["file"]):
            esiti[id_dato] = {"esito": "installato"}
            continue
        with _blocco:
            _protetti["dato"] = id_dato
        try:
            _integra(id_dato, presenti, impronta)
            esiti[id_dato] = {"esito": "integrato"}
            cambiati += d["file"]
        except Exception as e:
            esiti[id_dato] = {"esito": "non_riuscito", "errore": str(e)[:300]}
    with _blocco:
        _protetti.update(fase="concluso", dato=None, file=None, esiti=esiti, non_riconosciuti=ignoti)
    if cambiati and al_integrazione:
        try:
            al_integrazione(cambiati)
        except Exception:
            pass
    return cambiati


def _annota_dichiarazione(id_dato: str):
    """Registra data e dato di ogni dichiarazione di autorizzazione, accanto agli originali."""
    CARTELLA_AGGIUNTIVI.mkdir(parents=True, exist_ok=True)
    riga = (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + f"  {id_dato}  "
            "dichiarazione di autorizzazione del titolare accettata / rights holder's authorisation declared\n")
    with open(CARTELLA_AGGIUNTIVI / "dichiarazioni.txt", "a", encoding="utf-8") as f:
        f.write(riga)


def _occupa() -> bool:
    """Un solo lavoro sui dati protetti alla volta, e non durante un aggiornamento dei cataloghi."""
    with _blocco:
        if _protetti["fase"] == "in_corso" or _aggiornamento["fase"] == "in_corso":
            return False
        _protetti.update(fase="in_corso", dato=None, file=None, errore=None)
        return True


def _avvia(lavoro) -> bool:
    if not _occupa():
        return False

    def esegui():
        _sottofondo.attivo = True      # l'avanzamento non tocca lo stato del programma
        try:
            lavoro()
        except Exception as e:
            with _blocco:
                _protetti.update(fase="concluso", dato=None, file=None, errore=str(e)[:300])
    threading.Thread(target=esegui, daemon=True).start()
    return True


def scarica_protetto(id_dato: str, dichiarazione: bool) -> bool:
    """Scarica dalla fonte gli originali di un dato protetto nella cartella dei dati aggiuntivi, poi li
    integra. Richiede la dichiarazione dell'utente di avere l'autorizzazione del titolare."""
    if id_dato not in DATI_PROTETTI:
        raise ValueError("dato_sconosciuto")
    if dichiarazione is not True:
        raise ValueError("dichiarazione_mancante")

    def lavoro():
        _annota_dichiarazione(id_dato)
        CARTELLA_AGGIUNTIVI.mkdir(parents=True, exist_ok=True)
        errori = []
        with _blocco:
            _protetti.update(dato=id_dato, errore=None)
        for o in _originali(id_dato):
            dest = CARTELLA_AGGIUNTIVI / o["nome"]
            if dest.exists() and (_riconosci(dest) or (None, None))[1] is o:
                continue                   # originale gia' presente
            parziale = dest.with_name(dest.name + ".part")
            with _blocco:
                _protetti["file"] = o["nome"]
            errore = None
            for url in o["url"]:
                try:
                    _scarica_url(url, parziale, nome=o["nome"])
                    if (_riconosci(parziale) or (None, None))[1] is not o:
                        raise IOError(f"{o['nome']}: il file scaricato non e' quello atteso")
                    parziale.replace(dest)
                    errore = None
                    break
                except Exception as e:     # si prova la fonte seguente
                    errore = e
                finally:
                    parziale.unlink(missing_ok=True)
            if errore:
                errori.append(str(errore)[:300])
        integra_cartella()
        if errori:
            with _blocco:
                _protetti["esiti"][id_dato] = {"esito": "non_riuscito", "errore": "; ".join(errori)[:300]}
    return _avvia(lavoro)


def cerca_protetti() -> bool:
    """Pulsante «Cerca nella cartella»: integra gli originali depositati dopo l'avvio."""
    return _avvia(integra_cartella)


def stato_protetti() -> dict:
    """Per la finestra Info: registro, stato di ogni dato, avanzamento e cartella."""
    with _blocco:
        st = json.loads(json.dumps(_protetti))
        st["avanzamento"] = {k: _stato.get("sottofondo", {}).get(k) for k in ("scaricati", "totale")}
    st["cartella"] = CARTELLA_AGGIUNTIVI.name
    m = manifesto()
    st["dati"] = [{
        "id": id_dato, "titolare": d["titolare"], "pagina": d["pagina"], "file": d["file"],
        "originali": [o["nome"] for o in _originali(id_dato)],
        "installato": all(disponibile(f) for f in d["file"]),
        "origine": m.get(d["file"][0], {}).get("origine"),
    } for id_dato, d in DATI_PROTETTI.items()]
    return st
