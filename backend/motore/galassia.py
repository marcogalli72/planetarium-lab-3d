# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Galassia: potenziale McMillan17 in galpy, orbita del Sole, curva di rotazione, modello.

Potenziale: McMillan (2017, MNRAS 465, 76), nella realizzazione di galpy (Bovy 2015;
Mackereth e Bovy 2018): bulge, dischi stellari sottile e spesso, due dischi di gas, alone di
materia oscura NFW. Unita' naturali di galpy: R0 = 8,21 kpc, v0 = 233,1 km/s (McMillan 2017).
Il fattore dell'alone moltiplica la massa dell'alone NFW (0: alone rimosso); il resto del
potenziale non cambia.

Stato del Sole oggi: distanza dal piano 20,8 pc (Bennett e Bovy 2019), moto rispetto allo
standard di riposo locale (U, V, W) = (11,1; 12,24; 7,25) km/s (Schönrich, Binney e Dehnen
2010), come nei valori predefiniti di galpy. La velocita' del Sole e' misurata e resta la
stessa anche senza alone: cambia l'orbita che ne segue.

Sistemi di riferimento: galpy usa un sistema galattocentrico sinistrorso con il Sole in
(R0, 0, z0); qui le coordinate si passano al sistema galattocentrico di astropy (destrorso,
Sole verso x negativo: x_astropy = -x_galpy) e da questo, con astropy, all'ICRS e
all'eclittica J2000 della scena.

Funzioni con ingressi e uscite numeriche semplici (regola 6 del piano).
"""
import math
import threading

import numpy as np

from . import effemeridi

RO_KPC = 8.21
VO_KM_S = 233.1
Z_SOLE_KPC = 0.0208
MOTO_SOLARE_KM_S = (11.1, 12.24, 7.25)
KM_PER_KPC = 3.0856775814913673e16
ANNO_S = 365.25 * 86400.0
JD_EPOCA = 2457389.0                 # 2016,0 TCB: epoca delle posizioni di Gaia DR3 ed EDR3
INTERVALLO_ORBITA_ANNI = (-5e9, 9e9)  # dalla nascita del Sole alla fine della sua traccia MIST
PASSO_ORBITA_ANNI = 1e6

_blocco = threading.Lock()
_mod = None
_cache_orbite = {}
_cache_curve = {}
_terna = None


def modulo():
    """Il modulo galpy di McMillan17 (circa 20 secondi la prima volta: coefficienti SCF)."""
    global _mod
    with _blocco:
        if _mod is None:
            import galpy.potential.McMillan17 as m
            _mod = m
        return _mod


def pronto() -> bool:
    return _mod is not None


def _alone(fattore: float):
    from galpy.potential import NFWPotential
    m = modulo()
    return NFWPotential(amp=fattore * m.rho0_halo * 4 * math.pi * m.rh ** 3, a=m.rh, ro=RO_KPC, vo=VO_KM_S)


def potenziale(fattore_alone: float = 1.0) -> list:
    m = modulo()
    pot = [m.McMillan_disk, m.McMillan_bulge]
    if fattore_alone > 0:
        pot.insert(1, m.McMillan_halo if fattore_alone == 1.0 else _alone(fattore_alone))
    return pot


def fattore_valido(f) -> float:
    try:
        f = float(f)
    except (TypeError, ValueError):
        raise ValueError("fattore_alone_non_valido")
    if not 0.0 <= f <= 5.0:
        raise ValueError("fattore_alone_non_valido")
    return f


# ---------- curva di rotazione ----------
def curva_rotazione(fattore_alone: float = 1.0) -> dict:
    """Velocita' circolare nel piano (km/s) per R da 0,1 a 30 kpc: totale e per componente."""
    f = fattore_valido(fattore_alone)
    if f in _cache_curve:
        return _cache_curve[f]
    from galpy.potential import vcirc
    m = modulo()
    R = np.concatenate([np.arange(0.1, 2.0, 0.05), np.arange(2.0, 30.01, 0.25)])
    x = R / RO_KPC

    def vc(pot):
        # unita' naturali di galpy anche per le componenti con le unita' fisiche attive
        return [float(vcirc(pot, r, use_physical=False) * VO_KM_S) for r in x]

    comp = {"dischi_e_gas": vc(m.McMillan_disk), "bulge": vc(m.McMillan_bulge)}
    comp["alone"] = vc(_alone(f) if f != 1.0 else m.McMillan_halo) if f > 0 else [0.0] * len(R)
    totale = [math.sqrt(sum(comp[k][i] ** 2 for k in comp)) for i in range(len(R))]
    uscita = {"R_kpc": R.tolist(), "totale_km_s": totale, "componenti_km_s": comp,
              "vc_sole_km_s": float(vcirc(potenziale(f), 1.0, use_physical=False) * VO_KM_S),
              "R0_kpc": RO_KPC, "fattore_alone": f}
    _cache_curve[f] = uscita
    return uscita


