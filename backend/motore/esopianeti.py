# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Esopianeti confermati (NASA Exoplanet Archive, tabella pscomppars) e loro sistemi simulabili.

Ogni sistema si apre come simulazione a N corpi con REBOUND (IAS15), alla posizione reale
della sua stella nel catalogo del vicinato. Costruzione dei dati pubblicati:
- massa della stella st_mass; masse dei pianeti pl_bmasse (quando l'archivio da' solo
  M sin i, quella: e' una massa minima); un pianeta senza massa e' una particella di prova;
- semiasse dal periodo misurato (terza legge di Keplero con le due masse), altrimenti
  pl_orbsmax; eccentricita' pl_orbeccen (assente: 0); argomento del periastro pl_orblper
  (assente: 90 gradi); inclinazione rispetto al piano del cielo pl_orbincl (assente: 90 gradi);
- longitudine del nodo sul piano del cielo: non misurabile con transiti e velocita' radiali,
  posta a zero per tutti i pianeti;
- fase: dal tempo di transito pl_tranmid (BJD TDB) se pubblicato, con il transito alla
  posizione f = 90 gradi - omega (asse z verso l'osservatore; Winn 2010); altrimenti anomalia
  media nulla alla data di partenza (fase non nota).
"""
import csv
import math
import time

import numpy as np

from . import dati

K_GAUSS2 = 0.01720209895 ** 2           # GM del Sole in UA^3/giorno^2 (costante di Gauss)
TERRA_SU_SOLE = 3.003489614e-6          # massa della Terra / massa del Sole (IAU 2015 B3, DE440)
R_TERRA_KM = 6378.137                   # raggio equatoriale nominale della Terra (IAU 2015 B3)
UA_KM = 149597870.7
GIORNO_S = 86400.0
KM_PER_PC = 648000.0 / math.pi * UA_KM

_sistemi = None


def _n(v):
    try:
        x = float(v)
        return None if math.isnan(x) else x
    except (TypeError, ValueError):
        return None


def sistemi() -> dict:
    """hostname -> {stella: {...}, pianeti: [...]}"""
    global _sistemi
    if _sistemi is None:
        uscita = {}
        for r in csv.DictReader(open(dati.percorso("esopianeti.csv"), encoding="utf-8")):
            s = uscita.setdefault(r["hostname"], {"nome": r["hostname"], "pianeti": [], "stella": {
                "gaia_dr3": (r["gaia_dr3_id"] or "").replace("Gaia DR3 ", "") or None,
                "distanza_pc": _n(r["sy_dist"]), "ra": _n(r["ra"]), "dec": _n(r["dec"]),
                "massa": _n(r["st_mass"]), "raggio": _n(r["st_rad"]), "teff_k": _n(r["st_teff"]),
                "log_lum": _n(r["st_lum"]), "eta_gyr": _n(r["st_age"]), "mag_v": _n(r["sy_vmag"]),
                "n_stelle": _n(r["sy_snum"]),
            }})
            s["pianeti"].append({
                "nome": r["pl_name"], "periodo_g": _n(r["pl_orbper"]), "a_ua": _n(r["pl_orbsmax"]),
                "e": _n(r["pl_orbeccen"]), "i_gradi": _n(r["pl_orbincl"]), "omega_gradi": _n(r["pl_orblper"]),
                "massa_terre": _n(r["pl_bmasse"]), "tipo_massa": r["pl_bmassprov"] or None,
                "raggio_terre": _n(r["pl_rade"]), "transito_bjd": _n(r["pl_tranmid"]),
                "scoperta": _n(r["disc_year"]), "metodo": r["discoverymethod"] or None,
                "riferimento": _riferimento(r["pl_orbper_reflink"]),
            })
        for s in uscita.values():
            s["pianeti"].sort(key=lambda p: p["periodo_g"] if p["periodo_g"] else (p["a_ua"] or 1e9) * 1e3)
        _sistemi = uscita
    return _sistemi


def _riferimento(link: str):
    """Dal link HTML dell'archivio: testo e indirizzo del riferimento."""
    if not link:
        return None
    import re
    href = re.search(r"href=([^ >]+)", link)
    testo = re.sub(r"<[^>]+>", "", link).strip()
    return {"testo": testo, "url": href.group(1) if href else None}


def collega(vicinato):
    """Associa ogni sistema a una stella del catalogo; aggiunge le stelle oltre i 100 pc."""
    for nome, s in sistemi().items():
        st = s["stella"]
        i = vicinato.indice_gaia.get(int(st["gaia_dr3"])) if st["gaia_dr3"] else None
        if i is None:
            if st["ra"] is None or st["dec"] is None or not st["distanza_pc"]:
                s["indice"] = None
                continue
            i = vicinato.aggiungi(st["ra"], st["dec"], st["distanza_pc"],
                                  st["mag_v"] if st["mag_v"] is not None else math.nan,
                                  st["teff_k"] if st["teff_k"] is not None else math.nan, nome)
        s["indice"] = i
        vicinato.sistemi_di[i] = nome


def _anomalia_media_da_vera(f, e):
    E = 2.0 * math.atan2(math.sqrt(1 - e) * math.sin(f / 2), math.sqrt(1 + e) * math.cos(f / 2))
    return E - e * math.sin(E)


class SimulazioneSistema:
    """Un sistema planetario extrasolare dal vivo: stessa interfaccia di Simulazione."""

    def __init__(self, nome: str, jd_tdb: float, vicinato):
        import rebound
        s = sistemi().get(nome)
        if s is None or s.get("indice") is None:
            raise ValueError("sistema_sconosciuto")
        st = s["stella"]
        if not st["massa"]:
            raise ValueError("sistema_senza_massa_stellare")
        self.nome = nome
        self.dati = s
        self.jd0 = float(jd_tdb)
        self.con_satelliti = False
        self.effetti = {"relativita": "nessuna", "schiacciamento": False, "maree": False}
        self.modifiche = {}
        self.eventi = []
        self.secondi_calcolo = 0.0
        # posizione della stella (km, eclittica) e terna del cielo: z dalla stella verso il Sole
        self.pos_stella_km = np.array(vicinato.pos_pc[s["indice"]]) * KM_PER_PC
        z = -self.pos_stella_km / np.linalg.norm(self.pos_stella_km)
        x = np.cross([0.0, 0.0, 1.0], z)
        x /= np.linalg.norm(x)
        self.terna = np.column_stack([x, np.cross(z, x), z])   # dal sistema del cielo all'eclittica
        self.id_stella = f"eso:{nome}"
        self.r_stella_km = (st["raggio"] or 1.0) * 695700.0

        sim = rebound.Simulation()
        sim.G = 1.0
        sim.integrator = "ias15"
        m_st = st["massa"] * K_GAUSS2
        sim.add(m=m_st)
        sim.particles[0].name = self.id_stella
        self.pianeti = []
        self.esclusi = []
        for p in s["pianeti"]:
            m = (p["massa_terre"] or 0.0) * TERRA_SU_SOLE * K_GAUSS2
            if p["periodo_g"]:
                n = 2 * math.pi / p["periodo_g"]
                a = ((m_st + m) / n ** 2) ** (1 / 3)
            elif p["a_ua"]:
                a = p["a_ua"]
            else:
                self.esclusi.append(p["nome"])
                continue
            e = min(p["e"] or 0.0, 0.99)
            w = math.radians(p["omega_gradi"] if p["omega_gradi"] is not None else 90.0)
            inc = math.radians(p["i_gradi"] if p["i_gradi"] is not None else 90.0)
            if p["transito_bjd"]:
                n = math.sqrt((m_st + m) / a ** 3)
                M_tr = _anomalia_media_da_vera(math.pi / 2 - w, e)
                M = M_tr + n * (self.jd0 - p["transito_bjd"])
            else:
                M = 0.0
            sim.add(m=m, a=a, e=e, inc=inc, omega=w, Omega=0.0, M=M % (2 * math.pi), primary=sim.particles[0])
            sim.particles[-1].name = f"eso:{p['nome']}"
            self.pianeti.append(p)
        if not self.pianeti:
            raise ValueError("sistema_senza_orbite")
        sim.move_to_com()
        self.sim = sim
        self.energia0 = sim.energy()
        self.raggi_km = {self.id_stella: self.r_stella_km}
        for p in self.pianeti:
            self.raggi_km[f"eso:{p['nome']}"] = (p["raggio_terre"] or 1.0) * R_TERRA_KM

    @property
    def ids(self):
        return [p.name for p in self.sim.particles]

    @property
    def jd_tdb(self):
        return self.jd0 + self.sim.t

    def avanza(self, giorni: float) -> float:
        if giorni == 0:
            return 0.0
        inizio = time.perf_counter()
        self.sim.dt = abs(self.sim.dt) if giorni > 0 else -abs(self.sim.dt)
        self.sim.integrate(self.sim.t + giorni)
        durata = time.perf_counter() - inizio
        self.secondi_calcolo += durata
        return durata

    def catalogo(self) -> list:
        """Voci per l'interfaccia, come quelle dei corpi del Sistema Solare."""
        st = self.dati["stella"]
        voci = [{"id": self.id_stella, "nome": self.nome, "tipo": "stella", "padre": None,
                 "r_eq": self.r_stella_km, "teff_k": st["teff_k"], "esterno": True}]
        for p in self.pianeti:
            voci.append({"id": f"eso:{p['nome']}", "nome": p["nome"], "tipo": "pianeta", "padre": self.id_stella,
                         "r_eq": self.raggi_km[f"eso:{p['nome']}"], "esterno": True, "archivio": p})
        return voci

    def stato(self) -> dict:
        from . import effemeridi, orbite
        ps = self.sim.particles
        stella = ps[0]
        uscita = []
        Z = self.terna[:, 2].tolist()
        for p in ps:
            pos = self.pos_stella_km + self.terna @ ((np.array(p.xyz) - np.array(stella.xyz)) * UA_KM)
            vel = self.terna @ (np.array(p.vxyz) * UA_KM / GIORNO_S)
            voce = {"id": p.name, "pos_km": pos.tolist(), "vel_km_s": vel.tolist(), "polo_versore": Z,
                    "assi": {"x": self.terna[:, 0].tolist(), "y": self.terna[:, 1].tolist(), "z": Z},
                    "baricentro": False, "gm": p.m / K_GAUSS2 * 132712440041.279419,
                    "raggio_km": self.raggi_km[p.name], "modificato": False}
            if p is not stella:
                r = (np.array(p.xyz) - np.array(stella.xyz)) * UA_KM
                v = (np.array(p.vxyz) - np.array(stella.vxyz)) * UA_KM / GIORNO_S
                gm = (p.m + stella.m) / K_GAUSS2 * 132712440041.279419
                voce["orbita"] = orbite.descrizione(orbite.elementi(r, v, gm), "cielo")
            uscita.append(voce)
        e = self.sim.energy()
        return {
            "jd_tdb": self.jd_tdb, "data_utc": effemeridi.jd_a_iso(self.jd_tdb), "anno": effemeridi.anno(self.jd_tdb),
            "regime": "sistema", "sistema_esterno": self.nome, "sistema": effemeridi.SISTEMA, "corpi": uscita,
            "integratore": "IAS15", "n_corpi": self.sim.N, "con_satelliti": False, "effetti": self.effetti,
            "modifiche": {}, "eventi": [], "dissipativo": False,
            "errore_energia": abs((e - self.energia0) / self.energia0) if self.energia0 else 0.0,
            "dentro_de440": True, "esclusi": self.esclusi,
        }
