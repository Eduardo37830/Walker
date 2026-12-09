"""Recupera contexto citable del canon para responder (código, sin LLM)."""

from __future__ import annotations

from walker import llm as llm_mod
from walker.config import get_settings
from walker.nodes.comun import emitir, instrumentado, nota, vista_de
from walker.state import EstadoWalker
from walker.tools.busqueda import anio_de_pregunta, buscar, tarjeta
from walker.tools.canon import VistaCanon
from walker.tools.grafo import vecinos_afectados
from walker.tools.tiempo import calendario_de, estado_en


def recuperar(vista: VistaCanon, texto: str, k: int = 6, con_vecinos: int = 4) -> list[str]:
    """Ids relevantes: búsqueda híbrida + vecinos directos de los mejores resultados."""
    ids = buscar(vista, texto, k, data_dir=get_settings().data_dir, embeber=llm_mod.obtener().embeber)
    if con_vecinos and ids:
        for v in vecinos_afectados(vista, ids[:2], 1)[:con_vecinos]:
            if v["id"] not in ids:
                ids.append(v["id"])
    return ids


def contexto_de(vista: VistaCanon, ids: list[str], anio: int | None = None) -> list[dict]:
    salida = []
    for eid in ids:
        texto = tarjeta(vista, eid)
        if anio is not None and eid in vista.entidades:
            est = estado_en(vista, eid, anio)
            texto += f"\n  En {est['fecha']}: {'existe' if est['existe'] else 'no existe'}"
            if est["edad"] is not None:
                texto += f", edad {est['edad']}"
            vig = [h["id"] for h in est["hechos"]]
            if vig:
                texto += f"; hechos vigentes: {', '.join(vig)}"
        salida.append({"id": eid, "texto": texto})
    return salida


@instrumentado("consultar")
def nodo(s: EstadoWalker) -> dict:
    vista = vista_de(s)
    pregunta = s.get("pedido") or ""
    anio = s.get("anio")
    if anio is None:
        anio = anio_de_pregunta(vista, pregunta)
    ids = recuperar(vista, pregunta)
    cal = calendario_de(vista)
    nota("consultar", f"Reviso {len(ids)} entradas del canon"
         + (f" en el año {cal.a_calendario(anio)}" if anio is not None else "") + "…")
    emitir("contexto", ids=ids, anio=anio)
    return {"contexto": contexto_de(vista, ids, anio), "anio": anio}
