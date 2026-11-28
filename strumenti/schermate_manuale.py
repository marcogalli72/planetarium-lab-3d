# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Rifà le schermate del manuale (docs/immagini, 1920 x 1080, interfaccia in inglese) dal programma
in funzione, pilotando Chrome senza finestra con il protocollo DevTools.

Uso:  python strumenti/schermate_manuale.py [indirizzo] [nome.jpg ...]   (predefinito http://localhost:1250, tutte)
Serve Google Chrome o Microsoft Edge e il pacchetto Python websocket-client. Ogni schermata parte
da una pagina appena caricata, poi esegue i clic dell'interfaccia elencati in SCHERMATE.
"""
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

PROGETTO = Path(__file__).resolve().parents[1]
DEST = PROGETTO / "docs" / "immagini"
PORTA_DEBUG = 9333
BROWSER = [Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
           Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")]

# funzioni comuni, eseguite nella pagina prima di ogni schermata
AIUTI = """
window.__att = (ms) => new Promise(r => setTimeout(r, ms));
window.__clic = (sel) => { const e = document.querySelector(sel); if (!e) throw new Error('manca ' + sel); e.click(); };
window.__bottone = (testo) => { const b = [...document.querySelectorAll('button')].find(x => x.offsetParent && x.textContent.trim() === testo);
  if (!b) throw new Error('manca il pulsante ' + testo); b.click(); };
window.__scegli = (sel, valore) => { const e = document.querySelector(sel); e.value = valore; e.dispatchEvent(new Event('change', { bubbles: true })); e.dispatchEvent(new Event('input', { bubbles: true })); };
window.__attendi = async (fn, max = 120000) => { const t0 = Date.now(); while (Date.now() - t0 < max) { try { if (fn()) return true; } catch (e) {} await __att(500); } throw new Error('attesa scaduta'); };
"""

# impostazioni dell'interfaccia prima del caricamento, come nelle figure del manuale: inglese,
# bracci della Galassia visibili, nebulose nascoste, corpi minori principali senza orbite
PRESET = {
    "planetarium.lingua": "en",
    "planetarium.nebulose": "nessuna",
    "planetarium.bracci": "1",
    "planetarium.piccoli": json.dumps({"gruppi": ["maggiori", "comete_principali"], "orbite": False}),
}
# variazioni per singola schermata
VARIAZIONI = {
    "09-nebulosa-stelle.jpg": {"planetarium.nebulose": "tutte"},
}
# fattore delle dimensioni per singola schermata (predefinito x 100)
SCALA = {"03-galassia.jpg": "1"}
# rotazione della telecamera dopo le azioni, in pixel di trascinamento (orizzontale, verticale)
TRASCINA = {"03-galassia.jpg": (300, -160)}

# nome del file, azioni (JavaScript asincrono), secondi di assestamento prima dello scatto
SCHERMATE = [
    ("01-sistema-solare.jpg", "", 4),
    ("02-saturno.jpg", "const e = [...document.querySelectorAll('.etichetta')].find(x => x.textContent.trim() === 'Saturn');"
     " if (!e) throw new Error('manca Saturn'); e.dispatchEvent(new MouseEvent('dblclick', {bubbles: true}));"
     " await __att(500); e.click(); await __att(1500);", 8),
    ("03-galassia.jpg", "__clic('#btn-galassia'); await __att(8000);"
     " const c = document.querySelector('#pannello .chiudi'); if (c) c.click();", 4),
    ("04-gruppo-locale.jpg", "__clic('#btn-gruppo'); await __attendi(() => /\\d+(\\.\\d+)?%/.test(document.getElementById('pannello').innerText));", 8),
    ("05-universo.jpg", "__clic('#btn-gruppo'); await __att(6000); __clic('#btn-universo');", 8),
    ("06-esperimenti.jpg", "__clic('#btn-lab');", 3),
    ("07-orizzonte-eventi.jpg", "__clic('#btn-lab'); await __att(800); __clic('#lab-orizzonte');"
     " await __attendi(() => document.getElementById('or-canvas'));", 40),
    ("08-stella-buco-nero.jpg", "__clic('#btn-lab'); await __att(800); __clic('#lab-collasso');"
     " await __attendi(() => document.getElementById('cl-play'));"
     " __clic('#cl-play'); await __att(2000);"
     " await __attendi(() => !/Pause/.test(document.getElementById('cl-play').textContent), 400000);", 4),
    ("09-nebulosa-stelle.jpg", "__clic('#btn-lab'); await __att(800); __clic('#lab-formazione');"
     " await __attendi(() => document.getElementById('fo-play'));"
     # il tempo avanza a salti crescenti: si controlla a ogni fotogramma e si ferma oltre i 90 milioni di anni
     " const p = document.getElementById('fo-play'); p.click();"
     " await new Promise(fine => { const passo = () => { const t = document.getElementById('formazione-contenuto').innerText;"
     " const m = /Time\\s+([\\d.,]+) (million|billion) years/.exec(t);"
     " if (m && (m[2] === 'billion' || parseFloat(m[1].replace(/,/g, '')) >= 90)) { if (/Pause/.test(p.textContent)) p.click(); fine(); }"
     " else requestAnimationFrame(passo); }; passo(); });", 3),
    ("10-info.jpg", "__clic('#btn-info');", 4),
]


class Cdp:
    def __init__(self, url_ws):
        self.ws = websocket.create_connection(url_ws, timeout=600, suppress_origin=True)
        self.n = 0

    def __call__(self, metodo, **parametri):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": metodo, "params": parametri}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(f"{metodo}: {m['error']}")
                return m.get("result", {})

    def js(self, codice):
        r = self("Runtime.evaluate", expression=f"(async () => {{ {codice} }})()", awaitPromise=True,
                 returnByValue=True)
        if r.get("exceptionDetails"):
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))
        return r.get("result", {}).get("value")


def trascina(cdp, dx, dy, x=900, y=540, passi=30):
    """Trascina con il tasto sinistro sulla scena: i controlli orbitali ruotano la telecamera."""
    cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
    cdp("Input.dispatchMouseEvent", type="mousePressed", x=x, y=y, button="left", clickCount=1)
    for i in range(1, passi + 1):
        cdp("Input.dispatchMouseEvent", type="mouseMoved", x=x + dx * i / passi, y=y + dy * i / passi,
            button="left", buttons=1)
        time.sleep(0.02)
    cdp("Input.dispatchMouseEvent", type="mouseReleased", x=x + dx, y=y + dy, button="left", clickCount=1)


def main():
    argomenti = [a for a in sys.argv[1:] if not a.endswith(".jpg")]
    scelte = [a for a in sys.argv[1:] if a.endswith(".jpg")]
    indirizzo = argomenti[0] if argomenti else "http://localhost:1250"
    eseguibile = next((b for b in BROWSER if b.exists()), None)
    if not eseguibile:
        sys.exit("Chrome o Edge non trovati")
    profilo = Path(tempfile.mkdtemp(prefix="pl3d_schermate_"))
    proc = subprocess.Popen([str(eseguibile), "--headless=new", f"--remote-debugging-port={PORTA_DEBUG}",
                             f"--user-data-dir={profilo}", "--window-size=1920,1080", "--hide-scrollbars",
                             "--force-device-scale-factor=1", "--lang=en-US", "--no-first-run", "about:blank"])
    try:
        for _ in range(60):
            try:
                schede = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORTA_DEBUG}/json").read())
                pagina = next(s for s in schede if s["type"] == "page")
                break
            except Exception:
                time.sleep(0.5)
        cdp = Cdp(pagina["webSocketDebuggerUrl"])
        cdp("Page.enable")
        cdp("Emulation.setDeviceMetricsOverride", width=1920, height=1080, deviceScaleFactor=1, mobile=False)
        DEST.mkdir(parents=True, exist_ok=True)
        for nome, azioni, assestamento in SCHERMATE:
            if scelte and nome not in scelte:
                continue
            # prima visita per avere l'origine giusta, poi impostazioni e ricaricamento
            cdp("Page.navigate", url=indirizzo)
            time.sleep(2)
            valori = {**PRESET, **VARIAZIONI.get(nome, {})}
            cdp.js("localStorage.clear(); " + " ".join(
                f"localStorage.setItem({json.dumps(k)}, {json.dumps(v)});" for k, v in valori.items()))
            cdp("Page.navigate", url=indirizzo)
            time.sleep(3)
            cdp.js(AIUTI)
            # dimensioni dei corpi: x 100 salvo diversa indicazione
            cdp.js("await __attendi(() => document.querySelector('#btn-sistema')); "
                   f"await __att(800); __scegli('#scala', {json.dumps(SCALA.get(nome, '100'))});")
            time.sleep(8)
            cdp.js(AIUTI)
            if azioni:
                cdp.js(azioni)
            if nome in TRASCINA:
                trascina(cdp, *TRASCINA[nome])
            time.sleep(assestamento)
            dati = cdp("Page.captureScreenshot", format="jpeg", quality=88)["data"]
            (DEST / nome).write_bytes(base64.b64decode(dati))
            print("ok", nome, flush=True)
    finally:
        proc.terminate()
        time.sleep(1)
        shutil.rmtree(profilo, ignore_errors=True)


if __name__ == "__main__":
    main()
