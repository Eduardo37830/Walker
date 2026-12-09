"""Chat por SSE: traduce `graph.stream(..., stream_mode=["updates", "custom"])` a los eventos de docs/api.md.

El grafo es síncrono: cada turno corre entero en un hilo propio (los contextvars de LangGraph viven en ese hilo)
y empuja sus eventos a una cola asyncio que consume la respuesta SSE. Si el cliente se desconecta, el turno
termina igual: el checkpoint queda coherente y la aprobación pendiente sigue disponible.
"""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, ConfigDict, Field
from sse_starlette import EventSourceResponse

from walker.graph import thread_id as hacer_thread_id

log = logging.getLogger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])

_FIN = object()
_ocupados: set[str] = set()
_candado = threading.Lock()


class PedidoChat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mundo_id: str | None = None
    rama: str = "canon"
    thread_id: str | None = None
    mensaje: str = Field(min_length=1, max_length=8000)


class PedidoResume(BaseModel):
    model_config = ConfigDict(extra="forbid")
    thread_id: str
    accion: Literal["aprobar", "editar", "rechazar"]
    nota: str | None = None
    consecuencias_descartadas: list[int] = []


def _sse(evento: str, datos: dict[str, Any]) -> dict[str, str]:
    return {"event": evento, "data": json.dumps(datos, ensure_ascii=False, default=str)}


def eventos_de_turno(grafo, entrada: Any, tid: str, mundo_id: str | None, rama: str) -> Iterator[dict[str, str]]:
    """Generador síncrono de eventos SSE de un turno (usable sin servidor, p. ej. en pruebas)."""
    cfg = {"configurable": {"thread_id": tid}}
    yield _sse("inicio", {"thread_id": tid, "mundo_id": mundo_id, "rama": rama})
    try:
        for chunk in grafo.stream(entrada, cfg, stream_mode=["updates", "custom"], version="v2"):
            if chunk["type"] == "custom":
                yield _sse(chunk["data"]["evento"], chunk["data"]["datos"])
            elif chunk["type"] == "updates" and "__interrupt__" in chunk["data"]:
                pausa = chunk["data"]["__interrupt__"][0].value
                yield _sse("interrupt", {**pausa, "thread_id": tid})
    except Exception as e:  # noqa: BLE001 — se informa al cliente; el detalle queda en el log
        log.exception("turno %s falló", tid)
        yield _sse("error", {"mensaje": str(e) or e.__class__.__name__})
    esperando = bool(grafo.get_state(cfg).next)
    yield _sse("fin", {"thread_id": tid, "estado": "esperando_aprobacion" if esperando else "completo"})


async def _en_hilo(tid: str, fabrica) -> AsyncIterator[dict[str, str]]:
    with _candado:
        ocupado = tid in _ocupados
        _ocupados.add(tid)
    if ocupado:  # un turno por hilo a la vez
        yield _sse("error", {"mensaje": "Ese hilo ya está procesando un mensaje; espera a que termine."})
        yield _sse("fin", {"thread_id": tid, "estado": "completo"})
        return
    cola: asyncio.Queue = asyncio.Queue()
    bucle = asyncio.get_running_loop()

    def trabajo() -> None:
        try:
            for item in fabrica():
                bucle.call_soon_threadsafe(cola.put_nowait, item)
        finally:
            with _candado:
                _ocupados.discard(tid)
            bucle.call_soon_threadsafe(cola.put_nowait, _FIN)

    threading.Thread(target=trabajo, name=f"turno-{tid}", daemon=True).start()
    while (item := await cola.get()) is not _FIN:
        yield item


@router.post("/stream")
async def stream(pedido: PedidoChat, request: Request) -> EventSourceResponse:
    grafo = request.app.state.grafo
    tid = pedido.thread_id or hacer_thread_id(pedido.mundo_id, pedido.rama, uuid.uuid4().hex[:8])
    entrada = {"messages": [HumanMessage(pedido.mensaje)], "mundo_id": pedido.mundo_id, "rama": pedido.rama}
    return EventSourceResponse(
        _en_hilo(tid, lambda: eventos_de_turno(grafo, entrada, tid, pedido.mundo_id, pedido.rama)), ping=10)


@router.post("/resume")
async def resume(pedido: PedidoResume, request: Request) -> EventSourceResponse:
    grafo = request.app.state.grafo
    cfg = {"configurable": {"thread_id": pedido.thread_id}}
    estado = grafo.get_state(cfg)
    if not estado.next:
        raise HTTPException(409, "Ese hilo no tiene ninguna aprobación pendiente.")
    decision = pedido.model_dump(exclude={"thread_id"})
    mundo_id, rama = estado.values.get("mundo_id"), estado.values.get("rama") or "canon"
    return EventSourceResponse(
        _en_hilo(pedido.thread_id,
                 lambda: eventos_de_turno(grafo, Command(resume=decision), pedido.thread_id, mundo_id, rama)),
        ping=10)
