# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Servizio web: espone il protocollo del motore e serve l'interfaccia statica."""
import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.motore import dati, effemeridi, protocollo
from backend.motore.sessione import Sessione

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


@asynccontextmanager
async def ciclo_di_vita(_app):
    def pronto():
        effemeridi.carica()
        from backend.motore import cataloghi, galassia, gruppo_locale
        galassia.prepara_in_sottofondo()       # galpy si carica in circa 20 secondi, in un thread
        gruppo_locale.prepara_in_sottofondo()  # realizzazioni Monte Carlo, qualche minuto, in un thread
        try:
            cataloghi.vicinato()      # costruito subito: il primo utente non aspetta
        except Exception:
            pass                      # catalogo mancante: lo segnala la richiesta vicinato
        # calibrazione solare dell'evoluzione (con le formule SSE circa 9 secondi), in un thread
        import threading
        from backend.motore import evoluzione
        threading.Thread(target=evoluzione.massa_traccia_sole, daemon=True).start()
    dati.prepara(al_termine=pronto)
    yield


app = FastAPI(title="Planetarium", lifespan=ciclo_di_vita)
app.add_middleware(GZipMiddleware, minimum_size=100000)


@app.middleware("http")
async def ricontrolla_interfaccia(richiesta: Request, chiama):
    """File dell'interfaccia: il browser ne ricontrolla la versione a ogni apertura, cosi' dopo un
    aggiornamento non mescola script vecchi e nuovi (se il file non e' cambiato risponde 304)."""
    risposta = await chiama(richiesta)
    if not richiesta.url.path.startswith(("/api/", "/ws/")):
        risposta.headers["Cache-Control"] = "no-cache"
    return risposta


@app.post("/api/motore")
async def motore(richiesta: Request):
    try:
        msg = await richiesta.json()
    except Exception:
        return JSONResponse({"tipo": "errore", "codice": "json_non_valido"}, status_code=400)
    # in un thread: le verifiche lunghe e le esportazioni non fermano la simulazione dal vivo
    return JSONResponse(await asyncio.to_thread(protocollo.gestisci, msg))


@app.get("/api/stelle.bin")
async def stelle_binario():
    """Catalogo del vicinato in binario (docs/protocollo.md, messaggio vicinato)."""
    if not effemeridi.pronto():
        return JSONResponse({"tipo": "errore", "codice": "dati_non_pronti"}, status_code=503)
    from backend.motore import cataloghi
    v = await asyncio.to_thread(cataloghi.vicinato)
    return Response(await asyncio.to_thread(v.binario), media_type="application/octet-stream")


@app.get("/api/galassia.bin")
async def galassia_binario():
    """Campione del modello di massa stellare di McMillan17 (docs/protocollo.md, messaggio galassia)."""
    from backend.motore import galassia
    return Response(await asyncio.to_thread(galassia.campione_binario), media_type="application/octet-stream")


@app.get("/api/galassia_struttura.bin")
async def galassia_struttura():
    """Bracci (Reid et al. 2019) e barra (Wegg et al. 2015) per la vista da lontano."""
    from backend.motore import galassia
    return Response(await asyncio.to_thread(galassia.struttura_binario), media_type="application/octet-stream")


@app.get("/api/galassia_stelle_{livello}.bin")
async def galassia_stelle(livello: int):
    """Stelle Gaia DR3 di un livello di dettaglio, stesso formato di stelle.bin."""
    from backend.motore import dati as d, gaia_dr3
    if not d.disponibile("gaia_dr3_g12.npz") or not 0 <= livello < len(gaia_dr3.LIVELLI_G):
        return JSONResponse({"tipo": "errore", "codice": "gaia_dr3_non_disponibile"}, status_code=404)
    g = await asyncio.to_thread(gaia_dr3.galassia)
    return Response(await asyncio.to_thread(g.binario, livello), media_type="application/octet-stream")


@app.get("/api/piccoli_corpi.bin")
async def piccoli_corpi_binario(gruppi: str = ""):
    """Asteroidi e comete dei gruppi scelti, separati da virgole (docs/protocollo.md, messaggio piccoli_corpi)."""
    from backend.motore import piccoli_corpi
    if not piccoli_corpi.disponibile():
        return JSONResponse({"tipo": "errore", "codice": "piccoli_corpi_non_disponibili"}, status_code=404)
    try:
        dati_bin = await asyncio.to_thread(piccoli_corpi.binario, [g for g in gruppi.split(",") if g])
    except ValueError as e:
        return JSONResponse({"tipo": "errore", "codice": str(e)}, status_code=404)
    # numeri in virgola mobile: la compressione al volo costa secondi e risparmia poco
    return Response(dati_bin, media_type="application/octet-stream", headers={"Content-Encoding": "identity"})


@app.get("/api/gruppo_locale/{insieme}/{variante}.bin")
async def gruppo_locale_binario(insieme: str, variante: str):
    """Traiettorie delle realizzazioni del Gruppo Locale (docs/protocollo.md, messaggio gruppo_locale)."""
    from backend.motore import gruppo_locale
    try:
        dati_bin = await asyncio.to_thread(gruppo_locale.traiettorie_binario, insieme, variante)
    except ValueError as e:
        return JSONResponse({"tipo": "errore", "codice": str(e)}, status_code=404)
    return Response(dati_bin, media_type="application/octet-stream")


@app.websocket("/ws/simulazione")
async def flusso_simulazione(ws: WebSocket):
    """Simulazione dal vivo: comandi in ingresso, stati in uscita (docs/protocollo.md)."""
    await ws.accept()
    sessione = Sessione(ws.send_json)
    ciclo = asyncio.create_task(sessione.ciclo())
    try:
        while True:
            testo = await ws.receive_text()
            try:
                msg = json.loads(testo)
            except json.JSONDecodeError:
                await ws.send_json({"tipo": "errore", "codice": "json_non_valido"})
                continue
            if not effemeridi.pronto():
                await ws.send_json({"tipo": "errore", "codice": "dati_non_pronti"})
                continue
            await sessione.comando(msg)
    except WebSocketDisconnect:
        pass
    finally:
        ciclo.cancel()


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="interfaccia")
