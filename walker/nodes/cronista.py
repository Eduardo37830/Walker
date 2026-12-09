"""Cronista: propaga las consecuencias de un suceso (efecto mariposa).

1. Código: cierra los hechos con vigencia de quien deja de existir (muerte, destrucción, disolución).
2. Código: `vecinos_afectados(origen, profundidad)` por el grafo del mundo.
3. LLM (solo si la propuesta ya es válida): de 0 a 3 consecuencias sobre esos vecinos; las que rompen
   el canon se descartan por código y el resto se puede aceptar o descartar en la aprobación.
"""

from __future__ import annotations

import logging

from walker.config import get_settings
from walker.llm import ErrorLLM
from walker.nodes.comun import (
    canon_de,
    describir_mundo,
    emitir,
    instrumentado,
    llm,
    nota,
    prompt,
    resumen_cambio,
    vista_de,
)
from walker.nodes.consultar import contexto_de
from walker.schemas import Cambio
from walker.state import EstadoWalker
from walker.tools.auditoria import revisar_propuesta
from walker.tools.canon import simular
from walker.tools.grafo import vecinos_afectados
from walker.tools.referencias import resolver_ids
from walker.tools.tiempo import calendario_de

log = logging.getLogger(__name__)


def cierres_por_fin(vista_post, ids: list[str]) -> list[dict]:
    """Una consecuencia por entidad que deja de existir: cerrar sus hechos que siguen abiertos."""
    f = calendario_de(vista_post).a_calendario
    salida = []
    for eid in ids:
        e = vista_post.entidades.get(eid)
        if not e or e.get("muere_en") is None:
            continue
        fin = e["muere_en"]
        abiertos = [h for h in vista_post.hechos_de(eid)
                    if h["valido_desde"] is not None and (h["valido_hasta"] is None or h["valido_hasta"] > fin)]
        if not abiertos:
            continue
        cambios = [Cambio(operacion="invalidar", tipo_objeto="hecho", datos={"id": h["id"], "valido_hasta": fin},
                          motivo=f"{e['nombre']} deja de existir en {f(fin)}", propuesto_por="cronista").model_dump()
                   for h in abiertos]
        salida.append({
            "descripcion": f"Al terminar {e['nombre']} en {f(fin)}, dejan de valer {len(abiertos)} hechos "
                           f"({', '.join(h['id'] for h in abiertos)}).",
            "cambios": cambios,
            "afecta": sorted({eid, *[x for h in abiertos for x in (h['sujeto_id'], h['objeto_id']) if x]}),
            "profundidad": 0,
        })
    return salida


def _errores(canon, cambios: list[Cambio]) -> set[str]:
    rev = revisar_propuesta(canon, cambios)
    return {h.descripcion for hs in rev.values() for h in hs if h.severidad == "error"}


@instrumentado("cronista")
def nodo(s: EstadoWalker) -> dict:
    vista = vista_de(s)
    canon = canon_de(s)
    principal = [Cambio(**c) for c in s.get("propuesta") or []]
    sim = simular(canon, principal)
    origen = [i for i in sim.ids_tocados if i in sim.vista.entidades]
    profundidad = get_settings().profundidad_consecuencias
    afectados = vecinos_afectados(sim.vista, origen, profundidad)
    nota("cronista", f"Propago {profundidad} niveles: {len(afectados)} entidades afectadas.")

    consecuencias = cierres_por_fin(sim.vista, origen)
    base = [*principal, *(Cambio(**x) for c in consecuencias for x in c["cambios"])]
    errores_base = _errores(canon, base)
    vecinos = [a["id"] for a in afectados if a["id"] in vista.entidades][:8]
    if errores_base:
        # imaginar sobre una propuesta rota es gastar tiempo: primero se corrige la propuesta
        nota("cronista", "La propuesta aún tiene problemas; dejo las consecuencias imaginadas para después.")
    elif vecinos:
        consecuencias += _imaginar(s, vista, canon, base, afectados, vecinos, profundidad, sim)

    for i, c in enumerate(consecuencias):
        c["indice"] = i
    emitir("consecuencias", origen=origen[0] if origen else None, afectados=afectados, consecuencias=consecuencias)
    return {"consecuencias": consecuencias}


def _imaginar(s: EstadoWalker, vista, canon, base: list[Cambio], afectados: list[dict], vecinos: list[str],
              profundidad: int, sim) -> list[dict]:
    """Consecuencias del LLM. Cada una se valida con la propuesta: las que rompen el canon se descartan."""
    cambio_txt = "\n".join(f"- {resumen_cambio(c)}: {c.get('motivo', '')}" for c in s.get("propuesta") or [])
    esquema_cambios = {**vista.onto.esquema_propuesta()["properties"]["cambios"], "maxItems": 1}
    esquema = {"type": "object", "properties": {"consecuencias": {"type": "array", "maxItems": 2, "items": {
        "type": "object",
        "properties": {"descripcion": {"type": "string", "maxLength": 160},
                       "afecta": {"type": "array", "items": {"type": "string"}},
                       "cambios": esquema_cambios},
        "required": ["descripcion", "afecta", "cambios"], "additionalProperties": False}}},
        "required": ["consecuencias"], "additionalProperties": False}
    try:
        datos = llm().estructurado("creativo", esquema, [
            ("system", prompt("cronista", mundo=describir_mundo(vista), ontologia=vista.onto.resumen_para_prompt(),
                              cambio=cambio_txt, contexto="\n\n".join(
                                  c["texto"] for c in contexto_de(vista, vecinos)))),
            ("user", s.get("pedido") or "")], nombre="consecuencias")
    except (ErrorLLM, ValueError) as e:
        log.warning("consecuencias del LLM omitidas: %s", e)
        nota("cronista", "No pude imaginar consecuencias adicionales; sigo con las obligatorias.")
        return []
    prof = {a["id"]: a["profundidad"] for a in afectados}
    salida, descartadas = [], 0
    for c in datos["consecuencias"]:
        cambios = [Cambio(**{**x, "propuesto_por": "cronista"}).model_dump() for x in c["cambios"]]
        cambios, _ = resolver_ids(cambios, sim.vista)
        if not cambios:
            continue
        if _errores(canon, [*base, *(Cambio(**x) for x in cambios)]):
            descartadas += 1
            continue
        salida.append({"descripcion": c["descripcion"], "cambios": cambios, "afecta": c["afecta"],
                       "profundidad": min((prof.get(a, profundidad) for a in c["afecta"]), default=1)})
    if descartadas:
        plural = descartadas > 1
        nota("cronista", f"Descarto {descartadas} consecuencia{'s' if plural else ''} "
                         f"que rompía{'n' if plural else ''} el canon.")
    return salida
