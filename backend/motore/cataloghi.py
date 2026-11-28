# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Cataloghi stellari: il vicinato del Sole entro 100 parsec ed esopianeti confermati.

Fonti (scaricate al primo avvio, dati.py):
- Gaia Catalogue of Nearby Stars, GCNS (Smart e colleghi 2021, A&A 649, A6): 331.312 stelle
  entro 100 pc, astrometria Gaia EDR3 all'epoca J2016,0; distanza = mediana della
  distribuzione di probabilita' pubblicata (dist_50).
- HYG v4.1 (astronexus, CC BY-SA 4.0), che raccoglie Hipparcos (nuova riduzione,
  van Leeuwen 2007), Yale Bright Star e Gliese: nomi propri e designazioni; aggiunge le
  stelle troppo brillanti per Gaia (Sirio A, Alfa Centauri A e B...), con la distanza
  Hipparcos e posizione all'epoca J2000.
- Temperatura efficace dal colore BP-RP (o B-V per le stelle solo Hipparcos) lungo la
  sequenza media delle nane di Mamajek (Pecaut e Mamajek 2013, versione 2022.04.16), se il
  dato protetto e' installato; altrimenti con le relazioni di temperatura.py (Casagrande e
  colleghi 2021 e mediane GSP-Phot di Gaia DR3; Ballesteros 2012 per B-V). Valgono per le
  stelle di sequenza principale; per giganti e nane bianche sono indicative.
- Esopianeti: NASA Exoplanet Archive, tabella pscomppars (modulo esopianeti.py).

