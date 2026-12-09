"""LLM falso para pruebas del grafo: responde por nombre de salida y valida contra el esquema real."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import jsonschema

from walker.llm import _normalizar_mensajes, _vector_fake


class LLMGuionado:
    """`guion[nombre]` puede ser un valor, una lista (se consume en orden) o `f(mensajes) -> valor`."""

    def __init__(self, guion: dict[str, Any], texto: str | Callable[[list], str] = "Respuesta."):
        self.guion = dict(guion)
        self.texto = texto
        self.llamadas: list[str] = []

    def estructurado(self, rol, esquema, mensajes, nombre="salida"):
        self.llamadas.append(nombre)
        if nombre not in self.guion:
            raise AssertionError(f"El guion no tiene respuesta para '{nombre}'")
        v = self.guion[nombre]
        if isinstance(v, list):
            v = v.pop(0) if len(v) > 1 else v[0]
        if callable(v):
            v = v(_normalizar_mensajes(mensajes))
        jsonschema.validate(v, esquema)  # el esquema dinámico debe admitir la respuesta
        return v

    def generar(self, rol, mensajes, al_token=None):
        self.llamadas.append("generar")
        t = self.texto(_normalizar_mensajes(mensajes)) if callable(self.texto) else self.texto
        if al_token:
            al_token(t)
        return t

    def embeber(self, textos):
        return [_vector_fake(t) for t in textos]


def intencion(intencion: str, pedido: str, anio: int | None = None, lote: list[str] | None = None) -> dict:
    return {"intencion": intencion, "pedido": pedido, "anio": anio, "lote": lote or []}


def c(op: str, objeto: str, motivo: str = "prueba", **datos) -> dict:
    return {"operacion": op, "tipo_objeto": objeto, "motivo": motivo, "datos": datos}


def entidad(id_: str, tipo: str, nombre: str, **extra) -> dict:
    base = {"id": id_, "tipo": tipo, "nombre": nombre, "resumen": f"{nombre}.", "atributos": {},
            "nace_en": None, "muere_en": None}
    return c("crear", "entidad", **{**base, **extra})


def evento(id_: str, nombre: str, anio: int, **extra) -> dict:
    base = {"id": id_, "tipo": "evento", "nombre": nombre, "resumen": f"{nombre}.", "anio_inicio": anio,
            "anio_fin": None, "lugar_id": None, "escala": "regional", "participantes": [], "causas": [],
            "acciones": []}
    return c("crear", "evento", **{**base, **extra})
