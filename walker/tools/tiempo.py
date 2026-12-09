"""Tiempo del mundo: calendarios, vigencia de hechos, estado en un año y anacronismos (WALKER.md §9).

Todo se guarda en años absolutos enteros. Las reglas de anacronismo son código determinista.
"""

from __future__ import annotations

import re
from typing import Any

from walker.schemas import Hallazgo
from walker.tools.canon import VistaCanon

MARGEN_FILIACION = 12  # años mínimos entre progenitor e hijo (advertencia si es menor)
_RE_FECHA = re.compile(r"^\s*(?:a[ñn]o\s+)?(-?\d+)\s*([A-Za-zÁÉÍÓÚÑáéíóúñ.]*)\s*$")


class ErrorFecha(ValueError):
    pass


class Calendario:
    """Traduce años absolutos a la notación del mundo. Sin definición, los años son enteros."""

    def __init__(self, definicion: dict[str, Any] | None):
        self.definicion = definicion or {}
        self.eras: list[dict[str, Any]] = sorted(self.definicion.get("eras", []),
                                                 key=lambda e: e["inicio_absoluto"])

    def era_en(self, anio: int) -> dict[str, Any] | None:
        for era in self.eras:
            fin = era.get("fin_absoluto")
            if era["inicio_absoluto"] <= anio and (fin is None or anio < fin):
                return era
        return None

    def a_absoluto(self, texto: str | int) -> int:
        if isinstance(texto, int):
            return texto
        m = _RE_FECHA.match(str(texto))
        if not m:
            raise ErrorFecha(f"No entiendo la fecha '{texto}'. Usa '312 TC' o un año entero.")
        numero, abrev = int(m.group(1)), m.group(2).strip(".").upper()
        if not abrev:
            return numero
        for era in self.eras:
            if era.get("abrev", "").upper() == abrev:
                return era["inicio_absoluto"] + numero
        conocidas = ", ".join(e.get("abrev", "?") for e in self.eras) or "ninguna"
        raise ErrorFecha(f"Era desconocida '{abrev}' (eras del mundo: {conocidas}).")

    def a_calendario(self, anio: int | None) -> str:
        if anio is None:
            return "—"
        era = self.era_en(anio)
        if not era:
            return str(anio)
        return f"{anio - era['inicio_absoluto']} {era.get('abrev', '')}".strip()


def calendario_de(vista: VistaCanon) -> Calendario:
    return Calendario(vista.calendario)


# ─────────────────────────────────────────────────────────────────────────────
# Vigencia y consultas temporales
# ─────────────────────────────────────────────────────────────────────────────


def vigente(hecho: dict[str, Any], anio: int) -> bool:
    desde, hasta = hecho.get("valido_desde"), hecho.get("valido_hasta")
    return (desde is None or desde <= anio) and (hasta is None or anio <= hasta)


def existe_en(entidad: dict[str, Any], anio: int) -> bool:
    nace, muere = entidad.get("nace_en"), entidad.get("muere_en")
    return (nace is None or nace <= anio) and (muere is None or anio <= muere)


def estado_en(vista: VistaCanon, entidad_id: str, anio: int) -> dict[str, Any]:
    """Ficha de una entidad en un año: si existe, su edad, hechos vigentes y eventos ya ocurridos."""
    e = vista.entidades.get(entidad_id)
    if e is None:
        return {"entidad": None, "error": f"No existe la entidad '{entidad_id}'."}
    hechos = [h for h in vista.hechos_de(entidad_id) if vigente(h, anio)]
    eventos = [p for p in vista.participaciones(entidad_id) if p["anio"] <= anio]
    return {
        "entidad": e,
        "anio": anio,
        "fecha": calendario_de(vista).a_calendario(anio),
        "existe": existe_en(e, anio),
        "edad": anio - e["nace_en"] if e.get("nace_en") is not None and anio >= e["nace_en"] else None,
        "hechos": sorted(hechos, key=lambda h: (h["predicado"], h["id"])),
        "eventos": eventos,
    }


