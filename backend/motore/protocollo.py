# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Protocollo del motore: un messaggio JSON in ingresso, uno in uscita.

E' l'unico punto di contatto fra interfaccia e motore (docs/protocollo.md). La futura
versione web implementera' gli stessi messaggi in WebAssembly.
"""
from . import corpi, dati, effemeridi

VERSIONE_PROTOCOLLO = 1


def _info(_msg):
    st = dati.stato()
    risposta = {"versione_protocollo": VERSIONE_PROTOCOLLO, "dati": st, "pronto": effemeridi.pronto(),
                "modello_evoluzione": "mist" if dati.disponibile("mist_feh0.npz") else "sse",
                "temperatura_colore": "mamajek" if dati.disponibile("mamajek.txt") else "relazioni"}
    if effemeridi.pronto():
        a, b = effemeridi.intervallo()
        risposta["intervallo"] = {
            "jd_tdb_inizio": a, "jd_tdb_fine": b,
            "utc_inizio": effemeridi.jd_a_iso(a), "utc_fine": effemeridi.jd_a_iso(b),
        }
    return risposta


def _corpi(_msg):
    return {"corpi": corpi.catalogo()}


def _stato(msg):
    return effemeridi.stato(msg.get("data_utc"))


def _orbite(msg):
    return effemeridi.orbite(msg.get("data_utc"), int(msg.get("punti", 360)))


def _verifica(msg):
    from backend.verifiche.controlli import VERIFICHE
    nome = msg.get("nome")
    if nome not in VERIFICHE:
        raise ValueError("verifica_sconosciuta")
    return VERIFICHE[nome]()


COLONNE_STELLE = ["x_pc", "y_pc", "z_pc", "magnitudine_assoluta", "teff_k", "vx_pc_anno", "vy_pc_anno", "vz_pc_anno"]


def _vicinato(_msg):
    from . import cataloghi, esopianeti, evoluzione, galassia
    v = cataloghi.vicinato()
    # tabella del colore del corpo nero (stessa funzione del Sole in evoluzione), scala logaritmica
    temperature = [round(1500 * (40000 / 1500) ** (k / 63)) for k in range(64)]
    return {
        "colori": [[t, evoluzione.colore_corpo_nero(t)] for t in temperature],
        "n": v.n, "n_gaia": v.n_gaia, "n_hyg": v.n_hyg, "n_archivio": len(v.extra), "n_abbinate": v.n_abbinate,
        "binario": "/api/stelle.bin", "colonne_binario": COLONNE_STELLE,
        "sistema": "eclittica J2000, origine nel Sole, parsec; velocita' in parsec all'anno",
        "jd_epoca": galassia.JD_EPOCA,
        "nomi": [[i, n] for i, n in sorted(v.nomi.items())],
        "sistemi": [[s["indice"], nome, len(s["pianeti"])] for nome, s in esopianeti.sistemi().items()
                    if s.get("indice") is not None],
    }


def _stella(msg):
    from . import cataloghi, esopianeti
    v = cataloghi.vicinato()
    try:
        i = int(msg.get("indice"))
    except (TypeError, ValueError):
        raise ValueError("stella_sconosciuta")
    scheda = v.scheda(i)
    nome = getattr(v, "sistemi_di", {}).get(i)
    if nome:
        s = esopianeti.sistemi()[nome]
        scheda["sistema"] = {"nome": nome, "stella": s["stella"], "pianeti": s["pianeti"]}
    return scheda


def _galassia(msg):
    """Modello della Galassia per il fattore dell'alone richiesto, limite del moto, livelli Gaia."""
    from . import gaia_dr3, galassia
    f = galassia.fattore_valido(msg.get("fattore_alone", 1.0))
    risposta = galassia.descrizione(f)
    risposta["limite_moto"] = galassia.limite_moto(f)
    risposta["limite_moto_in_calcolo"] = risposta["limite_moto"] is None
    risposta["gaia_dr3"] = None
    if dati.disponibile("gaia_dr3_g12.npz"):
        g = gaia_dr3.galassia()
        risposta["gaia_dr3"] = {"n": g.n, "livelli": g.livelli(), "colonne_binario": COLONNE_STELLE,
                                "filtro": gaia_dr3.FILTRO, "parallasse_massima_mas": gaia_dr3.PARALLASSE_GCNS_MAS}
    return risposta


