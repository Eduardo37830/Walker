"""Historiador (código): fechas, vigencias y anacronismos del estado simulado."""

from __future__ import annotations

from walker.nodes.comun import emitir, hallazgos, instrumentado, nota, simular_estado
from walker.state import EstadoWalker
from walker.tools.tiempo import anacronismos


@instrumentado("historiador")
def nodo(s: EstadoWalker) -> dict:
    sim = simular_estado(s)
    lista = hallazgos(anacronismos(sim.vista, sim.ids_tocados))
    nota("historiador", f"Verifico fechas de {len(sim.ids_tocados)} entradas: "
                        f"{'sin anacronismos' if not lista else f'{len(lista)} anacronismos'}.")
    for h in lista:
        emitir("hallazgo", **h)
    return {"contradicciones": lista}
