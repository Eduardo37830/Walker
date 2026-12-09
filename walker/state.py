"""Estado del grafo de Walker (WALKER.md §10.1)."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langgraph.graph.message import add_messages

REINICIAR = "__reiniciar__"


def acumular(actual: list | None, nuevo: list | str | None) -> list:
    """Reductor de listas que concatena, y que se vacía si recibe `REINICIAR` (nuevo turno)."""
    if nuevo == REINICIAR:
        return []
    return [*(actual or []), *(nuevo or [])]

Intencion = Literal[
    "genesis", "consulta", "crear", "crear_lote", "ontologia", "suceso", "que_si", "snapshot", "fuera_de_alcance"
]


class EstadoWalker(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    mundo_id: str | None
    rama: str  # 'canon' o el nombre de una rama "¿y si…?"
    intencion: Intencion
    pedido: str  # pedido normalizado del usuario
    anio: int | None  # año de interés (consultas temporales)
    lote: list[str]  # sub-pedidos para el fan-out con Send
    mundo_nuevo: dict[str, Any] | None  # génesis: {"mundo": {...}, "calendario": {...}}

    propuesta: list[dict]  # list[Cambio] serializado (cambios principales)
    propuesta_parcial: Annotated[list, acumular]  # resultados del fan-out
    consecuencias: list[dict]  # [{indice, descripcion, cambios, afecta, profundidad}]
    efectos: list[dict]  # simulación: antes → después de cada cambio
    contradicciones: list[dict]  # list[Hallazgo]: anacronismos, contradicciones, duplicados
    violaciones_ley: list[dict]  # list[Hallazgo]: leyes, ontología, referencias rotas

    contexto: list[dict]  # [{id, texto}] tarjetas citables recuperadas
    decision_humana: Literal["aprobar", "rechazar", "editar"] | None
    nota_humana: str | None
    consecuencias_descartadas: list[int]
    snapshot_previo: str | None
    ids_aplicados: list[str]
    error_aplicar: str | None
    intentos: int
    respuesta: str
    citas: list[dict]
    traza: Annotated[list, acumular]