def densita_locale_materia_oscura(fattore_alone: float = 1.0) -> float:
    """Densita' dell'alone alla posizione del Sole, masse solari per pc^3."""
    from galpy.potential import evaluateDensities
    if fattore_alone <= 0:
        return 0.0
    from galpy.util import conversion
    alone = modulo().McMillan_halo if fattore_alone == 1.0 else _alone(fattore_alone)
    rho = evaluateDensities(alone, 1.0, Z_SOLE_KPC / RO_KPC, use_physical=False)
    return float(rho * conversion.dens_in_msolpc3(vo=VO_KM_S, ro=RO_KPC))


# ---------- orbita del Sole ----------
def _orbita_oggi():
    from galpy.orbit import Orbit
    return Orbit(ro=RO_KPC, vo=VO_KM_S, zo=Z_SOLE_KPC, solarmotion=[-MOTO_SOLARE_KM_S[0], *MOTO_SOLARE_KM_S[1:]])


def orbita_sole(fattore_alone: float = 1.0) -> dict:
    """Orbita del Sole integrata con galpy (DOP853 in C) dalla sua posizione e velocita' di oggi.

    Punti ogni milione di anni in coordinate galattocentriche di astropy (kpc), tempi in anni
    da oggi. Grandezze dell'orbita dal tratto fra -1 e +1 miliardo di anni.
    """
    f = fattore_valido(fattore_alone)
    if f in _cache_orbite:
        return _cache_orbite[f]
    pot = potenziale(f)
    t_conv = RO_KPC * KM_PER_KPC / VO_KM_S / ANNO_S          # anni per unita' di tempo di galpy
    tratti = {}
    for segno, limite in ((1, INTERVALLO_ORBITA_ANNI[1]), (-1, INTERVALLO_ORBITA_ANNI[0])):
        anni = np.arange(0.0, abs(limite) + 1, PASSO_ORBITA_ANNI) * segno
        o = _orbita_oggi()
        o.integrate(anni / t_conv, pot, method="dop853_c")
        tratti[segno] = (anni, o)
    anni_av, o_av = tratti[1]
    anni_in, o_in = tratti[-1]
    ts_av, ts_in = anni_av / t_conv, anni_in / t_conv

    def coord(o, ts):
        x = o.x(ts, use_physical=False) * RO_KPC
        y = o.y(ts, use_physical=False) * RO_KPC
        z = o.z(ts, use_physical=False) * RO_KPC
        return np.column_stack([-x, y, z])          # galpy -> astropy

    anni = np.concatenate([anni_in[::-1], anni_av[1:]])
    pos = np.vstack([coord(o_in, ts_in)[::-1], coord(o_av, ts_av)[1:]])
    R = np.hypot(pos[:, 0], pos[:, 1])
    finestra = np.abs(anni) <= 1e9
    # periodo azimutale: tempo medio per un giro completo (angolo srotolato)
    fi = np.unwrap(np.arctan2(pos[finestra, 1], -pos[finestra, 0]))
    giri = abs(fi[-1] - fi[0]) / (2 * math.pi)
    periodo_az = (anni[finestra][-1] - anni[finestra][0]) / giri if giri > 0.5 else None
    # periodo radiale: tempo medio fra due massimi di R
    Rw = R[finestra]
    massimi = np.where((Rw[1:-1] > Rw[:-2]) & (Rw[1:-1] >= Rw[2:]))[0] + 1
    periodo_rad = float(np.mean(np.diff(anni[finestra][massimi]))) if len(massimi) > 2 else None
    energia = float(o_av.E(pot=pot, use_physical=False)) * VO_KM_S ** 2
    uscita = {
        "fattore_alone": f, "anni": anni.tolist(), "pos_kpc": pos.round(5).tolist(),
        "R_min_kpc": float(Rw.min()), "R_max_kpc": float(Rw.max()),
        "z_max_kpc": float(np.abs(pos[finestra, 2]).max()),
        "periodo_azimutale_anni": periodo_az, "periodo_radiale_anni": periodo_rad,
        "energia_km2_s2": energia, "legata": energia < 0,
        "v_sole_km_s": float(math.hypot(*[c * VO_KM_S for c in (o_av.vR(0, use_physical=False),
                                                                 o_av.vT(0, use_physical=False),
                                                                 o_av.vz(0, use_physical=False))])),
    }
    _cache_orbite[f] = uscita
    return uscita


