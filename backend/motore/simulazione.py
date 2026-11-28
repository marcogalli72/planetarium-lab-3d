# Planetarium Lab 3D (PL3D). Copyright (C) 2026 Marco Galli (ORCID 0009-0000-2569-1168), Hit It Off.
# Licenza GPL-3.0 con termini aggiuntivi (sezione 7): vedi LICENSE e TERMINI_AGGIUNTIVI.md.
"""Simulazione a N corpi con REBOUND (Rein e Liu 2012), integratore IAS15
(Rein e Spiegel 2015): passo adattivo, errore al livello della precisione di macchina.

Unita' interne: UA, giorni, GM in UA^3/giorno^2 (con G = 1 la massa di ogni particella
e' il suo GM). Sistema interno: ICRF con origine nel baricentro del Sistema Solare.
Le uscite sono in km e km/s nel sistema eclittico J2000, come il resto del protocollo.

Fisica: gravita' fra tutti i corpi piu' gli effetti di fisica.py (relativita', J2 e J4,
maree). Collisioni rilevate lungo il passo ("line") e risolte
come fusione anelastica che conserva massa e quantita' di moto.

Esperimenti: modifiche di massa, raggio e orbita applicate all'istante di partenza.
Non inclusi: asteroidi e fascia di Kuiper (presenti in DE440).
"""
import math
import time

import numpy as np
import rebound

from . import corpi, effemeridi, fisica, orbite, poli, satelliti

UA_KM = 149597870.7
GIORNO_S = 86400.0
GM_CONV = GIORNO_S ** 2 / UA_KM ** 3          # km^3/s^2 -> UA^3/giorno^2
VEL_CONV = UA_KM / GIORNO_S                    # UA/giorno -> km/s

SISTEMI_CON_SATELLITI = tuple(satelliti.SISTEMI)

LIMITI = {"massa": (0.0, 1e6), "raggio": (1e-3, 1e3), "e": (0.0, 0.99), "i_gradi": (0.0, 180.0)}


def _vettori_de440(id_corpo: str, jd_tdb: float):
    t = effemeridi._ts.tdb_jd(jd_tdb)
    s = effemeridi._eph[corpi.PER_ID[id_corpo]["efem"]].at(t)
    return np.array(s.position.km), np.array(s.velocity.km_per_s)


def modifiche_valide(modifiche: dict | None) -> dict:
    """Controlla le modifiche ricevute dall'interfaccia o da uno scenario."""
    uscita = {}
    for id_corpo, m in (modifiche or {}).items():
        if id_corpo not in corpi.PER_ID_TUTTI or not isinstance(m, dict):
            raise ValueError("modifica_non_valida")
        voce = {}
        for campo in ("massa", "raggio"):
            if m.get(campo) is not None:
                v = float(m[campo])
                lo, hi = LIMITI[campo]
                if not lo <= v <= hi:
                    raise ValueError("modifica_non_valida")
                voce[campo] = v
        if m.get("orbita"):
            if not corpi.PER_ID_TUTTI[id_corpo]["padre"]:
                raise ValueError("modifica_non_valida")
            o = {}
            for campo in ("a_km", "e", "i_gradi"):
                if m["orbita"].get(campo) is not None:
                    o[campo] = float(m["orbita"][campo])
            if "a_km" in o and not o["a_km"] > 0:
                raise ValueError("modifica_non_valida")
            for campo in ("e", "i_gradi"):
                if campo in o and not LIMITI[campo][0] <= o[campo] <= LIMITI[campo][1]:
                    raise ValueError("modifica_non_valida")
            if o:
                voce["orbita"] = o
        if voce:
            uscita[id_corpo] = voce
    return uscita


