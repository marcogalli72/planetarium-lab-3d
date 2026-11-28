# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Tracce evolutive MIST (MESA Isochrones and Stellar Tracks, versione 1.2;
Choi e colleghi 2016, ApJ 823, 102; Dotter 2016, ApJS 222, 8).

Griglia a metallicita' solare ([Fe/H] = 0, Z iniziale 0,0142857, v/vcrit = 0,4: la
scelta predefinita di MIST; sotto 1,2 masse solari la rotazione viene annullata e le
tracce sono quelle di stelle a rotazione lenta come il Sole).

Le tracce sono in formato EEP (Equivalent Evolutionary Points): la riga k di ogni traccia
corrisponde alla stessa fase evolutiva per tutte le masse. Per una massa intermedia si
interpola riga per riga fra le due masse vicine, come fanno gli strumenti di MIST.

Al primo avvio l'archivio ufficiale (112 MB) si riduce a un file compatto con le sole
colonne usate dal motore.
"""
import io
import tarfile

import numpy as np

COLONNE = ("star_age", "star_mass", "star_mdot", "he_core_mass", "log_L", "log_Teff", "log_R", "phase")

# Fasi MIST (README_tables, Dotter 2016)
FASI = {-1: "pre_sequenza", 0: "sequenza_principale", 2: "gigante_rossa", 3: "elio_nel_nucleo",
        4: "ramo_asintotico", 5: "pulsi_termici", 6: "nana_bianca", 9: "wolf_rayet"}


def converti(archivio, destinazione):
    """Archivio .txz di MIST -> file .npz con le colonne di COLONNE per tutte le masse."""
    masse, inizi, righe = [], [0], {c: [] for c in COLONNE}
    letti = []
    # lettura in un solo passaggio ("r|xz"): estrarre le voci fuori ordine costringe lzma a
    # decomprimere di nuovo l'archivio dall'inizio a ogni voce; l'ordine per nome si ripristina dopo
    with tarfile.open(archivio, "r|xz") as tar:
        for voce in tar:
            if not voce.name.endswith(".track.eep"):
                continue
            linee = tar.extractfile(voce).read().decode("ascii").splitlines()
            massa = None
            nomi = None
            for i, linea in enumerate(linee):
                if linea.startswith("#") and "initial_mass" in linea:
                    massa = float(linee[i + 1].lstrip("#").split()[0])
                if linea.startswith("#") and "star_age" in linea:
                    nomi = linea.lstrip("#").split()
                    corpo = linee[i + 1:]
                    break
            dati = np.loadtxt(io.StringIO("\n".join(corpo)))
            letti.append((voce.name, massa, dati[:, [nomi.index(c) for c in COLONNE]]))
    for _, massa, dati in sorted(letti, key=lambda v: v[0]):
        masse.append(massa)
        for j, c in enumerate(COLONNE):
            righe[c].append(dati[:, j])
        inizi.append(inizi[-1] + len(dati))
    ordine = np.argsort(masse)
    uscita = {"masse": np.array(masse)[ordine]}
    lunghezze = np.diff(inizi)[ordine]
    uscita["inizi"] = np.concatenate([[0], np.cumsum(lunghezze)])
    for c in COLONNE:
        uscita[c] = np.concatenate([righe[c][k] for k in ordine])
    np.savez_compressed(destinazione, **uscita)


# Stelle massicce (esperimento dalla stella al buco nero): colonne in piu', fra cui la massa del
# nucleo di carbonio e ossigeno, per le tracce da MASSA_MIN_MASSICCE masse solari in su
COLONNE_MASSICCE = ("star_age", "star_mass", "log_L", "log_Teff", "log_R", "he_core_mass", "c_core_mass",
                    "center_h1", "center_he4", "center_c12", "log_center_T", "phase")
MASSA_MIN_MASSICCE = 9.0


def converti_massicce(archivio, destinazione):
    """Archivio .txz di MIST -> .npz con COLONNE_MASSICCE per le masse da MASSA_MIN_MASSICCE."""
    masse, tracce = [], []
    with tarfile.open(archivio, "r|xz") as tar:   # un solo passaggio, come in converti
        for voce in tar:
            if not voce.name.endswith(".track.eep"):
                continue
            linee = tar.extractfile(voce).read().decode("ascii").splitlines()
            massa = None
            for i, linea in enumerate(linee):
                if linea.startswith("#") and "initial_mass" in linea:
                    massa = float(linee[i + 1].lstrip("#").split()[0])
                if linea.startswith("#") and "star_age" in linea:
                    nomi = linea.lstrip("#").split()
                    corpo = linee[i + 1:]
                    break
            if massa is None or massa < MASSA_MIN_MASSICCE:
                continue
            dati = np.loadtxt(io.StringIO("\n".join(corpo)))
            masse.append(massa)
            tracce.append(dati[:, [nomi.index(c) for c in COLONNE_MASSICCE]])
    ordine = np.argsort(masse)
    lunghezze = np.array([len(tracce[k]) for k in ordine])
    np.savez_compressed(destinazione, masse=np.array(masse)[ordine],
                        inizi=np.concatenate([[0], np.cumsum(lunghezze)]),
                        colonne=np.array(COLONNE_MASSICCE), righe=np.concatenate([tracce[k] for k in ordine]))


FONTE = "Choi J. et al. (2016), ApJ 823, 102; Dotter A. (2016), ApJS 222, 8"


class Griglia:
    nome = "mist"
    fonte = FONTE

    def __init__(self, percorso):
        d = np.load(percorso)
        self.masse = d["masse"]
        self.inizi = d["inizi"]
        self.colonne = {c: d[c] for c in COLONNE}

    def _traccia_griglia(self, k):
        a, b = self.inizi[k], self.inizi[k + 1]
        return {c: v[a:b] for c, v in self.colonne.items()}

    def traccia(self, massa: float) -> dict:
        """Traccia per una massa iniziale qualsiasi entro la griglia (masse solari)."""
        if not self.masse[0] <= massa <= self.masse[-1]:
            raise ValueError("massa_stella_fuori_griglia")
        k = int(np.searchsorted(self.masse, massa))
        if self.masse[k] == massa:
            return self._traccia_griglia(k)
        A, B = self._traccia_griglia(k - 1), self._traccia_griglia(k)
        # interpolazione lineare in log(massa) a parita' di EEP, sulle righe comuni
        x = (np.log10(massa) - np.log10(self.masse[k - 1])) / (np.log10(self.masse[k]) - np.log10(self.masse[k - 1]))
        n = min(len(A["star_age"]), len(B["star_age"]))
        t = {}
        for c in COLONNE:
            if c == "star_age":
                # l'eta' varia di ordini di grandezza fra le masse: si interpola il logaritmo
                t[c] = 10 ** ((1 - x) * np.log10(A[c][:n]) + x * np.log10(B[c][:n]))
            elif c == "phase":
                t[c] = A[c][:n] if x < 0.5 else B[c][:n]
            else:
                t[c] = (1 - x) * A[c][:n] + x * B[c][:n]
        return t