# ---------- dal sistema galattocentrico all'eclittica della scena ----------
def terna() -> dict:
    """Trasformazione affine: eclittica (pc) = A @ galattocentrico astropy (kpc) + b."""
    global _terna
    if _terna is None:
        import astropy.units as u
        from astropy.coordinates import ICRS, CartesianDifferential, Galactocentric, SkyCoord
        gc = Galactocentric(galcen_distance=math.hypot(RO_KPC, Z_SOLE_KPC) * u.kpc, z_sun=Z_SOLE_KPC * 1000 * u.pc,
                            galcen_v_sun=CartesianDifferential([MOTO_SOLARE_KM_S[0], VO_KM_S + MOTO_SOLARE_KM_S[1],
                                                                MOTO_SOLARE_KM_S[2]] * u.km / u.s), roll=0 * u.deg)
        punti = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=float)
        c = SkyCoord(x=punti[:, 0] * u.kpc, y=punti[:, 1] * u.kpc, z=punti[:, 2] * u.kpc, frame=gc).transform_to(ICRS())
        icrs = np.column_stack([c.cartesian.x.to_value(u.pc), c.cartesian.y.to_value(u.pc), c.cartesian.z.to_value(u.pc)])
        b_icrs = icrs[0]
        M = (icrs[1:] - b_icrs).T                     # colonne: immagini dei versori
        A = effemeridi.ICRF_A_ECLITTICA @ M
        b = effemeridi.ICRF_A_ECLITTICA @ b_icrs
        # controllo: il Sole del modello di galpy cade nell'origine della scena
        sole = np.array(orbita_sole(1.0)["pos_kpc"])[np.searchsorted(orbita_sole(1.0)["anni"], 0.0)]
        scarto = float(np.linalg.norm(A @ sole + b))
        _terna = {"A": A.tolist(), "b_pc": b.tolist(), "scarto_sole_pc": scarto,
                  "centro_pc": b.tolist(), "sistema": "Galactocentric di astropy, parametri di McMillan 2017"}
    return _terna