class Simulazione:
    def __init__(self, jd_tdb: float, con_satelliti: bool, effetti: dict | None = None,
                 modifiche: dict | None = None, stella=None, stati: list | None = None,
                 eventi: list | None = None):
        """stella: evoluzione.Stella, se il Sole segue una traccia diversa da quella di oggi.
        stati: partenza da stati espliciti (ritorno dal regime secolare) invece che da DE440;
        le modifiche sono gia' contenute negli stati e restano solo come descrizione."""
        self.jd0 = float(jd_tdb)
        self.con_satelliti = con_satelliti
        self.effetti = fisica.effetti_validi(effetti, con_satelliti)
        self.modifiche = modifiche_valide(modifiche)
        self.sim = rebound.Simulation()
        self.sim.G = 1.0
        self.sim.integrator = "ias15"
        self.baricentri = set()
        self.raggi_km = {}
        self.eventi = list(eventi or [])
        if stati is not None:
            for s in stati:
                self._aggiungi(s["id"], s["gm"], np.array(s["pos_km"]), np.array(s["vel_km_s"]))
                self.raggi_km[s["id"]] = s["raggio_km"]
                self.sim.particles[-1].r = s["raggio_km"] / UA_KM
                if s.get("baricentro"):
                    self.baricentri.add(s["id"])
        stati_sat = satelliti.stati_relativi(self.jd0) if con_satelliti and stati is None else None

        for c in (corpi.CORPI if stati is None else []):
            pos, vel = _vettori_de440(c["id"], self.jd0)
            if c["id"] in SISTEMI_CON_SATELLITI and con_satelliti:
                # pianeta e satelliti posti attorno al baricentro DE440 del sistema
                gm_pianeta = c["gm_sistema"] - satelliti.gm_satelliti_di(c["id"])
                rel = stati_sat[c["id"]]
                self._aggiungi(c["id"], gm_pianeta, pos + rel["pos_km"], vel + rel["vel_km_s"])
                for sid, _, padre, gm, *_ in satelliti.SATELLITI:
                    if padre == c["id"]:
                        r = stati_sat[sid]
                        self._aggiungi(sid, gm, pos + r["pos_km"], vel + r["vel_km_s"])
            else:
                gm = c["gm_sistema"] or c["gm"]
                if c["baricentro"]:
                    self.baricentri.add(c["id"])
                self._aggiungi(c["id"], gm, pos, vel)

        if stati is None:
            if stella is not None and not stella.predefinita:
                self._applica_stella(stella)
            self._applica_modifiche()

        # Nessuno spostamento sul centro di massa: si resta nel sistema baricentrico DE440,
        # cosi' le posizioni sono confrontabili direttamente con le effemeridi.
        indice = {sid: (i, sid in self.baricentri) for i, sid in enumerate(self.ids)}
        self.fx = fisica.Effetti(
            self.sim, indice, self.jd0, self.effetti,
            raggi_km=self.raggi_km,
            fattori_raggio={k: v["raggio"] for k, v in self.modifiche.items() if "raggio" in v},
            rotazioni_h={c["id"]: c["rot_h"] for c in corpi.CORPI},
        )
        self.sim.collision = "line"
        self._risolvi = self._fusione            # riferimento conservato: REBOUND chiama Python
        self.sim.collision_resolve = self._risolvi
        self.iniziale = self._istantanea()
        self.energia0 = self.fx.energia()
        self.secondi_calcolo = 0.0

    # ---------- costruzione ----------
    def _aggiungi(self, id_corpo, gm_km, pos_km, vel_km_s):
        c = corpi.PER_ID_TUTTI[id_corpo]
        raggio = c["r_eq"]
        self.sim.add(m=gm_km * GM_CONV, r=raggio / UA_KM,
                     x=pos_km[0] / UA_KM, y=pos_km[1] / UA_KM, z=pos_km[2] / UA_KM,
                     vx=vel_km_s[0] / VEL_CONV, vy=vel_km_s[1] / VEL_CONV, vz=vel_km_s[2] / VEL_CONV)
        self.sim.particles[-1].name = id_corpo
        self.raggi_km[id_corpo] = raggio

    @property
    def ids(self) -> list:
        return [p.name for p in self.sim.particles]

    def particella(self, id_corpo):
        try:
            return self.sim.particles[id_corpo]
        except (rebound.ParticleNotFound, KeyError, ValueError):
            return None

    def _figli(self, id_corpo):
        return [sid for sid in self.ids if corpi.PER_ID_TUTTI[sid]["padre"] == id_corpo]

    def _applica_modifiche(self):
        for id_corpo, m in self.modifiche.items():
            p = self.particella(id_corpo)
            if p is None:
                continue  # satellite non presente (simulazione senza satelliti)
            if "massa" in m:
                p.m *= m["massa"]
            if "raggio" in m:
                self.raggi_km[id_corpo] *= m["raggio"]
                p.r = self.raggi_km[id_corpo] / UA_KM
        # le orbite dopo le masse: gli elementi dipendono dalla massa del sistema
        for id_corpo, m in self.modifiche.items():
            if "orbita" in m and self.particella(id_corpo) is not None:
                self._cambia_orbita(id_corpo, m["orbita"])

    def _applica_stella(self, stella):
        """Sole con massa e raggio della traccia scelta alla data di partenza."""
        from .evoluzione import R_SOLE_KM
        p = self.particella("sole")
        eta = stella.eta_da_jd(self.jd0)
        p.m *= stella.fattore_gm(eta)
        self.raggi_km["sole"] = stella.valori(eta)["raggio"] * R_SOLE_KM
        p.r = self.raggi_km["sole"] / UA_KM

    def stati_correnti(self) -> list:
        """Stati attuali (ICRF, km, km/s) per passare al regime secolare e ritorno."""
        return [{"id": sid, "gm": p.m / GM_CONV, "raggio_km": self.raggi_km[sid],
                 "pos_km": (np.array(p.xyz) * UA_KM).tolist(), "vel_km_s": (np.array(p.vxyz) * VEL_CONV).tolist(),
                 "baricentro": sid in self.baricentri}
                for sid, p in zip(self.ids, self.sim.particles)]

    def _relativo(self, id_corpo):
        """Stato relativo al padre nel sistema del piano di riferimento, e GM totale."""
        padre = corpi.PER_ID_TUTTI[id_corpo]["padre"]
        p, q = self.particella(id_corpo), self.particella(padre)
        if p is None or q is None:
            return None
        M, piano = orbite.matrice_piano(id_corpo, padre, self.jd_tdb)
        r = M @ ((np.array(p.xyz) - np.array(q.xyz)) * UA_KM)
        v = M @ ((np.array(p.vxyz) - np.array(q.vxyz)) * VEL_CONV)
        return r, v, (p.m + q.m) / GM_CONV, M, piano

    def _cambia_orbita(self, id_corpo, nuova):
        rel = self._relativo(id_corpo)
        if rel is None:
            return
        r, v, gm, M, _ = rel
        el = orbite.elementi(r, v, gm)
        if el is None:
            raise ValueError("orbita_non_legata")
        if "a_km" in nuova:
            el["a_km"] = nuova["a_km"]
        if "e" in nuova:
            el["e"] = nuova["e"]
        if "i_gradi" in nuova:
            el["i"] = math.radians(nuova["i_gradi"])
        r2, v2 = orbite.stato(el, gm)
        dr = M.T @ (r2 - r) / UA_KM
        dv = M.T @ (v2 - v) / VEL_CONV
        # il corpo porta con se' i propri satelliti
        for sid in [id_corpo] + self._figli(id_corpo):
            p = self.particella(sid)
            p.x, p.y, p.z = p.x + dr[0], p.y + dr[1], p.z + dr[2]
            p.vx, p.vy, p.vz = p.vx + dv[0], p.vy + dv[1], p.vz + dv[2]

    def _istantanea(self):
        """Stato iniziale completo (dopo le modifiche), per l'esportazione in Python."""
        return [{"id": sid, "m": p.m, "r": p.r, "xyz": list(p.xyz), "vxyz": list(p.vxyz)}
                for sid, p in zip(self.ids, self.sim.particles)]

    # ---------- collisioni ----------
    def _fusione(self, sim_puntatore, collisione):
        """Fusione anelastica: conserva massa e quantita' di moto; volume sommato."""
        sim = sim_puntatore.contents
        a, b = sim.particles[collisione.p1], sim.particles[collisione.p2]
        tieni, togli, codice = (a, b, 2) if a.m >= b.m else (b, a, 1)
        m = tieni.m + togli.m
        if m > 0:
            for k in ("x", "y", "z", "vx", "vy", "vz"):
                setattr(tieni, k, (getattr(tieni, k) * tieni.m + getattr(togli, k) * togli.m) / m)
        tieni.r = (tieni.r ** 3 + togli.r ** 3) ** (1 / 3)
        tieni.m = m
        id_tieni, id_togli = tieni.name, togli.name
        self.raggi_km[id_tieni] = tieni.r * UA_KM
        self.eventi.append({"tipo": "collisione", "jd_tdb": self.jd0 + sim.t,
                            "corpo": id_tieni, "assorbito": id_togli})
        self._energia_da_ricalcolare = True
        return codice

    # ---------- dinamica ----------
    @property
    def jd_tdb(self) -> float:
        return self.jd0 + self.sim.t

    def avanza(self, giorni: float):
        """Integra di 'giorni' (anche negativi). Restituisce i secondi di calcolo usati."""
        if giorni == 0:
            return 0.0
        inizio = time.perf_counter()
        self.sim.dt = abs(self.sim.dt) if giorni > 0 else -abs(self.sim.dt)
        self._energia_da_ricalcolare = False
        self.sim.integrate(self.sim.t + giorni)
        if self._energia_da_ricalcolare:
            # dopo una fusione l'energia cambia davvero: l'errore si misura da qui
            self.energia0 = self.fx.energia()
        durata = time.perf_counter() - inizio
        self.secondi_calcolo += durata
        return durata

    def errore_energia(self) -> float:
        return abs((self.fx.energia() - self.energia0) / self.energia0)

    def posizioni_icrf_km(self) -> dict:
        return {sid: np.array(p.xyz) * UA_KM for sid, p in zip(self.ids, self.sim.particles)}

    def stato(self) -> dict:
        jd = self.jd_tdb
        M = effemeridi.ICRF_A_ECLITTICA
        uscita = []
        assi_cache = {}
        for sid, p in zip(self.ids, self.sim.particles):
            pos = M @ (np.array(p.xyz) * UA_KM)
            vel = M @ (np.array(p.vxyz) * VEL_CONV)
            id_assi = sid if sid in poli.MODELLI else corpi.PER_ID_TUTTI[sid]["padre"]
            if id_assi not in assi_cache:
                assi_cache[id_assi] = [(M @ np.array(a)).tolist() for a in poli.assi(id_assi, jd)]
            X, Y, Z = assi_cache[id_assi]
            voce = {
                "id": sid, "pos_km": pos.tolist(), "vel_km_s": vel.tolist(),
                "polo_versore": Z, "assi": {"x": X, "y": Y, "z": Z},
                "baricentro": sid in self.baricentri,
                "gm": p.m / GM_CONV, "raggio_km": self.raggi_km[sid],
                "modificato": sid in self.modifiche or any(e["corpo"] == sid and e["tipo"] == "collisione" for e in self.eventi),
            }
            if corpi.PER_ID_TUTTI[sid]["padre"]:
                rel = self._relativo(sid)
                voce["orbita"] = orbite.descrizione(orbite.elementi(*rel[:3]), rel[4]) if rel else None
            uscita.append(voce)
        inizio, fine = effemeridi.intervallo()
        return {
            "jd_tdb": jd,
            "data_utc": effemeridi.jd_a_iso(jd),
            "anno": effemeridi.anno(jd),
            "regime": "n_corpi",
            "sistema": effemeridi.SISTEMA,
            "corpi": uscita,
            "integratore": "IAS15",
            "n_corpi": self.sim.N,
            "con_satelliti": self.con_satelliti,
            "effetti": self.effetti,
            "modifiche": self.modifiche,
            "eventi": self.eventi,
            "dissipativo": self.fx.dissipativi,
            "errore_energia": self.errore_energia(),
            "dentro_de440": inizio <= jd <= fine,
        }