Moto: velocita' eliocentrica dal moto proprio, dalla velocita' radiale e dalla distanza; dove
la velocita' radiale non e' misurata si usa zero (solo il moto sul cielo). Il moto rettilineo
vale entro il limite calcolato da galassia.limite_moto_rettilineo.
Coordinate restituite: eclittica J2000, origine nel Sole, parsec, epoca 2016,0 (le stelle solo
Hipparcos sono portate dal 2000,0 al 2016,0 con il loro moto).
"""
import csv
import io
import math
import threading

import numpy as np

from . import dati, effemeridi, temperatura

UA_PER_PC = 648000.0 / math.pi
KM_PER_PC = UA_PER_PC * 149597870.7
RAGGIO_MATCH_ARCSEC = 5.0
MAG_LIMITE_SOLO_HYG = 4.0     # sotto questa magnitudine Gaia e' incompleto (saturazione)

GRECO = {"Alp": "α", "Bet": "β", "Gam": "γ", "Del": "δ", "Eps": "ε", "Zet": "ζ", "Eta": "η", "The": "θ",
         "Iot": "ι", "Kap": "κ", "Lam": "λ", "Mu": "μ", "Nu": "ν", "Xi": "ξ", "Omi": "ο", "Pi": "π",
         "Rho": "ρ", "Sig": "σ", "Tau": "τ", "Ups": "υ", "Phi": "φ", "Chi": "χ", "Psi": "ψ", "Ome": "ω"}

COLONNE_GCNS = ("source_id", "ra", "dec", "parallax", "parallax_error", "pmra", "pmdec", "phot_g_mean_mag",
                "phot_bp_mean_mag", "phot_rp_mean_mag", "adoptedrv", "wd_prob", "dist_50")
COLONNE_HYG_NUM = ("hip", "hd", "ra", "dec", "dist", "pmra", "pmdec", "rv", "mag", "absmag", "ci", "flam")
COLONNE_HYG_TESTO = ("gl", "proper", "bayer", "con", "spect")


def _numero(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return math.nan


def converti_gcns(sorgente, destinazione, righe_attese=None):
    testo = open(sorgente, encoding="utf-8").read()
    if not testo.startswith("source_id"):
        raise IOError("gcns: risposta dell'archivio Gaia non valida")
    lettore = csv.DictReader(io.StringIO(testo))
    righe = list(lettore)
    if righe_attese and len(righe) != righe_attese:
        raise IOError(f"gcns: {len(righe)} righe invece di {righe_attese}")
    uscita = {"source_id": np.array([int(r["source_id"]) for r in righe], dtype=np.int64)}
    for c in COLONNE_GCNS[1:]:
        uscita[c] = np.array([_numero(r[c]) for r in righe], dtype=np.float64)
    np.savez_compressed(destinazione, **uscita)


def converti_hyg(sorgente, destinazione, _righe=None):
    """Tiene le stelle entro 150 pc (Sole escluso) con le colonne usate."""
    righe = [r for r in csv.DictReader(open(sorgente, encoding="utf-8"))
             if 0 < _numero(r["dist"]) <= 150 and r["id"] != "0"]
    if len(righe) < 1000:
        raise IOError("hyg: file non valido")
    uscita = {c: np.array([_numero(r[c]) for r in righe]) for c in COLONNE_HYG_NUM}
    for c in COLONNE_HYG_TESTO:
        uscita[c] = np.array([r[c] for r in righe], dtype="U40")
    np.savez_compressed(destinazione, **uscita)


def sequenza_mamajek(percorso):
    """Coppie (colore, Teff) della sequenza delle nane per BP-RP e per B-V."""
    linee = open(percorso, encoding="utf-8", errors="replace").read().splitlines()
    intestazione = None
    righe = []
    for linea in linee:
        if linea.startswith("#SpT"):
            if intestazione is not None:
                break
            intestazione = linea.lstrip("#").split()
            continue
        if intestazione is None or not linea.strip() or linea.startswith("#"):
            continue
        parti = linea.split()
        if len(parti) < len(intestazione) - 1:
            continue
        righe.append(parti)
    i_t, i_bprp, i_bv = intestazione.index("Teff"), intestazione.index("Bp-Rp"), intestazione.index("B-V")
    def coppie(i):
        c = [(_numero(r[i]), _numero(r[i_t])) for r in righe]
        c = sorted((x, t) for x, t in c if not math.isnan(x) and not math.isnan(t))
        x, t = np.array(c).T
        return x, t
    return {"bp_rp": coppie(i_bprp), "b_v": coppie(i_bv)}


def _cartesiane(ra_gradi, dec_gradi, d_pc):
    ra, dec = np.radians(ra_gradi), np.radians(dec_gradi)
    v = np.vstack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)]) * d_pc
    return (effemeridi.ICRF_A_ECLITTICA @ v).T


KM_S_A_PC_ANNO = 365.25 * 86400.0 / KM_PER_PC
K_MOTO = 4.740470463533348e-3    # km/s per (mas/anno x pc): 1 UA/anno in km/s, diviso 1000


def _velocita(ra_gradi, dec_gradi, d_pc, pmra, pmdec, vr):
    """Velocita' eliocentrica (pc/anno, eclittica J2000) e maschera delle stelle senza vr.

    pmra e' il moto proprio in ascensione retta gia' moltiplicato per cos(dec), come in Gaia e
    in Hipparcos; mas/anno.
    """
    ra, dec = np.radians(ra_gradi), np.radians(dec_gradi)
    senza_vr = ~np.isfinite(vr)
    vr = np.where(senza_vr, 0.0, vr)
    pmra = np.nan_to_num(pmra)
    pmdec = np.nan_to_num(pmdec)
    va, vd = K_MOTO * pmra * d_pc, K_MOTO * pmdec * d_pc
    r = np.vstack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)])
    ea = np.vstack([-np.sin(ra), np.cos(ra), np.zeros_like(ra)])
    ed = np.vstack([-np.sin(dec) * np.cos(ra), -np.sin(dec) * np.sin(ra), np.cos(dec)])
    v = r * vr + ea * va + ed * vd
    return (effemeridi.ICRF_A_ECLITTICA @ v).T * KM_S_A_PC_ANNO, senza_vr


def _nome_hyg(h, k):
    if h["proper"][k]:
        return h["proper"][k]
    con = h["con"][k]
    bayer = h["bayer"][k]
    if bayer and con:
        base = bayer.split("-")[0]
        indice = bayer.split("-")[1] if "-" in bayer else ""
        apici = {"1": "¹", "2": "²", "3": "³"}
        return f"{GRECO.get(base, base)}{apici.get(indice, '')} {con}"
    if not math.isnan(h["flam"][k]) and con:
        return f"{int(h['flam'][k])} {con}"
    if h["gl"][k]:
        return h["gl"][k]
    if not math.isnan(h["hip"][k]):
        return f"HIP {int(h['hip'][k])}"
    if not math.isnan(h["hd"][k]):
        return f"HD {int(h['hd'][k])}"
    return ""


class Vicinato:
    """Catalogo unito GCNS + HYG, costruito una volta in memoria."""

    def __init__(self):
        g = dict(np.load(dati.percorso("gcns.npz")))
        h = dict(np.load(dati.percorso("hyg.npz")))
        # sequenza di Mamajek se installata (dato protetto); altrimenti le relazioni di temperatura.py
        seq = sequenza_mamajek(dati.percorso("mamajek.txt")) if dati.disponibile("mamajek.txt") else None
        n_g = len(g["source_id"])

        # --- incrocio: posizioni Gaia riportate al J2000 con il moto proprio. Raggio di 5"
        # piu' 10 anni di moto proprio: per le stelle velocissime (Proxima, 3,8" all'anno)
        # l'epoca delle posizioni HYG non e' uniforme.
        anni = -16.0
        cosd = np.cos(np.radians(g["dec"]))
        ra2000 = g["ra"] + g["pmra"] * anni / 3.6e6 / np.maximum(cosd, 1e-6)
        dec2000 = g["dec"] + g["pmdec"] * anni / 3.6e6
        ordine = np.argsort(dec2000)
        dec_ord = dec2000[ordine]
        h_ra = h["ra"] * 15.0              # HYG: ascensione retta in ore
        pm_h = np.nan_to_num(np.hypot(h["pmra"], h["pmdec"]))     # mas/anno
        abbinato_g = np.full(n_g, -1)
        abbinato_h = np.full(len(h_ra), -1)
        for k in range(len(h_ra)):
            r = (RAGGIO_MATCH_ARCSEC + 10.0 * pm_h[k] / 1000.0) / 3600.0
            a, b = np.searchsorted(dec_ord, [h["dec"][k] - r, h["dec"][k] + r])
            if a == b:
                continue
            cand = ordine[a:b]
            dra = (ra2000[cand] - h_ra[k] + 180.0) % 360.0 - 180.0
            sep = np.hypot(dra * np.cos(np.radians(h["dec"][k])), dec2000[cand] - h["dec"][k])
            # magnitudine coerente: G - V va da circa +0,1 (stelle calde) a -4 (nane M tarde)
            ok = (sep < r) & (np.abs(g["phot_g_mean_mag"][cand] - h["mag"][k]) < 4.5)
            if not ok.any():
                continue
            j = cand[ok][np.argmin(sep[ok])]
            if abbinato_g[j] < 0:
                abbinato_g[j] = k
                abbinato_h[k] = j

        # --- stelle solo HYG: brillanti, entro 100 pc, senza corrispondenza in Gaia
        solo_h = np.where((abbinato_h < 0) & (h["dist"] <= 100.0) & (h["mag"] < MAG_LIMITE_SOLO_HYG))[0]

        d_g = g["dist_50"] * 1000.0
        # velocita' radiale: quella adottata dal GCNS; dove manca, quella di HYG della stessa stella
        rv_g = g["adoptedrv"].astype(float).copy()
        rv_hyg = np.where(abbinato_g >= 0, h["rv"][np.maximum(abbinato_g, 0)], 0.0).astype(float)
        self.vr_da_hyg = ~np.isfinite(rv_g) & (rv_hyg != 0) & np.isfinite(rv_hyg)
        rv_g[self.vr_da_hyg] = rv_hyg[self.vr_da_hyg]
        self.rv_g = rv_g
        vel_g, senza_vr_g = _velocita(g["ra"], g["dec"], d_g, g["pmra"], g["pmdec"], rv_g)
        rv_h = h["rv"][solo_h].astype(float)
        rv_h[rv_h == 0] = np.nan             # in HYG lo zero indica una velocita' radiale assente
        vel_h, senza_vr_h = _velocita(h_ra[solo_h], h["dec"][solo_h], h["dist"][solo_h], h["pmra"][solo_h],
                                      h["pmdec"][solo_h], rv_h)
        pos_h = _cartesiane(h_ra[solo_h], h["dec"][solo_h], h["dist"][solo_h]) + vel_h * 16.0   # 2000,0 -> 2016,0
        pos = np.vstack([_cartesiane(g["ra"], g["dec"], d_g), pos_h])
        self.vel_pc_anno = np.vstack([vel_g, vel_h])
        self.senza_vr = np.concatenate([senza_vr_g, senza_vr_h])
        self.senza_moto = np.zeros(len(self.senza_vr), dtype=bool)
        bp_rp = g["phot_bp_mean_mag"] - g["phot_rp_mean_mag"]
        teff_g = np.interp(bp_rp, *seq["bp_rp"]) if seq else temperatura.teff_bp_rp(bp_rp)
        teff_g[np.isnan(bp_rp)] = np.nan
        teff_h = np.interp(h["ci"][solo_h], *seq["b_v"]) if seq else temperatura.teff_b_v(h["ci"][solo_h])
        teff_h[np.isnan(h["ci"][solo_h])] = np.nan
        mag = np.concatenate([g["phot_g_mean_mag"], h["mag"][solo_h]])
        dist = np.concatenate([d_g, h["dist"][solo_h]])
        self.n_gaia = n_g
        self.n_hyg = len(solo_h)
        self.pos_pc = pos
        self.dist_pc = dist
        self.mag = mag
        self.mag_ass = mag - 5.0 * np.log10(dist / 10.0)
        self.teff = np.concatenate([teff_g, teff_h])
        self.bp_rp = np.concatenate([bp_rp, np.full(len(solo_h), np.nan)])
        self.source_id = np.concatenate([g["source_id"], np.zeros(len(solo_h), dtype=np.int64)])
        self.g = g
        self.h = h
        self.solo_h = solo_h
        self.hyg_di = np.concatenate([abbinato_g, solo_h])     # riga HYG di ciascuna stella, o -1
        self.indice_gaia = {int(s): i for i, s in enumerate(g["source_id"])}
        self.nomi = {}
        for i, k in enumerate(self.hyg_di):
            if k >= 0:
                nome = _nome_hyg(h, k)
                if nome:
                    self.nomi[i] = nome
        self.n_abbinate = int((abbinato_g >= 0).sum())
        self.extra = []      # stelle ospiti di esopianeti oltre i 100 pc (esopianeti.py)
        self.sistemi_di = {}  # indice della stella -> nome del sistema planetario

    @property
    def n(self) -> int:
        return len(self.dist_pc)

    def aggiungi(self, ra, dec, d_pc, mag, teff, nome):
        """Stella ospite di esopianeti fuori dal volume del GCNS (dati dell'archivio NASA)."""
        i = self.n
        p = _cartesiane(np.array([ra]), np.array([dec]), np.array([d_pc]))
        self.pos_pc = np.vstack([self.pos_pc, p])
        self.dist_pc = np.append(self.dist_pc, d_pc)
        self.mag = np.append(self.mag, mag)
        self.mag_ass = np.append(self.mag_ass, mag - 5.0 * math.log10(d_pc / 10.0) if not math.isnan(mag) else math.nan)
        # l'archivio non da' il moto della stella: resta ferma
        self.vel_pc_anno = np.vstack([self.vel_pc_anno, np.zeros((1, 3))])
        self.senza_vr = np.append(self.senza_vr, True)
        self.senza_moto = np.append(self.senza_moto, True)
        self.teff = np.append(self.teff, teff)
        self.bp_rp = np.append(self.bp_rp, math.nan)
        self.source_id = np.append(self.source_id, 0)
        self.hyg_di = np.append(self.hyg_di, -1)
        self.extra.append(i)
        self.nomi[i] = nome
        return i

    def fonte(self, i: int) -> str:
        if i < self.n_gaia:
            return "gcns"
        return "hyg" if i < self.n_gaia + self.n_hyg else "archivio_esopianeti"

    def binario(self) -> bytes:
        """x, y, z (pc), magnitudine assoluta, Teff (K), vx, vy, vz (pc/anno), per stella: float32."""
        m = np.column_stack([self.pos_pc, self.mag_ass, np.nan_to_num(self.teff, nan=0.0),
                             self.vel_pc_anno]).astype(np.float32)
        return m.tobytes()

    def scheda(self, i: int) -> dict:
        if not 0 <= i < self.n:
            raise ValueError("stella_sconosciuta")
        f = self.fonte(i)
        v = {"indice": i, "nome": self.nomi.get(i), "fonte": f,
             "pos_pc": self.pos_pc[i].tolist(), "distanza_pc": float(self.dist_pc[i]),
             "magnitudine": _f(self.mag[i]), "magnitudine_assoluta": _f(self.mag_ass[i]),
             "teff_k": _f(self.teff[i]), "bp_rp": _f(self.bp_rp[i]),
             "vel_pc_anno": self.vel_pc_anno[i].tolist(), "vr_misurata": not bool(self.senza_vr[i]),
             "moto": not bool(self.senza_moto[i])}
        if f == "gcns":
            g = self.g
            v.update({"gaia_dr3": str(int(g["source_id"][i])), "parallasse_mas": _f(g["parallax"][i]),
                      "parallasse_errore_mas": _f(g["parallax_error"][i]), "pmra_mas_anno": _f(g["pmra"][i]),
                      "pmdec_mas_anno": _f(g["pmdec"][i]), "vr_km_s": _f(self.rv_g[i]),
                      "vr_fonte": "hyg" if self.vr_da_hyg[i] else "gcns",
                      "prob_nana_bianca": _f(g["wd_prob"][i]), "banda": "G"})
        k = int(self.hyg_di[i])
        if k >= 0:
            h = self.h
            v["hip"] = None if math.isnan(h["hip"][k]) else int(h["hip"][k])
            v["hd"] = None if math.isnan(h["hd"][k]) else int(h["hd"][k])
            v["gliese"] = h["gl"][k] or None
            v["tipo_spettrale"] = h["spect"][k] or None
            if f == "hyg":
                v.update({"distanza_hipparcos_pc": float(h["dist"][k]), "banda": "V",
                          "pmra_mas_anno": _f(h["pmra"][k]), "pmdec_mas_anno": _f(h["pmdec"][k]),
                          "vr_km_s": _f(h["rv"][k]) if h["rv"][k] else None})
        if f == "archivio_esopianeti":
            v["banda"] = "V"
        return v

    def cerca_nome(self, testo: str):
        t = testo.lower()
        return [i for i, n in self.nomi.items() if n.lower() == t]


def _f(x):
    x = float(x)
    return None if math.isnan(x) else x


_vicinato = None
_blocco = threading.Lock()


def azzera():
    """Dopo un aggiornamento dei cataloghi: il vicinato si ricostruisce dai file nuovi."""
    global _vicinato
    from . import esopianeti
    with _blocco:
        _vicinato = None
        esopianeti._sistemi = None


def vicinato() -> Vicinato:
    global _vicinato
    with _blocco:
        if _vicinato is None:
            from . import esopianeti
            v = Vicinato()
            esopianeti.collega(v)
            _vicinato = v
        return _vicinato
