"""Supervisor: clasifica la intención del último mensaje (LLM de control, T=0)."""

from __future__ import annotations

from walker.nodes.comun import describir_mundo, emitir, historial, instrumentado, llm, prompt, ultimo_mensaje, vista_de
from walker.state import REINICIAR, EstadoWalker

INTENCIONES = ["consulta", "crear", "crear_lote", "suceso", "que_si", "ontologia", "snapshot", "fuera_de_alcance"]

ESQUEMA_INTENCION = {
    "type": "object",
    "properties": {
        "intencion": {"enum": INTENCIONES},
        "pedido": {"type": "string"},
        "anio": {"type": ["integer", "null"]},
        "lote": {"type": "array", "items": {"type": "string"}, "maxItems": 6},
    },
    "required": ["intencion", "pedido", "anio", "lote"],
    "additionalProperties": False,
}

# Al empezar un turno se limpia todo lo transitorio del turno anterior
LIMPIEZA = {
    "propuesta": [], "propuesta_parcial": REINICIAR, "consecuencias": [], "efectos": [],
    "contradicciones": [], "violaciones_ley": [], "contexto": [], "decision_humana": None,
    "nota_humana": None, "consecuencias_descartadas": [], "snapshot_previo": None, "ids_aplicados": [],
    "error_aplicar": None,
    "intentos": 0, "respuesta": "", "citas": [], "lote": [], "anio": None, "traza": REINICIAR,
}


@instrumentado("walker")
def nodo(s: EstadoWalker) -> dict:
    mensaje = ultimo_mensaje(s)
    if not s.get("mundo_id"):
        emitir("intencion", intencion="genesis", pedido=mensaje)
        return {**LIMPIEZA, "intencion": "genesis", "pedido": mensaje, "rama": "canon"}

    vista = vista_de(s)
    datos = llm().estructurado(
        "control", ESQUEMA_INTENCION,
        [("system", prompt("walker", mundo=describir_mundo(vista))), *historial(s), ("user", mensaje)],
        nombre="intencion",
    )
    intencion = datos["intencion"]
    if intencion == "crear_lote" and len(datos["lote"]) < 2:
        intencion = "crear"
    emitir("intencion", intencion=intencion, pedido=datos["pedido"])
    return {**LIMPIEZA, "intencion": intencion, "pedido": datos["pedido"] or mensaje, "anio": datos["anio"],
            "lote": datos["lote"] if intencion == "crear_lote" else [], "rama": s.get("rama") or "canon"}
