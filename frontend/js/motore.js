// Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
// Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
// Unico punto di contatto fra interfaccia e motore (docs/protocollo.md).
// Oggi il motore e' il servizio Python in Docker; nella versione web sara' WebAssembly
// nel browser, con gli stessi messaggi: cambiera' solo questo file.

export class ErroreMotore extends Error {
  constructor(codice) {
    super(codice);
    this.codice = codice;
  }
}

export async function richiesta(tipo, dati = {}) {
  let risposta;
  try {
    risposta = await fetch('/api/motore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ tipo, ...dati }),
    });
  } catch {
    throw new ErroreMotore('motore_irraggiungibile');
  }
  const msg = await risposta.json();
  if (msg.tipo === 'errore') throw new ErroreMotore(msg.codice);
  return msg;
}

// Simulazione dal vivo: canale WebSocket. Comandi {tipo:'simula', azione, ...};
// in arrivo: simulazione_preparazione, simulazione_pronta, stato_simulazione, errore.
export class FlussoSimulazione {
  constructor(alMessaggio, alCambioConnessione = () => {}) {
    this.alMessaggio = alMessaggio;
    this.alCambioConnessione = alCambioConnessione;
    this.coda = [];
    this._connetti();
  }

  _connetti() {
    const protocollo = location.protocol === 'https:' ? 'wss' : 'ws';
    this.ws = new WebSocket(`${protocollo}://${location.host}/ws/simulazione`);
    this.ws.onopen = () => {
      this.alCambioConnessione(true);
      for (const m of this.coda) this.ws.send(m);
      this.coda = [];
    };
    this.ws.onmessage = (e) => this.alMessaggio(JSON.parse(e.data));
    this.ws.onclose = () => {
      this.alCambioConnessione(false);
      setTimeout(() => this._connetti(), 2000);
    };
  }

  invia(azione, dati = {}) {
    const m = JSON.stringify({ tipo: 'simula', azione, ...dati });
    if (this.ws.readyState === WebSocket.OPEN) this.ws.send(m); else this.coda.push(m);
  }
}
