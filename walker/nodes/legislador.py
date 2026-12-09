"""Legislador (código): estructura de cada cambio, ontología y leyes del mundo sobre el estado simulado."""

from __future__ import annotations

from dataclasses import asdict

from walker.nodes.comun import cambios_de, emitir, hallazgos, instrumentado, nota, simular_estado
from walker.state import EstadoWalker
from walker.tools.auditoria import revision_legal


@instrumentado("legislador")
def nodo(s: EstadoWalker) -> dict:
    sim = simular_estado(s)
    vista = sim.vista
    cambios = cambios_de(s)
    lista = hallazgos(revision_legal(sim, cambios))
    efectos = [asdict(e) for e in sim.efectos]

    emitir("propuesta", cambios=s.get("propuesta") or [], efectos=efectos, intento=(s.get("intentos") or 0) + 1)
    n_leyes = len(vista.leyes)
    violadas = sorted({h["regla_o_hecho"] for h in lista if h["tipo"] == "ley" and h["regla_o_hecho"]})
    if violadas:
        nota("legislador", f"La ley {', '.join(violadas)} no permite esto.")
    else:
        nota("legislador", f"Reviso {len(cambios)} cambios contra {n_leyes} leyes y la ontología: "
                           f"{'sin problemas' if not lista else f'{len(lista)} hallazgos'}.")
    for h in lista:
        emitir("hallazgo", **h)
    return {"violaciones_ley": lista, "efectos": efectos}
