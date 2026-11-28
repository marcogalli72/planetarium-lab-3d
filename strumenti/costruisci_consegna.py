# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Costruisce la consegna Docker della versione distribuibile: l'immagine planetarium-pro:<versione>,
salvata in un archivio, e la cartella «Planetarium Lab 3D» con i file di avvio, le istruzioni e le
licenze, compressa in costruzione/immagine_pro/planetarium-pro-<versione>.zip (da pubblicare nella
sezione Releases di GitHub).

Uso, dalla cartella del progetto:  python strumenti/costruisci_consegna.py

L'immagine contiene soltanto la copia di riferimento ridistribuibile (cartella dati_base): lo script
si ferma se vi trova un dato protetto o un file non elencato in dati_base/elenco.json.
"""
import gzip
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

PROGETTO = Path(__file__).resolve().parents[1]
CONSEGNA = PROGETTO / "consegna"
USCITA = PROGETTO / "costruzione" / "immagine_pro"
PROTETTI = {"mist_feh0.npz", "mist_massicce_feh0.npz", "mamajek.txt", "nebulose.npz"}
NON_DATI = {"elenco.json", "LICENZE_DATI.md"}


def crlf(sorgente: Path, dest: Path):
    """I .bat vanno in CRLF e ASCII, altrimenti cmd legge male le righe."""
    testo = sorgente.read_bytes().decode("ascii").replace("\r\n", "\n")
    dest.write_bytes(testo.replace("\n", "\r\n").encode("ascii"))


def controlla_dati_base():
    elenco = json.loads((PROGETTO / "dati_base" / "elenco.json").read_text(encoding="utf-8"))["file"]
    presenti = {p.name for p in (PROGETTO / "dati_base").iterdir() if p.is_file()} - NON_DATI
    if presenti & PROTETTI:
        sys.exit(f"Dati protetti in dati_base: {sorted(presenti & PROTETTI)}")
    if presenti != set(elenco):
        sys.exit(f"dati_base diversa da elenco.json: {sorted(presenti ^ set(elenco))}")


def main():
    versione = re.search(r"VERSIONE = '([^']+)'",
                         (PROGETTO / "frontend" / "js" / "info.js").read_text(encoding="utf-8")).group(1)
    immagine = f"planetarium-pro:{versione}"
    archivio = f"planetarium-pro-{versione}.tar.gz"
    controlla_dati_base()

    # 1. immagine, dal Dockerfile del progetto
    subprocess.run(["docker", "build", "--pull", "-t", immagine, str(PROGETTO)], check=True)

    # 2. cartella da consegnare
    cartella = USCITA / "Planetarium Lab 3D"
    shutil.rmtree(cartella, ignore_errors=True)
    cartella.mkdir(parents=True)
    print("Salvataggio dell'immagine in", cartella / archivio, flush=True)
    with subprocess.Popen(["docker", "save", immagine], stdout=subprocess.PIPE) as p, \
            gzip.open(cartella / archivio, "wb", compresslevel=6) as f:
        shutil.copyfileobj(p.stdout, f, 1 << 20)
    if p.returncode:
        sys.exit("docker save non riuscito")
    for bat in sorted(CONSEGNA.glob("*.bat")):
        crlf(bat, cartella / bat.name)
    shutil.copy2(CONSEGNA / ".env", cartella)
    shutil.copy2(CONSEGNA / "docker-compose.yml", cartella)
    mb = (cartella / archivio).stat().st_size / 1e6
    dimensione = f"{mb / 1000:.1f} GB".replace(".", ",") if mb >= 1000 else f"{mb:.0f} MB"
    istruzioni = (CONSEGNA / "ISTRUZIONI.html").read_text(encoding="utf-8")
    if "DIMENSIONE" in istruzioni:
        print(f"ATTENZIONE: in consegna/ISTRUZIONI.html scrivere la dimensione dell'archivio, {dimensione}")
        istruzioni = istruzioni.replace("DIMENSIONE", dimensione)
    (cartella / "ISTRUZIONI.html").write_text(istruzioni, encoding="utf-8")
    (cartella / "dati_aggiuntivi").mkdir()
    shutil.copy2(PROGETTO / "dati_aggiuntivi" / "LEGGIMI.txt", cartella / "dati_aggiuntivi")
    shutil.copy2(PROGETTO / "LICENSE", cartella / "LICENSE.txt")
    shutil.copy2(PROGETTO / "TERMINI_AGGIUNTIVI.md", cartella)
    shutil.copy2(PROGETTO / "dati_base" / "LICENZE_DATI.md", cartella)

    # 3. un solo file da pubblicare; l'archivio dell'immagine e' gia' compresso e resta com'e'
    zip_finale = USCITA / f"planetarium-pro-{versione}.zip"
    zip_finale.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_finale, "w") as z:
        for f in sorted(cartella.rglob("*")):
            if f.is_file():
                metodo = zipfile.ZIP_STORED if f.name == archivio else zipfile.ZIP_DEFLATED
                z.write(f, Path(cartella.name) / f.relative_to(cartella), compress_type=metodo)
    print(f"Fatto: {cartella} e {zip_finale.name}, {zip_finale.stat().st_size / 1e6:.0f} MB; archivio immagine {dimensione}")


if __name__ == "__main__":
    main()
