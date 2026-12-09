"""Arquitecto: convierte el pedido (o la nota de edición, o los hallazgos) en `list[Cambio]` válidos.

La salida estructurada usa el esquema generado desde la ontología del mundo: el modelo no puede
inventar tipos ni predicados. Solo propone; no escribe en el canon.
"""

from __future__ import annotations

from typing import Any

from walker.nodes.comun import (
    canon_de,
    describir_leyes,
    describir_mundo,
    instrumentado,
    llm,
    nota,
    prompt,
    resumen_cambio,
    ultimo_mensaje,
    vista_de,
)
from walker.nodes.consultar import contexto_de, recuperar
from walker.schemas import Cambio
from walker.state import EstadoWalker
from walker.tools.auditoria import podar
from walker.tools.canon import VistaCanon
from walker.tools.referencias import resolver_ids

# un pedido se cumple con pocos cambios; lo que cae en cascada (cerrar hechos, consecuencias) es del cronista
MAX_CAMBIOS = 6


def _correccion(s: EstadoWalker) -> str:
    partes = []
    errs = [h for h in (s.get("contradicciones") or []) + (s.get("violaciones_ley") or [])
            if h["severidad"] == "error"]
    if errs and s.get("propuesta"):
        previa = "\n".join(f"- {resumen_cambio(c)}" for c in s["propuesta"])
        problemas = "\n".join(f"- {h['descripcion']}" for h in errs[:8])
        partes.append(f"\nTu propuesta anterior:\n{previa}\nTenía estos problemas detectados por el código; "
                      f"corrígelos sin dejar de cumplir el pedido. Conserva lo que el usuario pidió (el evento, la "
                      f"muerte, el nombre, la fecha) y quita o cambia SOLO la parte que causa el problema: un "
                      f"participante que no podía estar, una acción que viola una ley, un año imposible (si el pedido "
                      f"mismo viola una ley, respétalo literalmente y deja que el usuario decida):\n{problemas}\n")
    if s.get("nota_humana"):
        partes.append(f"\nEl usuario pidió estos ajustes a la propuesta anterior: {s['nota_humana']}\n")
    return "".join(partes)


def proponer(s: EstadoWalker, vista: VistaCanon, pedido: str, *, esquema: dict, plantilla: str = "arquitecto",
             propuesto_por: str = "arquitecto", extra: dict[str, Any] | None = None) -> list[dict]:
    """Llama al LLM creativo y devuelve cambios validados con Pydantic (`Cambio`)."""
    ids = recuperar(vista, pedido, k=8, con_vecinos=6)
    sistemas = [e["id"] for e in vista.entidades.values() if vista.onto.es_a(e["tipo"], "sistema")]
    ids += [x for x in sistemas if x not in ids][:4]
    contexto = "\n\n".join(c["texto"] for c in contexto_de(vista, ids)) or "(canon vacío)"
    sistema = prompt(plantilla, mundo=describir_mundo(vista), ontologia=vista.onto.resumen_para_prompt(),
                     leyes=describir_leyes(vista), contexto=contexto, correccion=_correccion(s), **(extra or {}))
    datos = llm().estructurado("creativo", esquema, [("system", sistema), ("user", pedido)], nombre="propuesta")
    cambios = []
    for c in datos.get("cambios", []):
        c = {**c, "propuesto_por": propuesto_por}
        c.setdefault("motivo", "")
        cambios.append(Cambio.model_validate(c).model_dump())
    cambios, reparadas = resolver_ids(cambios, vista)
    if reparadas:
        nota(propuesto_por, f"Corrijo referencias: {', '.join(reparadas[:6])}.")
    return cambios


def con_original(s: EstadoWalker, pedido: str) -> str:
    """El pedido normalizado + el mensaje literal del usuario: la reescritura puede perder datos (un año, un nombre)."""
    original = ultimo_mensaje(s).strip()
    if not original or original == pedido.strip():
        return pedido
    return f"{pedido}\n\nMensaje original del usuario (manda si difieren): «{original}»"


def _podar(s: EstadoWalker, cambios: list[dict], agente: str) -> list[dict]:
    """Quita por código los cambios accesorios que rompen el canon (ver `auditoria.podar`)."""
    cambios, quitados = podar(canon_de(s), cambios)
    if quitados:
        lista = "; ".join(resumen_cambio(c) for c in quitados[:4])
        plural = "s" if len(quitados) > 1 else ""
        nota(agente, f"Descarto {len(quitados)} cambio{plural} accesorio{plural} que rompía{'n' if plural else ''} "
                     f"el canon: {lista}.")
    return cambios


def _intentos(s: EstadoWalker) -> int:
    hay_errores = any(h["severidad"] == "error"
                      for h in (s.get("contradicciones") or []) + (s.get("violaciones_ley") or []))
    reintento = bool(s.get("propuesta")) and (hay_errores or bool(s.get("nota_humana")))
    return (s.get("intentos") or 0) + (1 if reintento else 0)


@instrumentado("arquitecto")
def nodo(s: EstadoWalker) -> dict:
    vista = vista_de(s)
    intentos = _intentos(s)
    if intentos:
        nota("arquitecto", f"Ajusto la propuesta (intento {intentos + 1}).")
    cambios = proponer(s, vista, con_original(s, s.get("pedido") or ""),
                       esquema=vista.onto.esquema_propuesta(max_cambios=MAX_CAMBIOS))
    cambios = _podar(s, cambios, "arquitecto")
    nota("arquitecto", f"Propongo {len(cambios)} cambios.")
    return {"propuesta": cambios, "intentos": intentos, "consecuencias": []}


@instrumentado("arquitecto_lote")
def nodo_lote(s: EstadoWalker) -> dict:
    """Una rama del fan-out (`Send`): recibe un sub-pedido en `pedido`."""
    vista = vista_de(s)
    cambios = proponer(s, vista, s.get("pedido") or "", esquema=vista.onto.esquema_propuesta(max_cambios=MAX_CAMBIOS),
                       propuesto_por="arquitecto_lote")
    cambios = _podar(s, cambios, "arquitecto_lote")
    nota("arquitecto_lote", f"«{(s.get('pedido') or '')[:40]}»: {len(cambios)} cambios.")
    return {"propuesta_parcial": cambios}


def _clave(c: dict) -> tuple:
    d = c["datos"]
    if c["tipo_objeto"] == "hecho" and not d.get("id"):
        return ("hecho", d.get("sujeto_id"), d.get("predicado"), d.get("objeto_id"), d.get("valor"))
    return (c["operacion"], c["tipo_objeto"], d.get("id"))


@instrumentado("consolidar")
def consolidar(s: EstadoWalker) -> dict:
    """Une los resultados del fan-out sin duplicados (el primero gana)."""
    vistos: set[tuple] = set()
    propuesta = []
    for c in s.get("propuesta_parcial") or []:
        k = _clave(c)
        if k not in vistos:
            vistos.add(k)
            propuesta.append(c)
    nota("consolidar", f"Uno {len(s.get('propuesta_parcial') or [])} cambios de las ramas en {len(propuesta)}.")
    return {"propuesta": propuesta, "intentos": 0}