# ---------- modello di massa stellare, per la vista da lontano ----------
def campione_modello(n: int = 200000, seme: int = 20171) -> np.ndarray:
    """Campione della densita' stellare di McMillan17 (dischi sottile e spesso e bulge, senza gas).

    Ogni punto rappresenta la stessa massa stellare. Colonne float32: R (kpc), fi (rad,
    nel verso di rotazione di galpy), z (kpc), componente (0 disco, 1 bulge).
    """
    m = modulo()
    rng = np.random.default_rng(seme)
    R_bordi = np.linspace(0.0, 25.0, 501) / RO_KPC
    z_bordi = np.linspace(-4.0, 4.0, 401) / RO_KPC
    Rc = 0.5 * (R_bordi[1:] + R_bordi[:-1])
    zc = 0.5 * (z_bordi[1:] + z_bordi[:-1])
    RR, ZZ = np.meshgrid(Rc, zc, indexing="ij")
    volume = 2 * math.pi * RR * np.diff(R_bordi)[:, None] * np.diff(z_bordi)[None, :]
    massa = {0: m.stellar_dens(RR, ZZ) * volume, 1: m.bulge_dens(RR, ZZ) * volume}
    totale = sum(v.sum() for v in massa.values())
    uscita = []
    for comp, mm in massa.items():
        k = int(round(n * mm.sum() / totale))
        p = (mm / mm.sum()).ravel()
        celle = rng.choice(p.size, size=k, p=p)
        i, j = np.unravel_index(celle, mm.shape)
        R = R_bordi[i] + rng.random(k) * np.diff(R_bordi)[i]
        z = z_bordi[j] + rng.random(k) * np.diff(z_bordi)[j]
        fi = rng.random(k) * 2 * math.pi
        uscita.append(np.column_stack([R * RO_KPC, fi, z * RO_KPC, np.full(k, comp)]))
    return np.vstack(uscita).astype(np.float32)


_campione = None


def campione_binario() -> bytes:
    global _campione
    if _campione is None:
        _campione = campione_modello().tobytes()
    return _campione


def descrizione(fattore_alone: float = 1.0) -> dict:
    """Per l'interfaccia: curva di rotazione, orbita del Sole, terna, numeri del modello."""
    f = fattore_valido(fattore_alone)
    return {
        "curva": curva_rotazione(f), "orbita": orbita_sole(f), "terna": terna(),
        "rho_dm_locale_msun_pc3": densita_locale_materia_oscura(f),
        "R0_kpc": RO_KPC, "v0_km_s": VO_KM_S, "z_sole_kpc": Z_SOLE_KPC, "moto_solare_km_s": list(MOTO_SOLARE_KM_S),
        "jd_epoca": JD_EPOCA, "campione": "/api/galassia.bin",
        "colonne_campione": ["R_kpc", "fi_rad", "z_kpc", "componente"],
        "struttura": limiti_struttura(),
    }


# ---------- validita' del moto rettilineo delle stelle vicine ----------
SOGLIA_MOTO = {"errore_relativo": 0.01, "percentile": 95, "stelle": 2000, "seme": 2016}


def limite_moto_rettilineo(fattore_alone: float = 1.0) -> dict:
    """Fin dove il moto rettilineo (posizione + velocita' x tempo) descrive le stelle vicine.

    Campione di stelle del GCNS con velocita' radiale: orbita di ciascuna e del Sole integrata
    in McMillan17 con galpy; per ogni intervallo di tempo si confronta la posizione relativa
    al Sole con quella del moto rettilineo. Il limite e' l'intervallo piu' lungo per cui il 95%
    delle stelle ha un errore entro l'1% della sua distanza (criterio fissato prima del calcolo).
    """
    from galpy.orbit import Orbit
    from . import dati
    g = np.load(dati.percorso("gcns.npz"))
    ok = np.isfinite(g["adoptedrv"]) & np.isfinite(g["pmra"]) & (g["dist_50"] > 0)
    idx = np.where(ok)[0]
    rng = np.random.default_rng(SOGLIA_MOTO["seme"])
    scelti = rng.choice(idx, size=min(SOGLIA_MOTO["stelle"], len(idx)), replace=False)
    vxvv = np.column_stack([g["ra"][scelti], g["dec"][scelti], g["dist_50"][scelti], g["pmra"][scelti],
                            g["pmdec"][scelti], g["adoptedrv"][scelti]])
    kw = dict(ro=RO_KPC, vo=VO_KM_S, zo=Z_SOLE_KPC, solarmotion=[-MOTO_SOLARE_KM_S[0], *MOTO_SOLARE_KM_S[1:]])
    stelle = Orbit(vxvv, radec=True, **kw)
    sole = _orbita_oggi()
    pot = potenziale(fattore_alone)
    t_conv = RO_KPC * KM_PER_KPC / VO_KM_S / ANNO_S
    anni = np.concatenate([[0.0], np.logspace(3, 9, 61)])
    ts = anni / t_conv
    stelle.integrate(ts, pot, method="dop853_c")
    sole.integrate(ts, pot, method="dop853_c")

    def xyz(o):
        return np.stack([o.x(ts, use_physical=False), o.y(ts, use_physical=False), o.z(ts, use_physical=False)], axis=-1)

    def v0(o):
        return np.stack([o.vx(0, use_physical=False), o.vy(0, use_physical=False), o.vz(0, use_physical=False)], axis=-1)

    rel = xyz(stelle) - xyz(sole)[None, :, :]                      # (stelle, tempi, 3), unita' di galpy
    lineare = rel[:, :1, :] + (v0(stelle) - v0(sole))[:, None, :] * ts[None, :, None]
    errore = np.linalg.norm(rel - lineare, axis=-1) / np.linalg.norm(rel[:, :1, :], axis=-1)
    p = np.percentile(errore, SOGLIA_MOTO["percentile"], axis=0)
    validi = np.where(p <= SOGLIA_MOTO["errore_relativo"])[0]
    # il limite e' l'ultimo tempo prima del primo superamento
    primo_ko = next((k for k in range(1, len(anni)) if p[k] > SOGLIA_MOTO["errore_relativo"]), len(anni))
    return {"limite_anni": float(anni[primo_ko - 1]), "anni": anni.tolist(), "errore_p95": p.tolist(),
            "errore_mediano": np.median(errore, axis=0).tolist(), "stelle": int(len(scelti)),
            "criterio": SOGLIA_MOTO, "validi": int(len(validi))}