def lugares_contenidos(vista: VistaCanon, lugar_id: str) -> set[str]:
    """`lugar_id` y todo lo que está `ubicado_en` él, recursivamente."""
    contenidos = {lugar_id}
    cambio = True
    while cambio:
        cambio = False
        for h in vista.hechos.values():
            if h["predicado"] == "ubicado_en" and h["objeto_id"] in contenidos and h["sujeto_id"] not in contenidos:
                contenidos.add(h["sujeto_id"])
                cambio = True
    return contenidos


def linea_tiempo(
    vista: VistaCanon,
    desde: int | None = None,
    hasta: int | None = None,
    *,
    entidad_id: str | None = None,
    lugar_id: str | None = None,
    tipo: str | None = None,
) -> list[dict[str, Any]]:
    cal = calendario_de(vista)
    lugares = lugares_contenidos(vista, lugar_id) if lugar_id else None
    salida = []
    for ev in vista.eventos.values():
        ent = vista.entidades.get(ev["entidad_id"])
        if ent is None:
            continue
        inicio, fin = ev["anio_inicio"], ev["anio_fin"] if ev["anio_fin"] is not None else ev["anio_inicio"]
        if (desde is not None and fin < desde) or (hasta is not None and inicio > hasta):
            continue
        if tipo and not vista.onto.es_a(ent["tipo"], tipo):
            continue
        actores = {p["entidad_id"] for p in ev["participantes"]} | {a.get("actor") for a in ev["acciones"]}
        if entidad_id and entidad_id not in actores and ev["lugar_id"] != entidad_id:
            continue
        if lugares is not None and ev["lugar_id"] not in lugares:
            continue
        salida.append({
            "id": ev["entidad_id"], "nombre": ent["nombre"], "tipo": ent["tipo"], "resumen": ent["resumen"],
            "anio_inicio": inicio, "anio_fin": ev["anio_fin"], "fecha": cal.a_calendario(inicio),
            "lugar_id": ev["lugar_id"], "escala": ev["escala"], "participantes": ev["participantes"],
            "causas": ev["causas"],
        })
    return sorted(salida, key=lambda e: (e["anio_inicio"], e["id"]))


# ─────────────────────────────────────────────────────────────────────────────
# Anacronismos
# ─────────────────────────────────────────────────────────────────────────────


def _es_temporal(vista: VistaCanon, eid: str) -> bool:
    tipo = vista.tipo_de(eid)
    return bool(tipo and tipo in vista.onto.tipos and vista.onto.tipos[tipo].temporal)


