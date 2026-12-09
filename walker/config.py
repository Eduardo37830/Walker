"""Configuración de Walker: lee `.env` y variables de entorno."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=RAIZ / ".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    data_dir: Path = Field(default=RAIZ / "data", alias="WALKER_DATA_DIR")
    mundo_activo: str = Field(default="demo", alias="WALKER_MUNDO_ACTIVO")

    # Modelos: "<proveedor>:<modelo>" o solo "<modelo>" (usa llm_proveedor)
    llm_proveedor: str = Field(default="lmstudio", alias="LLM_PROVEEDOR")
    llm_principal: str = Field(default="qwen/qwen3.5-9b", alias="LLM_PRINCIPAL")
    llm_auxiliar: str = Field(default="", alias="LLM_AUXILIAR")
    embeddings: str = Field(default="lmstudio:text-embedding-nomic-embed-text-v1.5", alias="EMBEDDINGS")

    # Conexión por proveedor
    lmstudio_base_url: str = Field(default="http://localhost:1234/v1", alias="LMSTUDIO_BASE_URL")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_compat_base_url: str = Field(default="", alias="OPENAI_COMPAT_BASE_URL")
    openai_compat_api_key: str = Field(default="", alias="OPENAI_COMPAT_API_KEY")
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")

    # Generación
    temperatura_creativa: float = Field(default=0.8, alias="LLM_TEMPERATURA_CREATIVA")
    temperatura_control: float = Field(default=0.0, alias="LLM_TEMPERATURA_CONTROL")
    # Esfuerzo de razonamiento ("thinking") por rol: none | low | medium | high; vacío = no se envía
    razonamiento_creativo: str = Field(default="none", alias="LLM_RAZONAMIENTO_CREATIVO")
    razonamiento_control: str = Field(default="none", alias="LLM_RAZONAMIENTO_CONTROL")
    max_tokens: int = Field(default=4096, alias="LLM_MAX_TOKENS")
    # tope de las salidas con gramática: a veces el modelo local entra en bucle de espacios hasta el máximo
    json_max_tokens: int = Field(default=2048, alias="LLM_MAX_TOKENS_JSON")
    # Salida JSON en servidores locales: "auto" = 1.er intento con el esquema en el prompt (JSON compacto, ~3x más
    # rápido) y la corrección con gramática (response_format); "response_format" o "prompt" fijan uno solo.
    json_metodo: str = Field(default="auto", alias="LLM_JSON_METODO")
    timeout_s: float = Field(default=180, alias="LLM_TIMEOUT_S")
    max_reintentos: int = Field(default=2, alias="MAX_REINTENTOS_ARQUITECTO")
    profundidad_consecuencias: int = Field(default=2, alias="PROFUNDIDAD_CONSECUENCIAS")
    # Revisión semántica del guardián con el LLM (solo advertencias)
    guardian_semantico: bool = Field(default=True, alias="WALKER_GUARDIAN_SEMANTICO")
    # "codigo" (normal) | "solo_llm" (ablación de la evaluación: sin validadores de código)
    modo_validacion: str = Field(default="codigo", alias="WALKER_MODO_VALIDACION")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