# ---------- limite del moto rettilineo: calcolo lungo, salvato nella cartella dei dati ----------
_limiti = {}
_in_calcolo = set()


def _file_limite(f: float):
    from . import dati
    return dati.CARTELLA_DATI / "verifiche" / f"limite_moto_alone_{f:g}.json"


def limite_moto(fattore_alone: float = 1.0, attendi: bool = False):
    """Limite del moto rettilineo per il fattore dato; None se il calcolo e' in corso.

    Il calcolo dura circa un minuto: si fa una volta in un thread e si salva su disco.
    """
    import json
    f = fattore_valido(fattore_alone)
    if f in _limiti:
        return _limiti[f]
    p = _file_limite(f)
    if p.exists():
        try:
            _limiti[f] = json.loads(p.read_text(encoding="utf-8"))
            return _limiti[f]
        except Exception:
            p.unlink(missing_ok=True)

    def calcola():
        try:
            r = limite_moto_rettilineo(f)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(r), encoding="utf-8")
            _limiti[f] = r
        finally:
            _in_calcolo.discard(f)

    if attendi:
        calcola()
        return _limiti.get(f)
    with _blocco_limiti:
        if f not in _in_calcolo:
            _in_calcolo.add(f)
            threading.Thread(target=calcola, daemon=True).start()
    return None


_blocco_limiti = threading.Lock()


def prepara_in_sottofondo():
    """All'avvio: carica galpy e calcola le grandezze del modello di riferimento in un thread."""
    def lavoro():
        try:
            descrizione(1.0)
            campione_binario()
            limite_moto(1.0, attendi=True)
            from . import dati, gaia_dr3
            if dati.disponibile("gaia_dr3_g12.npz"):
                gaia_dr3.galassia()
        except Exception:
            pass
    threading.Thread(target=lavoro, daemon=True).start()


