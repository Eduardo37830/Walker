"""Modelos Pydantic del dominio de Walker (WALKER.md §8.3).

El `tipo` de una entidad y el `predicado` de un hecho son `str`: se validan contra la ontología del
mundo activo (`tools/ontologia.py`), que no existe en tiempo de programación.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ID_ENTIDAD = r"^[a-z0-9_]{2,48}$"

Severidad = Literal["error", "advertencia"]
TipoHallazgo = Literal["anacronismo", "contradiccion", "ley", "ontologia", "referencia_rota", "duplicado"]
Operacion = Literal["crear", "modificar", "invalidar"]
TipoObjeto = Literal["entidad", "hecho", "evento", "ley", "tipo_entidad", "predicado"]
Certeza = Literal["canon", "leyenda", "disputado"]
EscalaEvento = Literal["local", "regional", "mundial", "cosmica"]
TipoLey = Literal["costo", "limite", "prohibicion", "fuente", "requisito", "invariante"]


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Entidad(Estricto):
    id: str = Field(pattern=ID_ENTIDAD)
    tipo: str
    nombre: str = Field(min_length=1, max_length=80)
    resumen: str = Field(max_length=600)
    atributos: dict[str, Any] = {}
    nace_en: int | None = None
    muere_en: int | None = None
    estado: Literal["canon", "borrador", "retirado"] = "canon"
    creado_por: str | None = None
    version: int = 1


class Hecho(Estricto):
    id: str | None = None  # lo asigna `aplicar` si falta (H-0001…)
    sujeto_id: str
    predicado: str
    objeto_id: str | None = None
    valor: str | None = None
    valido_desde: int | None = None
    valido_hasta: int | None = None
    fuente: str | None = None
    certeza: Certeza = "canon"
    estado: Literal["canon", "borrador", "retirado"] = "canon"


class Accion(Estricto):
    """Lo que hace un actor en un evento; es lo que evalúan las leyes del mundo."""

    actor: str
    verbos: list[str] = []
    sistema: str | None = None  # sistema de leyes que usa (una magia, una tecnología, un poder…)
    costo: list[str] = []
    objetivo: str | None = None
    alcance_km: float | None = None
    destino: str | None = None


class Participante(Estricto):
    entidad_id: str
    rol: str = "participante"


class Evento(Estricto):
    """Un evento es una entidad de tipo `evento` (o subtipo) con fechas, participantes y causas."""

    id: str = Field(pattern=ID_ENTIDAD)
    tipo: str = "evento"
    nombre: str = Field(min_length=1, max_length=80)
    resumen: str = Field(max_length=600)
    atributos: dict[str, Any] = {}
    anio_inicio: int
    anio_fin: int | None = None
    lugar_id: str | None = None
    escala: EscalaEvento = "local"
    participantes: list[Participante] = []
    causas: list[str] = []  # ids de eventos causa
    acciones: list[Accion] = []


class Ley(Estricto):
    id: str = Field(pattern=r"^L-[0-9A-Za-z_-]{1,40}$")
    sistema_id: str | None = None
    dominio: str
    tipo: TipoLey = "limite"
    descripcion: str
    expresion: dict[str, Any]
    alcance: dict[str, Any] | None = None


class TipoEntidad(Estricto):
    id: str = Field(pattern=ID_ENTIDAD)
    padre: str | None = None
    descripcion: str
    esquema_atributos: dict[str, Any] = {}
    temporal: bool = True
    origen: str | None = None


class Predicado(Estricto):
    id: str = Field(pattern=ID_ENTIDAD)
    sujeto_tipos: list[str]
    objeto_tipos: list[str] | None = None
    cardinalidad: Literal["1", "n"] = "n"
    # Con cardinalidad '1': qué lado no puede tener dos hechos vigentes a la vez.
    # 'objeto' para `gobierna` (Vaelm tiene un gobernante), 'sujeto' para `ubicado_en`.
    funcional_en: Literal["sujeto", "objeto", "ambos"] = "sujeto"
    simetrico: bool = False
    inverso: str | None = None
    descripcion: str | None = None
    origen: str | None = None


class Cambio(Estricto):
    operacion: Operacion
    tipo_objeto: TipoObjeto
    datos: dict[str, Any]
    motivo: str = ""
    propuesto_por: str = "usuario"


class Hallazgo(Estricto):
    severidad: Severidad
    tipo: TipoHallazgo
    descripcion: str
    afecta: list[str]
    regla_o_hecho: str | None = None


class Mundo(Estricto):
    id: str = Field(pattern=ID_ENTIDAD)
    nombre: str
    premisa: str | None = None
    generos: list[str] = []
    tono: str | None = None
    escala: str | None = None
    calendario_id: str | None = None


# Modelo de datos esperado por cada (operacion, tipo_objeto) al crear
MODELO_CREAR: dict[str, type[Estricto]] = {
    "entidad": Entidad,
    "hecho": Hecho,
    "evento": Evento,
    "ley": Ley,
    "tipo_entidad": TipoEntidad,
    "predicado": Predicado,
}
