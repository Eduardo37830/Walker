"""Aprobación humana (`interrupt`): nada entra al canon sin pasar por aquí (WALKER.md §10.3)."""

from __future__ import annotations

from langgraph.types import interrupt

from walker.nodes.comun import instrumentado
from walker.state import EstadoWalker

ACCIONES = ("aprobar", "editar", "rechazar")


def resumen(s: EstadoWalker) -> str:
    n = len(s.get("propuesta") or [])
    c = len(s.get("consecuencias") or [])
    errores = sum(1 for h in (s.get("contradicciones") or []) + (s.get("violaciones_ley") or [])
                  if h["severidad"] == "error")
    texto = f"Walker propone {n} cambio{'s' if n != 1 else ''}"
    if c:
        texto += f" y {c} consecuencia{'s' if c != 1 else ''}"
    if errores:
        texto += f" · {errores} problema{'s' if errores != 1 else ''} sin resolver"
    return texto + "."


@instrumentado("aprobar")
def nodo(s: EstadoWalker) -> dict:
    decision = interrupt({
        "tipo": "aprobacion_canon",
        "rama": s.get("rama") or "canon",
        "resumen": resumen(s),
        "propuesta": s.get("propuesta") or [],
        "efectos": s.get("efectos") or [],
        "consecuencias": s.get("consecuencias") or [],
        "hallazgos": (s.get("contradicciones") or []) + (s.get("violaciones_ley") or []),
        "mundo_nuevo": s.get("mundo_nuevo"),
        "pregunta": "¿Apruebas estos cambios al canon?",
    })
    accion = decision.get("accion") if isinstance(decision, dict) else decision
    if accion not in ACCIONES:
        accion = "rechazar"
    return {
        "decision_humana": accion,
        "nota_humana": decision.get("nota") if isinstance(decision, dict) else None,
        "consecuencias_descartadas": list(decision.get("consecuencias_descartadas") or [])
        if isinstance(decision, dict) else [],
        "traza": [{"nodo": "aprobar", "decision": accion}],
    }
