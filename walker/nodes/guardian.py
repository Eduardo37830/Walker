"""Guardián: contradicciones estructurales (código) + semánticas (LLM, solo advertencias)."""

from __future__ import annotations

import json
import logging
import re

from walker.config import get_settings
from walker.llm import ErrorLLM
from walker.nodes.comun import (
    emitir,
    hallazgos,
    instrumentado,
    llm,
    nota,
    prompt,
    resumen_cambio,
    simular_estado,
    vista_de,
)
from walker.nodes.consultar import contexto_de
from walker.schemas import Hallazgo
from walker.state import EstadoWalker
from walker.tools.conflictos import buscar_conflictos

log = logging.getLogger(__name__)

CITA_EN_CONTEXTO = re.compile(r"\[[EHL]:([A-Za-z0-9_-]+)\]")


def esquema_semantico(citables: list[str]) -> dict:
    """`cita` solo admite ids que el modelo tiene delante: sin cita verificable no hay hallazgo."""
    return {
        "type": "object",
        "properties": {"contradicciones": {"type": "array", "maxItems": 4, "items": {
            "type": "object",
            "properties": {"descripcion": {"type": "string", "maxLength": 240},
                           "afecta": {"type": "array", "items": {"type": "string"}},
                           "cita": {"type": "string", "enum": citables}},
            "required": ["descripcion", "afecta", "cita"], "additionalProperties": False}}},
        "required": ["contradicciones"],
        "additionalProperties": False,
    }


def citables_de(contexto: str, existentes: list[str], vista) -> list[str]:
    ids = dict.fromkeys([*existentes, *CITA_EN_CONTEXTO.findall(contexto)])
    return [i for i in ids if i in vista.hechos or i in vista.leyes or i in vista.entidades]


def describir_propuesta(cambios: list[dict]) -> str:
    """Cada cambio con sus datos (el texto nuevo es justo lo que el código no puede comparar)."""
    lineas = []
    for c in cambios:
        datos = {k: v for k, v in c["datos"].items() if v not in (None, [], {}, "")}
        lineas.append(f"- {resumen_cambio(c)} ({c.get('motivo', '')}): "
                      f"{json.dumps(datos, ensure_ascii=False)[:500]}")
    return "\n".join(lineas)


def revision_semantica(s: EstadoWalker, ids: list[str]) -> list[Hallazgo]:
    """El LLM compara la propuesta con el canon PREVIO de lo tocado. Solo produce advertencias."""
    if not get_settings().guardian_semantico or s.get("mundo_nuevo"):
        return []
    vista = vista_de(s)
    existentes = [i for i in ids if i in vista.entidades][:8]
    if not existentes:
        return []
    contexto = "\n\n".join(c["texto"] for c in contexto_de(vista, existentes))
    propuesta = describir_propuesta(s.get("propuesta") or [])
    try:
        datos = llm().estructurado("control", esquema_semantico(citables_de(contexto, existentes, vista)),
                                   [("system", prompt("guardian", contexto=contexto, propuesta=propuesta)),
                                    ("user", "¿La propuesta contradice el canon?")], nombre="contradicciones")
    except ErrorLLM as e:
        log.warning("revisión semántica omitida: %s", e)
        return []
    salida = []
    for c in datos["contradicciones"]:
        citas = citas_del_canon(c.get("cita"), vista)
        if not citas:  # sin un hecho o entidad concreta que se contradiga, es una impresión, no un hallazgo
            continue
        afecta = [a for a in c["afecta"] if a in vista.entidades] or existentes[:1]
        salida.append(Hallazgo(severidad="advertencia", tipo="contradiccion", descripcion=c["descripcion"],
                               afecta=afecta, regla_o_hecho=citas[0]))
    return salida


def citas_del_canon(cita: str | None, vista) -> list[str]:
    """Ids citados (`H-0001`, `[H:H-0001]`, `[E:nerea]`, `nerea`) que existen de verdad en el canon."""
    if not cita:
        return []
    marcadas = CITA_EN_CONTEXTO.findall(cita)  # «[E:brumaria] Brumaria (isla): …» cita brumaria
    if marcadas:
        return [x for x in dict.fromkeys(marcadas) if x in vista.hechos or x in vista.leyes or x in vista.entidades]
    fichas =[re.sub(r"^\[?(?:[EHL]:)?|\]$", "", t) for t in re.split(r"[\s,;]+", cita.strip()) if t]
    if not fichas or not all(re.fullmatch(r"[A-Za-z0-9_-]+", f) for f in fichas):
        return []  # prosa en lugar de ids: no hay cita verificable
    return [x for x in dict.fromkeys(fichas) if x in vista.hechos or x in vista.leyes or x in vista.entidades]


@instrumentado("guardian")
def nodo(s: EstadoWalker) -> dict:
    sim = simular_estado(s)
    estructurales = buscar_conflictos(sim.vista, sim.ids_tocados)
    nota("guardian", f"Cruzo {len(sim.ids_tocados)} entradas con el canon: "
                     f"{len(estructurales)} conflictos estructurales.")
    semanticas = revision_semantica(s, sim.ids_tocados) if s.get("propuesta") else []
    nuevos = hallazgos(estructurales + semanticas)
    for h in nuevos:
        emitir("hallazgo", **h)
    return {"contradicciones": [*(s.get("contradicciones") or []), *nuevos]}