def _stella_gaia(msg):
    from . import gaia_dr3
    if not dati.disponibile("gaia_dr3_g12.npz"):
        raise ValueError("gaia_dr3_non_disponibile")
    try:
        i = int(msg.get("indice"))
    except (TypeError, ValueError):
        raise ValueError("stella_sconosciuta")
    return gaia_dr3.galassia().scheda(i)


def _gruppo_locale(msg):
    """Gruppo Locale: osservazioni, probabilita' di fusione, traiettorie (se gia' calcolate)."""
    from . import gruppo_locale
    return gruppo_locale.descrizione(msg.get("insieme", "mw_m31_m33_lmc"), msg.get("variante", "gaia_dr3"))


def _cosmologia(msg):
    from . import cosmologia
    return cosmologia.descrizione(msg.get("modello", "planck18"))


def _piccoli_corpi(msg):
    """Asteroidi e comete: gruppi e fonte; con "indice" la scheda di un corpo, con "cerca" i nomi."""
    from . import piccoli_corpi
    if not piccoli_corpi.disponibile():
        return {"disponibile": False, "stato": dati.stato().get("mancanti", {}).get("piccoli_corpi.npz", "mancante")}
    if "indice" in msg:
        return {"disponibile": True, "corpo": piccoli_corpi.scheda(int(msg["indice"]))}
    if "cerca" in msg:
        return {"disponibile": True, "risultati": piccoli_corpi.cerca(str(msg["cerca"]))}
    return {"disponibile": True, **piccoli_corpi.descrizione()}


def _kirkwood(_msg):
    """Lacune di Kirkwood: istogramma dei semiassi e risonanze con Giove (misura)."""
    from . import piccoli_corpi
    if not piccoli_corpi.disponibile():
        raise ValueError("piccoli_corpi_non_disponibili")
    return piccoli_corpi.kirkwood()


def _apophis(msg):
    """Passaggio di Apophis vicino alla Terra nel 2029, con una spinta facoltativa in mm/s."""
    from . import incontri, piccoli_corpi
    d = incontri.incontro(msg.get("spinta_mm_s", 0.0))
    # indice nel catalogo di asteroidi e comete, per collegare l'esperimento al corpo
    d["indice"] = None
    if piccoli_corpi.disponibile():
        trovati = piccoli_corpi.cerca(str(incontri.APOPHIS["indice_numero"]))
        d["indice"] = trovati[0]["indice"] if trovati else None
    return d


def _gliese710(_msg):
    """Gliese 710 nella nube di Oort: incontro e comete (la prima volta il calcolo dura minuti)."""
    from . import passaggio_stellare
    return passaggio_stellare.descrizione()


def _pianeta_nove(_msg):
    """Pianeta Nove: allineamento delle orbite dei transnettuniani lontani e orbita ipotetica."""
    from . import pianeta_nove, piccoli_corpi
    if not piccoli_corpi.disponibile():
        raise ValueError("piccoli_corpi_non_disponibili")
    return pianeta_nove.misura()


def _buchi_neri(_msg):
    """Buchi neri misurati: posizioni, masse, distanze e fonti."""
    from . import buchi_neri
    return buchi_neri.elenco()


def _collasso(msg):
    """Dalla stella al buco nero: traccia MIST di una stella massiccia e residuo (Fryer 2012)."""
    from . import collasso
    return collasso.descrizione(msg)


def _formazione(msg):
    """Dalla nebulosa alle stelle: nube, stelle campionate, tracce MIST ed esiti."""
    from . import formazione
    return formazione.descrizione(msg)


def _orizzonte(_msg):
    """L'orizzonte degli eventi: ombre EHT, stelle di sfondo e tabella dei colori per lo shader."""
    from . import orizzonte
    return orizzonte.descrizione()


def _nebulose(_msg):
    """Nebulose da cataloghi pubblicati: posizioni o direzioni, dimensioni, distanze e fonti."""
    from . import nebulose
    return nebulose.elenco()


def _fonti(_msg):
    return {"fonti": dati.fonti(), "aggiornamento": dati.stato_aggiornamento(),
            "zenodo": dati.elenco_base().get("zenodo")}