# ---------- bracci a spirale e barra: struttura misurata, a scelta dell'utente ----------
# Bracci: spirali logaritmiche con un "gomito" di Reid e colleghi (2019, ApJ 885, 131),
# tabella 2, dalle parallassi dei maser delle regioni di formazione stellare:
#   ln(R / R_kink) = -(beta - beta_kink) tan(psi),  psi = psi< per beta <= beta_kink, psi> oltre;
#   beta: azimut galattocentrico, 0 verso il Sole, crescente nel verso di rotazione (come fi di
#   galpy qui). Larghezza gaussiana w(R) = w(R_kink) + 36 pc/kpc (R - R_kink) (fig. 4);
#   spessore sigma_z = 20 pc entro 7 kpc, 20 + 36 (R - 7) pc oltre.
# Tratto misurato: l'intervallo di azimut dei dati (colonna 4 della tabella); oltre, la stessa
# spirale prosegue per al massimo ESTENSIONE_BRACCI_GRADI con peso che scende a zero
# (estrapolazione). La densita' lungo il braccio e' uniforme per convenzione di disegno: il
# campione mostra posizione e larghezza dei bracci, non la loro massa.
BRACCI_REID2019 = {
    # nome: (beta_min, beta_max, beta_kink, R_kink kpc, psi_prima, psi_dopo, larghezza kpc)
    "3-kpc": (15, 18, 15, 3.52, -4.2, -4.2, 0.18),
    "Norma": (5, 54, 18, 4.46, -1.0, 19.5, 0.14),
    "Scutum-Centaurus": (0, 104, 23, 4.91, 14.1, 12.1, 0.23),
    "Sagittarius-Carina": (2, 97, 24, 6.04, 17.1, 1.0, 0.27),
    "Local": (-8, 34, 9, 8.26, 11.4, 11.4, 0.31),
    "Perseus": (-23, 115, 40, 8.87, 10.3, 8.7, 0.35),
    "Outer": (-16, 71, 18, 12.24, 3.0, 9.4, 0.65),
}
ESTENSIONE_BRACCI_GRADI = 60.0
# Barra lunga: modello a una componente di Wegg, Gerhard e Portail (2015, MNRAS 450, 4050),
# eq. 9 e 10, tabella 1: angolo 28,4 gradi dalla linea Sole-centro con l'estremo vicino a
# longitudini positive; x0 = 3,05 kpc, y0 = 0,68 kpc, z0 = 0,09 kpc, c_perp = 2,27,
# taglio esterno R_out = 3,85 kpc (sigma 0,72), interno R_in = 3,45 kpc (sigma 0,71).
BARRA_WEGG2015 = {"angolo_gradi": 28.4, "x0": 3.05, "y0": 0.68, "z0": 0.09, "c_perp": 2.27,
                  "R_out": 3.85, "sigma_out": 0.72, "R_in": 3.45, "sigma_in": 0.71}
# Velocita' angolari del disegno (rotazione rigida), km/s/kpc, con incertezza
OMEGA_BRACCI = (28.2, 2.1)   # Dias et al. 2019, MNRAS 486, 5726 (ammassi aperti, Gaia DR2)
OMEGA_BARRA = (39.0, 3.5)    # Portail et al. 2017, MNRAS 465, 1621
# Criterio fissato prima del calcolo: bracci e barra si mostrano finche' l'incertezza a una
# sigma del loro angolo di rotazione resta entro 30 gradi.
INCERTEZZA_ANGOLO_GRADI = 30.0
KMS_KPC_IN_RAD_ANNO = ANNO_S / KM_PER_KPC


def _taglio(x):
    return np.where(x > 1.0, np.exp(-x * x), 1.0)


def _peso_tratto(beta, b0, b1):
    fuori = np.maximum(math.radians(b0) - beta, beta - math.radians(b1))
    return np.clip(1.0 - np.maximum(fuori, 0.0) / math.radians(ESTENSIONE_BRACCI_GRADI), 0.0, 1.0)


