# Copia dei dati su Zenodo

La copia di riferimento dei dati (cartella `dati_base`) entra nell'immagine Docker. Chi costruisce il programma dai sorgenti di GitHub non la trova nel repository, dove restano solo `elenco.json` e `LICENZE_DATI.md`: la prende da Zenodo, controllata con le impronte SHA-256 dell'elenco.

## Preparare i file

Dalla cartella del progetto, in PowerShell, con i dati già scaricati in `dati/`:

```
docker run --rm -e PLANETARIUM_DATI=/app/dati -v "${PWD}:/app" -w /app planetarium-pro:0.1 python strumenti/prepara_dati_base.py
```

Lo script copia in `dati_base/` i file ridistribuibili e riscrive `elenco.json` e `LICENZE_DATI.md`.

## Pubblicare il record

1. Su zenodo.org, «New upload», con il proprio account.
2. File: `de440s.bsp`, i cinque `satelliti_*.bsp`, `gcns.npz`, `gaia_dr3_g12.npz`, `hyg.npz`, `esopianeti.csv`, `nebulose_aperte.npz`, `piccoli_corpi.npz`, `elenco.json`, `LICENZE_DATI.md` dalla cartella `dati_base`.
3. Tipo di risorsa: Dataset. Titolo: «Planetarium: reference data copy». Autori: chi pubblica il record, con i creatori dei dati citati nella descrizione.
4. Licenze: una per ciascun insieme di dati, come in `LICENZE_DATI.md`: CC BY-NC 3.0 IGO per `gcns.npz` e `gaia_dr3_g12.npz` (Gaia, ESA), CC BY-SA 4.0 per `hyg.npz`; CC BY-SA 4.0 (OpenNGC) e CC BY 4.0 (Ranasinghe e Leahy) per `nebulose_aperte.npz`; per `de440s.bsp`, `satelliti_*.bsp`, `esopianeti.csv` e `piccoli_corpi.npz` le fonti non indicano una licenza: nella descrizione vanno la fonte e la citazione richiesta.
5. Descrizione: il testo di `LICENZE_DATI.md`, con l'indicazione che i file sono copie non modificate (o ridotte al formato compatto del Planetarium) dei dati delle fonti originali, ottenute con le richieste riportate in `elenco.json`.
6. Pubblicato il record, il suo numero (l'ultima parte dell'indirizzo `zenodo.org/records/NUMERO`) va nel campo `"zenodo"` di `dati_base/elenco.json`. Da quel momento il programma usa Zenodo quando manca la copia inclusa.

Ogni nuova copia di riferimento (dopo un aggiornamento dei cataloghi, o con Gaia DR4) si pubblica come nuova versione dello stesso record.

## File non inclusi

Le tracce MIST (© MIST, all rights reserved), la sequenza di Mamajek (nessuna licenza indicata) e i cataloghi delle nebulose di VizieR (`nebulose.npz`, nessuna licenza aperta) sono dati protetti: non entrano nel record e si installano dalla finestra Info o dalla cartella `dati_aggiuntivi`. Per includerle serve il permesso degli autori.