def _dopo_aggiornamento(cambiati):
    from . import cataloghi, gaia_dr3, piccoli_corpi, satelliti
    satelliti.azzera()
    cataloghi.azzera()
    gaia_dr3.azzera()
    piccoli_corpi.azzera()
    from . import nebulose
    nebulose.azzera()
    # la verifica di TRAPPIST-1 dipende dal catalogo degli esopianeti: si ricalcola
    if "esopianeti.csv" in cambiati:
        (dati.CARTELLA_DATI / "verifiche" / "trappist1_periodi.json").unlink(missing_ok=True)
    cataloghi.vicinato()


def _dopo_integrazione(cambiati):
    """Dati protetti appena installati: si rileggono le tracce MIST e i cataloghi che li usano."""
    from . import collasso, evoluzione, formazione
    evoluzione.azzera()
    collasso.azzera()
    formazione._cache.clear()
    _dopo_aggiornamento(cambiati)


dati.al_integrazione = _dopo_integrazione


def _protetti(_msg):
    return {"protetti": dati.stato_protetti()}


def _scarica_protetto(msg):
    """Scarica dalla fonte un dato protetto, dopo la dichiarazione di autorizzazione dell'utente."""
    avviato = dati.scarica_protetto(str(msg.get("id")), msg.get("dichiarazione"))
    return {"avviato": avviato, "protetti": dati.stato_protetti()}


def _cerca_protetti(_msg):
    return {"avviato": dati.cerca_protetti(), "protetti": dati.stato_protetti()}


def _aggiorna_cataloghi(_msg):
    avviato = dati.aggiorna_cataloghi(al_termine=_dopo_aggiornamento)
    return {"avviato": avviato, "aggiornamento": dati.stato_aggiornamento()}


def _scarica_satelliti(_msg):
    """Riscarica dal JPL gli estratti delle effemeridi dei satelliti (scelta dell'utente)."""
    avviato = dati.aggiorna_cataloghi(al_termine=_dopo_aggiornamento, satelliti=True)
    return {"avviato": avviato, "aggiornamento": dati.stato_aggiornamento()}


def _esporta_python(msg):
    from . import esporta
    scenario = msg.get("scenario") or {}
    nb = esporta.notebook(scenario, msg.get("lingua", "it"))
    return {"nome_file": "planetarium_scenario.ipynb", "notebook": nb}


GESTORI = {
    "info": (_info, False),
    "corpi": (_corpi, False),
    "stato": (_stato, True),
    "orbite": (_orbite, True),
    "verifica": (_verifica, True),
    "esporta_python": (_esporta_python, True),
    "vicinato": (_vicinato, True),
    "stella": (_stella, True),
    "galassia": (_galassia, True),
    "stella_gaia": (_stella_gaia, True),
    "gruppo_locale": (_gruppo_locale, True),
    "cosmologia": (_cosmologia, True),
    "piccoli_corpi": (_piccoli_corpi, False),
    "kirkwood": (_kirkwood, False),
    "apophis": (_apophis, True),
    "gliese710": (_gliese710, False),
    "pianeta_nove": (_pianeta_nove, False),
    "buchi_neri": (_buchi_neri, False),
    "collasso": (_collasso, False),
    "orizzonte": (_orizzonte, False),
    "formazione": (_formazione, False),
    "nebulose": (_nebulose, False),
    "fonti": (_fonti, False),
    "aggiorna_cataloghi": (_aggiorna_cataloghi, True),
    "scarica_satelliti": (_scarica_satelliti, True),
    "protetti": (_protetti, False),
    "scarica_protetto": (_scarica_protetto, True),
    "cerca_protetti": (_cerca_protetti, True),
}


def gestisci(msg: dict) -> dict:
    tipo = msg.get("tipo")
    if tipo not in GESTORI:
        return {"tipo": "errore", "codice": "tipo_sconosciuto"}
    funzione, richiede_dati = GESTORI[tipo]
    if richiede_dati and not effemeridi.pronto():
        return {"tipo": "errore", "codice": "dati_non_pronti"}
    try:
        risposta = funzione(msg)
    except ValueError as e:
        return {"tipo": "errore", "codice": str(e)}
    risposta["tipo"] = tipo
    return risposta