def campione_struttura(n_bracci: int = 90000, n_barra: int = 30000, seme: int = 2019) -> np.ndarray:
    """Punti di bracci e barra. Colonne float32: R (kpc), fi (rad), z (kpc), componente
    (2 braccio, 3 barra), peso (1 nel tratto misurato, fino a 0 nell'estrapolazione), omega
    (rad/anno, velocita' angolare del disegno)."""
    rng = np.random.default_rng(seme)
    righe = []
    tratti = {}
    for nome, (b0, b1, bk, Rk, psi1, psi2, w) in BRACCI_REID2019.items():
        beta = np.radians(np.linspace(b0 - ESTENSIONE_BRACCI_GRADI, b1 + ESTENSIONE_BRACCI_GRADI, 4000))
        psi = np.radians(np.where(np.degrees(beta) <= bk, psi1, psi2))
        R = Rk * np.exp(-(beta - math.radians(bk)) * np.tan(psi))
        peso = np.where((R > 2.5) & (R < 20.0), _peso_tratto(beta, b0, b1), 0.0)
        ds = np.hypot(np.gradient(R), R * np.gradient(beta)) * peso
        tratti[nome] = (beta, R, ds, Rk, w, b0, b1)
    totale = sum(t[2].sum() for t in tratti.values())
    omega_b = OMEGA_BRACCI[0] * KMS_KPC_IN_RAD_ANNO
    for nome, (beta, R, ds, Rk, w, b0, b1) in tratti.items():
        k = int(round(n_bracci * ds.sum() / totale))
        cum = np.cumsum(ds)
        cum /= cum[-1]
        j = np.minimum(np.searchsorted(cum, rng.random(k)), len(cum) - 1)
        b = beta[j]
        r0 = R[j]
        larghezza = np.maximum(w + 0.036 * (r0 - Rk), 0.05)
        r = r0 + rng.normal(0.0, 1.0, k) * larghezza
        sz = np.where(r < 7.0, 0.020, 0.020 + 0.036 * (r - 7.0))
        z = rng.normal(0.0, 1.0, k) * sz
        righe.append(np.column_stack([r, b, z, np.full(k, 2.0), _peso_tratto(b, b0, b1), np.full(k, omega_b)]))
    # barra: campionamento per rifiuto della densita' di Wegg et al. 2015 (eq. 9 e 10)
    B = BARRA_WEGG2015
    c = B["c_perp"]
    presi = []
    while sum(len(p) for p in presi) < n_barra:
        m = 200000
        x = rng.uniform(-6.0, 6.0, m)
        y = rng.uniform(-3.0, 3.0, m)
        RR = np.hypot(x, y)
        d = np.exp(-((np.abs(x) / B["x0"]) ** c + (np.abs(y) / B["y0"]) ** c) ** (1.0 / c))
        d *= _taglio((RR - B["R_out"]) / B["sigma_out"]) * _taglio((B["R_in"] - RR) / B["sigma_in"])
        ok = rng.random(m) < d
        presi.append(np.column_stack([x[ok], y[ok]]))
    xy = np.vstack(presi)[:n_barra]
    z = rng.laplace(0.0, B["z0"], n_barra)          # esponenziale in |z| con scala z0
    alfa = math.radians(B["angolo_gradi"])
    R = np.hypot(xy[:, 0], xy[:, 1])
    fi = alfa + np.arctan2(xy[:, 1], xy[:, 0])
    righe.append(np.column_stack([R, fi, z, np.full(n_barra, 3.0), np.ones(n_barra),
                                  np.full(n_barra, OMEGA_BARRA[0] * KMS_KPC_IN_RAD_ANNO)]))
    tutto = np.vstack(righe)
    return tutto[tutto[:, 4] > 0].astype(np.float32)


def limiti_struttura() -> dict:
    """Parametri e intervallo di tempo (anni, prima e dopo oggi) in cui bracci e barra si mostrano."""
    lim = math.radians(INCERTEZZA_ANGOLO_GRADI)
    return {"bracci_anni": lim / (OMEGA_BRACCI[1] * KMS_KPC_IN_RAD_ANNO),
            "barra_anni": lim / (OMEGA_BARRA[1] * KMS_KPC_IN_RAD_ANNO),
            "incertezza_angolo_gradi": INCERTEZZA_ANGOLO_GRADI,
            "omega_bracci_km_s_kpc": list(OMEGA_BRACCI), "omega_barra_km_s_kpc": list(OMEGA_BARRA),
            "barra": BARRA_WEGG2015, "estensione_bracci_gradi": ESTENSIONE_BRACCI_GRADI,
            "bracci": {k: list(v) for k, v in BRACCI_REID2019.items()},
            "campione": "/api/galassia_struttura.bin",
            "colonne_campione": ["R_kpc", "fi_rad", "z_kpc", "componente", "peso", "omega_rad_anno"]}


_struttura = None


def struttura_binario() -> bytes:
    global _struttura
    if _struttura is None:
        _struttura = campione_struttura().tobytes()
    return _struttura