def anacronismos(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    """Reglas de §9 sobre el estado `vista`. Con `ids_tocados`, solo hallazgos que involucren esos ids."""
    cal = calendario_de(vista)
    f = cal.a_calendario
    hallazgos: list[Hallazgo] = []

    def agregar(descripcion: str, afecta: list[str], cita: str | None = None, sev: str = "error") -> None:
        if ids_tocados is None or any(a in ids_tocados for a in afecta) or (cita and cita in ids_tocados):
            hallazgos.append(Hallazgo(severidad=sev, tipo="anacronismo", descripcion=descripcion,
                                      afecta=afecta, regla_o_hecho=cita))

    # 1. Intervalos imposibles
    for e in vista.entidades.values():
        if e.get("nace_en") is not None and e.get("muere_en") is not None and e["muere_en"] < e["nace_en"]:
            agregar(f"{e['nombre']} termina ({f(e['muere_en'])}) antes de empezar ({f(e['nace_en'])}).", [e["id"]])
    for h in vista.hechos.values():
        if h["valido_desde"] is not None and h["valido_hasta"] is not None and h["valido_hasta"] < h["valido_desde"]:
            agregar(f"El hecho {h['id']} ({h['predicado']}) termina en {f(h['valido_hasta'])}, antes de empezar "
                    f"en {f(h['valido_desde'])}.", [h["sujeto_id"], *([h["objeto_id"]] if h["objeto_id"] else [])],
                    h["id"])
    for ev in vista.eventos.values():
        if ev["anio_fin"] is not None and ev["anio_fin"] < ev["anio_inicio"]:
            agregar(f"El evento {ev['entidad_id']} termina antes de empezar.", [ev["entidad_id"]])

    # 2. Participación fuera de la vida de la entidad
    for ev in vista.eventos.values():
        anio = ev["anio_inicio"]
        nombre_ev = vista.nombre(ev["entidad_id"])
        actores = [(p["entidad_id"], p["rol"]) for p in ev["participantes"]]
        actores += [(a["actor"], "actor") for a in ev["acciones"] if a.get("actor")]
        for eid, rol in dict.fromkeys(actores):
            e = vista.entidades.get(eid)
            if e is None or not _es_temporal(vista, eid):
                continue
            if e.get("nace_en") is not None and anio < e["nace_en"]:
                agregar(f"{e['nombre']} participa ({rol}) en «{nombre_ev}» en {f(anio)}, pero aún no existía "
                        f"(desde {f(e['nace_en'])}).", [eid, ev["entidad_id"]])
            elif e.get("muere_en") is not None and anio > e["muere_en"] and rol not in ("victima_postuma", "memoria"):
                agregar(f"{e['nombre']} participa ({rol}) en «{nombre_ev}» en {f(anio)}, pero ya no existía "
                        f"(hasta {f(e['muere_en'])}).", [eid, ev["entidad_id"]])

    # 3. Hechos fuera de la vida de sujeto u objeto
    for h in vista.hechos.values():
        for rol_id in ("sujeto_id", "objeto_id"):
            eid = h.get(rol_id)
            e = vista.entidades.get(eid) if eid else None
            if e is None or not _es_temporal(vista, eid):
                continue
            afecta = [h["sujeto_id"], *([h["objeto_id"]] if h["objeto_id"] else [])]
            if h["valido_desde"] is not None and e.get("nace_en") is not None and h["valido_desde"] < e["nace_en"]:
                agregar(f"El hecho {h['id']} ({vista.nombre(h['sujeto_id'])} {h['predicado']} "
                        f"{vista.nombre(h['objeto_id']) if h['objeto_id'] else h['valor']}) empieza en "
                        f"{f(h['valido_desde'])}, antes de que exista {e['nombre']} ({f(e['nace_en'])}).",
                        afecta, h["id"])
            if h["valido_desde"] is not None and e.get("muere_en") is not None:
                fin = h["valido_hasta"]
                if fin is None or fin > e["muere_en"]:
                    hasta = "sin fecha de fin" if fin is None else f"hasta {f(fin)}"
                    agregar(f"El hecho {h['id']} ({vista.nombre(h['sujeto_id'])} {h['predicado']} "
                            f"{vista.nombre(h['objeto_id']) if h['objeto_id'] else h['valor']}) sigue vigente "
                            f"{hasta}, pero {e['nombre']} deja de existir en {f(e['muere_en'])}.", afecta, h["id"])

    # 4. Filiación: un hijo no nace antes que su progenitor
    for h in vista.hechos.values():
        if h["predicado"] not in ("hijo_de", "padre_de") or not h["objeto_id"]:
            continue
        hijo, padre = (h["sujeto_id"], h["objeto_id"]) if h["predicado"] == "hijo_de" else (
            h["objeto_id"], h["sujeto_id"])
        eh, ep = vista.entidades.get(hijo), vista.entidades.get(padre)
        if not eh or not ep or eh.get("nace_en") is None or ep.get("nace_en") is None:
            continue
        diferencia = eh["nace_en"] - ep["nace_en"]
        if diferencia <= 0:
            agregar(f"{eh['nombre']} nace en {f(eh['nace_en'])}, antes que su progenitor {ep['nombre']} "
                    f"({f(ep['nace_en'])}).", [hijo, padre], h["id"])
        elif diferencia < MARGEN_FILIACION:
            agregar(f"{ep['nombre']} tendría {diferencia} años al nacer {eh['nombre']}.", [hijo, padre], h["id"],
                    sev="advertencia")
    return hallazgos
