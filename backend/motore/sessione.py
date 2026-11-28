# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Sessione di simulazione dal vivo: un'istanza per ogni finestra collegata.

Il ciclo invia circa 30 stati al secondo. A ogni fotogramma il tempo simulato avanza di
(velocita' richiesta x tempo reale trascorso), ma un singolo passo di calcolo non supera
circa 60 ms: se il calcolo non regge la velocita' richiesta, la simulazione rallenta e
la velocita' effettiva viene comunicata all'interfaccia. Non si saltano mai passi.

Da 1000 anni al secondo in su la sessione passa al regime secolare (evoluzione.py): il
Sole segue la sua traccia evolutiva e le orbite cambiano con la sua massa e le sue maree.
Tornando sotto quella velocita' riparte l'integrazione a N corpi dagli stati raggiunti.
"""
import asyncio
import time

from . import dati, effemeridi, esopianeti, evoluzione, fisica
from .simulazione import Simulazione

FOTOGRAMMA_S = 1 / 30
TEMPO_REALE_MAX_S = 0.1   # oltre questo intervallo reale fra fotogrammi non si recupera
BUDGET_CALCOLO_S = 0.06
SOGLIA_SECOLARE_G = 1000 * 365.25     # giorni simulati al secondo


def stella_valida(dati: dict | None) -> float:
    m = float((dati or {}).get("massa_iniziale", 1.0))
    from . import evoluzione
    g = evoluzione.griglia()        # estremi del modello in uso (MIST 0,1-300; SSE 0,1-150)
    if not float(g.masse[0]) <= m <= float(g.masse[-1]):
        raise ValueError("stella_non_valida")
    return m


class Sessione:
    def __init__(self, invia):
        self.invia = invia               # coroutine: invia(dict)
        self.sim = None                  # Simulazione oppure evoluzione.RegimeSecolare
        self.riferimento = None          # stessa partenza, fisica predefinita, senza modifiche
        self.stella = None
        self.stella_rif = None
        self.velocita = 1.0              # giorni simulati per secondo reale
        self.in_pausa = True
        self.passo_max = 1.0             # giorni per singola chiamata di calcolo (adattivo)
        self.blocco = asyncio.Lock()
        self.ultimo = time.perf_counter()
        self.storico = []                # (tempo reale, giorni simulati) per la velocita' effettiva

    async def comando(self, msg: dict):
        azione = msg.get("azione")
        if azione == "avvia":
            await self._avvia(msg)
        elif azione == "velocita":
            self.velocita = float(msg.get("giorni_al_secondo", 1.0))
        elif azione == "pausa":
            self.in_pausa = True
            await self._invia_stato()
        elif azione == "riprendi":
            if self.sim:
                self.in_pausa = False
                self.ultimo = time.perf_counter()
        elif azione == "ferma":
            self.sim = None
            self.riferimento = None
            self.in_pausa = True
        else:
            await self.invia({"tipo": "errore", "codice": "azione_sconosciuta"})

    async def _avvia(self, msg):
        await self.invia({"tipo": "simulazione_preparazione", "con_satelliti": bool(msg.get("satelliti"))})
        try:
            jd = effemeridi.tempo(msg.get("data_utc")).tdb
            inizio, fine = effemeridi.intervallo()
            if not inizio <= jd <= fine:
                raise ValueError("data_fuori_intervallo")
            if msg.get("sistema_esterno"):
                from . import cataloghi
                v = await asyncio.to_thread(cataloghi.vicinato)
                sim = await asyncio.to_thread(esopianeti.SimulazioneSistema, str(msg["sistema_esterno"]), jd, v)
                async with self.blocco:
                    self.sim, self.riferimento, self.stella, self.stella_rif = sim, None, None, None
                    self.passo_max = 1.0
                    self.storico.clear()
                    self.in_pausa = not msg.get("riprendi", True)
                    self.ultimo = time.perf_counter()
                await self.invia({"tipo": "simulazione_pronta", "n_corpi": len(sim.ids), "corpi": sim.ids,
                                  "catalogo": sim.catalogo(), "sistema_esterno": sim.nome})
                await self._invia_stato()
                return
            satelliti = bool(msg.get("satelliti"))
            effetti, modifiche = msg.get("effetti"), msg.get("modifiche")
            massa_stella = stella_valida(msg.get("stella"))
            # tracce MIST se installate, altrimenti formule SSE: l'evoluzione c'e' sempre
            stella = await asyncio.to_thread(evoluzione.Stella, massa_stella)
            stella_rif = stella if stella.predefinita else await asyncio.to_thread(evoluzione.Stella, 1.0)
            sim = await asyncio.to_thread(Simulazione, jd, satelliti, effetti, modifiche, stella)
            rif = None
            # riferimento: stessa partenza, fisica completa predefinita, nessuna modifica
            diverso = sim.modifiche or sim.effetti != fisica.effetti_validi(None, satelliti) or (stella and not stella.predefinita)
            if msg.get("confronto") and diverso:
                rif = await asyncio.to_thread(Simulazione, jd, satelliti, None, None)
        except ValueError as e:
            await self.invia({"tipo": "errore", "codice": str(e)})
            return
        except Exception as e:  # tipicamente: file dei satelliti illeggibile
            await self.invia({"tipo": "errore", "codice": "satelliti_non_disponibili", "dettaglio": str(e)})
            return
        async with self.blocco:
            self.sim, self.riferimento = sim, rif
            self.stella, self.stella_rif = stella, stella_rif
            self.passo_max = 1.0
            self.storico.clear()
            self.in_pausa = not msg.get("riprendi", True)
            self.ultimo = time.perf_counter()
        await self.invia({"tipo": "simulazione_pronta", "n_corpi": len(sim.ids), "corpi": sim.ids})
        await self._invia_stato()

    # ---------- passaggio fra i due regimi ----------
    @staticmethod
    def _converti(s, stella, secolare: bool):
        if s is None or isinstance(s, evoluzione.RegimeSecolare) == secolare:
            return s
        if secolare:
            return evoluzione.RegimeSecolare(s.stati_correnti(), s.jd_tdb, stella, s.con_satelliti,
                                             s.effetti, s.modifiche, s.eventi)
        return Simulazione(s.jd_tdb, s.con_satelliti, s.effetti, s.modifiche,
                           stati=s.stati_correnti(), eventi=s.eventi)

    async def _regime(self, secolare: bool):
        self.sim = await asyncio.to_thread(self._converti, self.sim, self.stella, secolare)
        self.riferimento = await asyncio.to_thread(self._converti, self.riferimento, self.stella_rif, secolare)

    # ---------- uscita ----------
    async def _invia_stato(self):
        if not self.sim:
            return
        stato = self.sim.stato()
        stato["tipo"] = "stato_simulazione"
        stato["in_pausa"] = self.in_pausa
        stato["velocita_richiesta"] = self.velocita
        stato["velocita_effettiva"] = self._velocita_effettiva()
        if self.stella is not None:
            stato["stella"] = self.stella.descrizione(self.stella.eta_da_jd(self.sim.jd_tdb))
            stato["stella"]["raggio_km"] = next((c["raggio_km"] for c in stato["corpi"] if c["id"] == "sole"), None)
        if self.riferimento is not None:
            rif = self.riferimento.stato()
            stato["riferimento"] = [{"id": c["id"], "pos_km": c["pos_km"], "orbita": c.get("orbita")}
                                    for c in rif["corpi"]]
        await self.invia(stato)

    def _velocita_effettiva(self):
        if self.in_pausa or len(self.storico) < 2:
            return 0.0
        (t0, g0), (t1, g1) = self.storico[0], self.storico[-1]
        return (g1 - g0) / (t1 - t0) if t1 > t0 else 0.0

    async def ciclo(self):
        while True:
            await asyncio.sleep(FOTOGRAMMA_S)
            if not self.sim or self.in_pausa:
                self.ultimo = time.perf_counter()
                continue
            adesso = time.perf_counter()
            reale = min(adesso - self.ultimo, TEMPO_REALE_MAX_S)
            self.ultimo = adesso
            giorni = self.velocita * reale
            # il regime secolare riguarda il Sole: un sistema esterno resta a N corpi
            secolare = abs(self.velocita) >= SOGLIA_SECOLARE_G and self.stella is not None
            async with self.blocco:
                try:
                    await self._regime(secolare)
                except ValueError as e:
                    self.in_pausa = True
                    await self.invia({"tipo": "errore", "codice": str(e)})
                    continue
                if not secolare:
                    giorni = max(-self.passo_max, min(self.passo_max, giorni))
                sim, rif = self.sim, self.riferimento
                durata = await asyncio.to_thread(sim.avanza, giorni)
                if rif is not None:
                    durata += await asyncio.to_thread(rif.avanza, giorni)
                if getattr(sim, "al_limite", None):
                    self.in_pausa = True     # inizio o fine della traccia evolutiva della stella
            # adatta il passo massimo perche' un calcolo resti entro il budget
            if not secolare:
                if durata > BUDGET_CALCOLO_S:
                    self.passo_max *= 0.6
                elif durata < BUDGET_CALCOLO_S / 3:
                    self.passo_max = min(self.passo_max * 1.5, 1e7)
            self.storico.append((time.perf_counter(), sim.jd_tdb))
            self.storico = self.storico[-30:]
            await self._invia_stato()
