"""Adapter de modelos de lenguaje y embeddings.

Un único punto de entrada para todos los nodos de Walker, independiente del proveedor:

    from walker.llm import obtener
    llm = obtener()
    texto = llm.generar("control", [("system", "..."), ("user", "...")])
    datos = llm.estructurado("creativo", ESQUEMA_JSON, mensajes)   # dict validado
    vecs  = llm.embeber(["Vaelm, ciudad portuaria..."])

Proveedores (se eligen con el prefijo `proveedor:modelo` en `.env`):

| proveedor       | transporte                               | salida estructurada        |
|-----------------|------------------------------------------|----------------------------|
| `lmstudio`      | API compatible con OpenAI en localhost   | `response_format` (gramática) |
| `openai`        | API de OpenAI                            | `response_format`          |
| `openai_compat` | cualquier API compatible (OpenRouter, Groq, vLLM, Together…) | `response_format` |
| `anthropic`     | `langchain-anthropic` (extra opcional)   | herramienta forzada        |
| `google`        | `langchain-google-genai` (extra opcional)| herramienta forzada        |
| `fake`          | respuestas guionadas, para pruebas       | JSON en el texto           |

La salida estructurada siempre se valida con `jsonschema` (o Pydantic) y, si falla, se pide
**una** corrección al modelo con el error a la vista (WALKER.md §15). Nada de lo que devuelve el
modelo se usa sin validar.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal, TypeVar, overload

import jsonschema
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from walker.config import Settings, get_settings

Rol = Literal["creativo", "control", "auxiliar"]
Mensajes = Sequence[BaseMessage | tuple[str, str]]
M = TypeVar("M", bound=BaseModel)
log = logging.getLogger(__name__)

PROVEEDORES = ("lmstudio", "openai", "openai_compat", "anthropic", "google", "fake")
_COMPATIBLES_OPENAI = ("lmstudio", "openai", "openai_compat")
# Cómo pide cada proveedor la salida estructurada
_METODO_ESTRUCTURADO = {
    "lmstudio": "response_format",
    "openai": "response_format",
    "openai_compat": "response_format",
    "anthropic": "function_calling",
    "google": "function_calling",
    "fake": "prompt",
}


class ErrorLLM(RuntimeError):
    """Error del proveedor con un mensaje accionable para el usuario."""


class SalidaInvalida(ErrorLLM):
    """El modelo no produjo una salida válida ni tras la corrección."""

    def __init__(self, mensaje: str, crudo: str):
        super().__init__(mensaje)
        self.crudo = crudo


# ─────────────────────────────────────────────────────────────────────────────
# Especificación "proveedor:modelo"
# ─────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class EspecModelo:
    proveedor: str
    modelo: str

    def __str__(self) -> str:
        return f"{self.proveedor}:{self.modelo}"


def parse_espec(texto: str, proveedor_defecto: str) -> EspecModelo:
    """`"anthropic:claude-haiku-5-5"` → (anthropic, claude-haiku-5-5).

    Solo se corta en el primer `:` si lo de antes es un proveedor conocido, así los ids de modelo
    que contienen `:` o `/` (p. ej. `qwen/qwen3.5-9b`, `qwen3:8b`) se conservan intactos.
    """
    texto = texto.strip()
    if not texto:
        raise ErrorLLM("Especificación de modelo vacía.")
    prefijo, sep, resto = texto.partition(":")
    if sep and prefijo in PROVEEDORES and resto:
        return EspecModelo(prefijo, resto)
    if proveedor_defecto not in PROVEEDORES:
        raise ErrorLLM(f"Proveedor desconocido '{proveedor_defecto}'. Usa uno de: {', '.join(PROVEEDORES)}.")
    return EspecModelo(proveedor_defecto, texto)


# ─────────────────────────────────────────────────────────────────────────────
# Utilidades de texto y esquemas
# ─────────────────────────────────────────────────────────────────────────────

_RE_THINK = re.compile(r"<think>.*?</think>\s*", re.DOTALL | re.IGNORECASE)
_RE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def limpiar_texto(texto: str) -> str:
    """Quita bloques de razonamiento (`<think>…</think>`) que algunos modelos dejan en el contenido."""
    texto = _RE_THINK.sub("", texto)
    if "<think>" in texto.lower():  # razonamiento sin cerrar (cortado por max_tokens)
        texto = texto[: texto.lower().index("<think>")]
    return texto.strip()


def extraer_json(texto: str) -> Any:
    """Extrae el primer objeto/array JSON del texto (tolera vallas ``` y texto alrededor)."""
    texto = _RE_FENCE.sub("", limpiar_texto(texto)).strip()
    try:
        return json.loads(texto)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for i, c in enumerate(texto):
        if c in "{[":
            try:
                obj, _ = decoder.raw_decode(texto[i:])
                return obj
            except json.JSONDecodeError:
                continue
    raise ValueError("no se encontró JSON en la respuesta")


def _todos_los_json(texto: str) -> list[Any]:
    """Todos los valores JSON de primer nivel que aparecen seguidos en el texto (`{..}{..}` o `{..},{..}`)."""
    texto = _RE_FENCE.sub("", limpiar_texto(texto)).strip()
    decoder, salida, i = json.JSONDecoder(), [], 0
    while i < len(texto):
        if texto[i] in "{[":
            try:
                obj, fin = decoder.raw_decode(texto, i)
                salida.append(obj)
                i = fin
                continue
            except json.JSONDecodeError:
                pass
        i += 1
    return salida


def envolver(datos: Any, esquema: dict, crudo: str = "") -> Any:
    """Si el esquema es `{K: array}` y el modelo devolvió los elementos sin envolver, los envuelve.

    Pasa con modelos pequeños en modo prompt: responden con un cambio suelto en lugar de `{"cambios": [...]}`.
    """
    requeridos = esquema.get("required") or []
    if esquema.get("type") != "object" or len(requeridos) != 1:
        return datos
    clave = requeridos[0]
    if (esquema.get("properties") or {}).get(clave, {}).get("type") != "array":
        return datos
    if isinstance(datos, list):
        return {clave: datos}
    if isinstance(datos, dict) and clave not in datos:
        elementos = [x for x in _todos_los_json(crudo) if isinstance(x, dict)] if crudo else []
        return {clave: elementos or [datos]}
    return datos


def recortar(datos: Any, esquema: dict) -> Any:
    """Recorta textos que pasan su `maxLength` (en palabra completa, con «…») y listas que pasan `maxItems`.

    Un modelo pequeño se extiende de más con frecuencia; repetir toda la salida con gramática por un adjetivo de
    sobra cuesta más de un minuto. Solo toca texto y longitud de listas: ids, tipos y estructura no se reparan aquí.
    """
    if not isinstance(esquema, dict):
        return datos
    for clave in ("anyOf", "oneOf"):
        if clave in esquema and isinstance(datos, dict):
            for alt in esquema[clave]:
                encaja = set(alt.get("required") or []) <= set(datos) <= set(alt.get("properties") or {})
                if encaja:
                    return recortar(datos, alt)
            return datos
    if isinstance(datos, str) and isinstance(esquema.get("maxLength"), int) and len(datos) > esquema["maxLength"]:
        maximo = esquema["maxLength"]
        corte = datos[: maximo - 1]
        if " " in corte:
            corte = corte[: corte.rindex(" ")]
        return corte.rstrip(" ,;:.") + "…"
    if isinstance(datos, list):
        if isinstance(esquema.get("maxItems"), int):
            datos = datos[: esquema["maxItems"]]
        return [recortar(x, esquema.get("items") or {}) for x in datos]
    if isinstance(datos, dict):
        props = esquema.get("properties") or {}
        return {k: recortar(v, props[k]) if k in props else v for k, v in datos.items()}
    return datos


def _contenido(msg: BaseMessage) -> str:
    c = msg.content
    if isinstance(c, str):
        return c
    # contenido en bloques (anthropic/google): concatenar solo texto
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in c)


def _normalizar_mensajes(mensajes: Mensajes) -> list[BaseMessage]:
    salida: list[BaseMessage] = []
    for m in mensajes:
        if isinstance(m, BaseMessage):
            salida.append(m)
            continue
        rol, texto = m
        if rol == "system":
            salida.append(SystemMessage(texto))
        elif rol in ("user", "human"):
            salida.append(HumanMessage(texto))
        elif rol in ("assistant", "ai"):
            salida.append(AIMessage(texto))
        else:
            raise ValueError(f"rol de mensaje desconocido: {rol}")
    return salida


def _esquema_con_titulo(esquema: dict, nombre: str) -> dict:
    """LangChain exige `title` y `description` de nivel superior en esquemas dict."""
    return {"title": nombre, "description": f"Salida estructurada '{nombre}'", **esquema}


# ─────────────────────────────────────────────────────────────────────────────
# Adapter
# ─────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ParamsChat:
    temperatura: float
    razonamiento: str  # "none" | "low" | "medium" | "high" | "" (no se envía)


FabricaChat = Callable[[EspecModelo, ParamsChat, "Settings"], BaseChatModel]


class AdaptadorLLM:
    """Fachada única sobre proveedores de chat y embeddings.

    `fabricas` permite inyectar constructores propios (útil en pruebas o para un proveedor nuevo
    sin tocar los nodos).
    """

    def __init__(self, cfg: Settings | None = None, fabricas: dict[str, FabricaChat] | None = None):
        self.cfg = cfg or get_settings()
        self._fabricas: dict[str, FabricaChat] = {
            "lmstudio": _chat_openai,
            "openai": _chat_openai,
            "openai_compat": _chat_openai,
            "anthropic": _chat_anthropic,
            "google": _chat_google,
            "fake": _chat_fake,
            **(fabricas or {}),
        }
        self._cache: dict[Rol, BaseChatModel] = {}
        self._respuestas_fake: list[str] = []

    # ── especificaciones ────────────────────────────────────────────────────
    def espec(self, rol: Rol) -> EspecModelo:
        texto = self.cfg.llm_principal
        if rol == "auxiliar" and self.cfg.llm_auxiliar.strip():
            texto = self.cfg.llm_auxiliar
        return parse_espec(texto, self.cfg.llm_proveedor)

    def espec_embeddings(self) -> EspecModelo:
        return parse_espec(self.cfg.embeddings, self.cfg.llm_proveedor)

    def temperatura(self, rol: Rol) -> float:
        return self.cfg.temperatura_creativa if rol == "creativo" else self.cfg.temperatura_control

    def params(self, rol: Rol) -> ParamsChat:
        razon = self.cfg.razonamiento_creativo if rol == "creativo" else self.cfg.razonamiento_control
        return ParamsChat(self.temperatura(rol), razon.strip())

    # ── modelos de chat ─────────────────────────────────────────────────────
    def chat(self, rol: Rol) -> BaseChatModel:
        if rol not in self._cache:
            espec = self.espec(rol)
            fabrica = self._fabricas.get(espec.proveedor)
            if fabrica is None:
                raise ErrorLLM(f"No hay fábrica para el proveedor '{espec.proveedor}'.")
            self._cache[rol] = fabrica(espec, self.params(rol), self.cfg)
        return self._cache[rol]

    def guionar(self, respuestas: Sequence[str]) -> None:
        """Solo proveedor `fake`: fija las respuestas que devolverá el modelo, en orden."""
        self._respuestas_fake = list(respuestas)
        self._cache.clear()

    def _invocar(self, modelo: Any, mensajes: list[BaseMessage]) -> BaseMessage:
        try:
            return modelo.invoke(mensajes)
        except ErrorLLM:
            raise
        except Exception as e:  # noqa: BLE001 — se traduce a un error accionable
            raise self._error_conexion(e) from e

    def generar(self, rol: Rol, mensajes: Mensajes, al_token: Callable[[str], None] | None = None) -> str:
        """Texto libre (sin bloques de razonamiento). Con `al_token`, emite el texto a medida que llega."""
        if self.espec(rol).proveedor == "fake":
            texto = limpiar_texto(self._siguiente_fake())
            if al_token:
                al_token(texto)
            return texto
        msgs = _normalizar_mensajes(mensajes)
        if al_token is None:
            return limpiar_texto(_contenido(self._invocar(self.chat(rol), msgs)))
        partes: list[str] = []
        try:
            for trozo in self.chat(rol).stream(msgs):
                texto = _contenido(trozo)
                if texto:
                    partes.append(texto)
                    al_token(texto)
        except Exception as e:  # noqa: BLE001
            raise self._error_conexion(e) from e
        return limpiar_texto("".join(partes))

    # ── salida estructurada ────────────────────────────────────────────────
    @overload
    def estructurado(self, rol: Rol, esquema: type[M], mensajes: Mensajes, nombre: str = ...) -> M: ...
    @overload
    def estructurado(self, rol: Rol, esquema: dict, mensajes: Mensajes, nombre: str = ...) -> dict: ...

    def estructurado(self, rol, esquema, mensajes, nombre="salida"):
        """Devuelve un dict validado contra `esquema` (JSON Schema) o una instancia del modelo Pydantic.

        Hace un intento y, si la salida no es JSON válido o no cumple el esquema, un segundo intento
        con el error a la vista. Si vuelve a fallar lanza `SalidaInvalida` con la respuesta cruda.
        """
        es_pydantic = isinstance(esquema, type) and issubclass(esquema, BaseModel)
        json_schema = esquema.model_json_schema() if es_pydantic else esquema
        msgs = _normalizar_mensajes(mensajes)

        crudo = ""
        error = ""
        for intento in range(2):
            if intento == 1:
                msgs = [
                    *msgs,
                    AIMessage(crudo or "(respuesta vacía)"),
                    HumanMessage(
                        "Tu respuesta anterior no es válida según el esquema JSON pedido.\n"
                        f"Error: {error}\nResponde de nuevo SOLO con el JSON corregido."
                    ),
                ]
            metodo = self._metodo_json(rol, intento)
            t0 = time.perf_counter()
            crudo, datos = self._pedir_json(rol, json_schema, msgs, nombre, metodo)
            segundos = time.perf_counter() - t0
            try:
                if datos is None:
                    datos = extraer_json(crudo)
                datos = recortar(envolver(datos, json_schema, crudo), json_schema)
                if es_pydantic:
                    datos = esquema.model_validate(datos)
                else:
                    jsonschema.validate(datos, json_schema)
                log.info("llm %s · intento %d (%s): %.1f s, %d caracteres, válido", nombre, intento + 1, metodo,
                         segundos, len(crudo))
                return datos
            except (ValueError, ValidationError, jsonschema.ValidationError) as e:
                error = _resumir_error(e)
                log.info("llm %s · intento %d (%s): %.1f s, %d caracteres, inválido: %s", nombre, intento + 1,
                         metodo, segundos, len(crudo), error[:200])
        raise SalidaInvalida(f"El modelo no produjo un JSON válido para '{nombre}': {error}", crudo)

    def _metodo_json(self, rol: Rol, intento: int) -> str:
        """Método de salida estructurada para este intento (ver `LLM_JSON_METODO`)."""
        base = _METODO_ESTRUCTURADO[self.espec(rol).proveedor]
        if base != "response_format":
            return base
        preferido = self.cfg.json_metodo
        if preferido == "prompt":
            # esquema en el prompt (JSON compacto); la corrección, si hace falta, con gramática
            return "prompt" if intento == 0 else "response_format"
        # auto: gramática. Con esquemas acotados (maxLength/maxItems) es tan rápida o más que el prompt y casi
        # siempre válida al primer intento (WALKER.md §10.5). Si falla, la corrección va por prompt: la causa más
        # común del fallo con gramática es un bucle de espacios hasta el tope, que en modo prompt no ocurre.
        if preferido == "auto" and self.espec(rol).proveedor in ("lmstudio", "openai_compat"):
            return "response_format" if intento == 0 else "prompt"
        return base

    def _pedir_json(
        self, rol: Rol, json_schema: dict, msgs: list[BaseMessage], nombre: str, metodo: str | None = None
    ) -> tuple[str, Any | None]:
        """Devuelve (texto crudo, datos ya parseados o None si hay que parsear el texto)."""
        espec = self.espec(rol)
        metodo = metodo or _METODO_ESTRUCTURADO[espec.proveedor]

        if metodo == "response_format":
            formato = {
                "type": "json_schema",
                "json_schema": {"name": _nombre_valido(nombre), "schema": json_schema, "strict": False},
            }
            tope = min(self.cfg.max_tokens, self.cfg.json_max_tokens)
            respuesta = self._invocar(self.chat(rol).bind(response_format=formato, max_tokens=tope), msgs)
            return _contenido(respuesta), None

        if metodo == "function_calling":
            modelo = self.chat(rol).with_structured_output(
                _esquema_con_titulo(json_schema, _nombre_valido(nombre)),
                method="function_calling",
                include_raw=True,
            )
            r = self._invocar(modelo, msgs)
            crudo = _contenido(r["raw"]) if r.get("raw") is not None else ""
            if r.get("parsed") is not None:
                return crudo or json.dumps(r["parsed"], ensure_ascii=False), r["parsed"]
            return crudo, None

        # metodo == "prompt": el esquema va en el mensaje y se parsea el texto
        instruccion = (
            "Responde SOLO con un objeto JSON compacto (una sola línea, sin sangría ni texto adicional) "
            "que cumpla este JSON Schema:\n" + json.dumps(json_schema, ensure_ascii=False, separators=(",", ":"))
        )
        msgs = [*msgs, HumanMessage(instruccion)]
        if espec.proveedor == "fake":
            return self._siguiente_fake(), None
        return _contenido(self._invocar(self.chat(rol), msgs)), None

    # ── embeddings ──────────────────────────────────────────────────────────
    def embeber(self, textos: Sequence[str]) -> list[list[float]]:
        espec = self.espec_embeddings()
        if not textos:
            return []
        if espec.proveedor == "fake":
            return [_vector_fake(t) for t in textos]
        if espec.proveedor in _COMPATIBLES_OPENAI:
            cliente = _cliente_openai(espec.proveedor, self.cfg)
            try:
                r = cliente.embeddings.create(model=espec.modelo, input=list(textos))
            except Exception as e:  # noqa: BLE001
                raise self._error_conexion(e, espec) from e
            return [d.embedding for d in sorted(r.data, key=lambda d: d.index)]
        if espec.proveedor == "google":
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings
            except ImportError as e:
                raise ErrorLLM("Falta el extra: pip install -e .[google]") from e
            emb = GoogleGenerativeAIEmbeddings(model=espec.modelo, google_api_key=self.cfg.google_api_key)
            return emb.embed_documents(list(textos))
        raise ErrorLLM(
            f"El proveedor '{espec.proveedor}' no ofrece embeddings; usa lmstudio, openai o google."
        )

    # ── salud ───────────────────────────────────────────────────────────────
    def salud(self) -> dict:
        """Comprueba que el proveedor responde y que los modelos configurados están disponibles."""
        informe: dict[str, Any] = {"ok": True, "modelos": {}}
        roles: list[tuple[str, EspecModelo]] = [
            ("principal", self.espec("creativo")),
            ("auxiliar", self.espec("auxiliar")),
            ("embeddings", self.espec_embeddings()),
        ]
        disponibles: dict[str, list[str] | None] = {}
        for nombre, espec in roles:
            entrada: dict[str, Any] = {"espec": str(espec)}
            if espec.proveedor == "fake":
                entrada["ok"] = True
            elif espec.proveedor in _COMPATIBLES_OPENAI:
                if espec.proveedor not in disponibles:
                    try:
                        cliente = _cliente_openai(espec.proveedor, self.cfg, timeout=5)
                        disponibles[espec.proveedor] = [m.id for m in cliente.models.list().data]
                    except Exception as e:  # noqa: BLE001
                        disponibles[espec.proveedor] = None
                        entrada["error"] = str(self._error_conexion(e, espec))
                ids = disponibles[espec.proveedor]
                entrada["ok"] = ids is not None
                if ids is not None and espec.modelo not in ids:
                    # LM Studio con carga JIT carga el modelo al primer uso: solo se advierte
                    entrada["aviso"] = f"'{espec.modelo}' no aparece en /models del proveedor"
            else:
                entrada["ok"] = bool(self._clave(espec.proveedor))
                if not entrada["ok"]:
                    entrada["error"] = f"Falta la clave de API de '{espec.proveedor}' en .env"
            informe["modelos"][nombre] = entrada
            informe["ok"] = informe["ok"] and entrada["ok"]
        return informe

    # ── internos ────────────────────────────────────────────────────────────
    def _clave(self, proveedor: str) -> str:
        return {
            "openai": self.cfg.openai_api_key,
            "openai_compat": self.cfg.openai_compat_api_key,
            "anthropic": self.cfg.anthropic_api_key,
            "google": self.cfg.google_api_key,
            "lmstudio": "lm-studio",
        }.get(proveedor, "")

    def _siguiente_fake(self) -> str:
        if not self._respuestas_fake:
            raise ErrorLLM("El proveedor 'fake' no tiene más respuestas guionadas (usa llm.guionar([...])).")
        return self._respuestas_fake.pop(0)

    def _error_conexion(self, e: Exception, espec: EspecModelo | None = None) -> ErrorLLM:
        espec = espec or self.espec("creativo")
        nombre = type(e).__name__
        conexion = any(k in nombre for k in ("Connection", "Timeout")) or "connect" in str(e).lower()
        if espec.proveedor == "lmstudio" and conexion:
            return ErrorLLM(
                f"LM Studio no responde en {self.cfg.lmstudio_base_url}. Abre LM Studio e inicia el "
                f"servidor (`lms server start`), luego carga el modelo (`lms load {espec.modelo}`)."
            )
        if conexion:
            return ErrorLLM(f"El proveedor '{espec.proveedor}' no responde: {e}")
        if "401" in str(e) or "auth" in str(e).lower():
            return ErrorLLM(f"Credenciales rechazadas por '{espec.proveedor}'. Revisa la clave en .env.")
        return ErrorLLM(f"Error de '{espec}': {nombre}: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Fábricas por proveedor
# ─────────────────────────────────────────────────────────────────────────────


def _base_url(proveedor: str, cfg: Settings) -> str | None:
    if proveedor == "lmstudio":
        return cfg.lmstudio_base_url
    if proveedor == "openai_compat":
        if not cfg.openai_compat_base_url:
            raise ErrorLLM("Define OPENAI_COMPAT_BASE_URL en .env para usar 'openai_compat'.")
        return cfg.openai_compat_base_url
    return None  # openai: URL por defecto del SDK


def _api_key(proveedor: str, cfg: Settings) -> str:
    if proveedor == "lmstudio":
        return "lm-studio"  # LM Studio no valida la clave, pero el SDK exige una
    clave = cfg.openai_api_key if proveedor == "openai" else cfg.openai_compat_api_key
    if not clave:
        raise ErrorLLM(f"Falta la clave de API de '{proveedor}' en .env.")
    return clave


def _cliente_openai(proveedor: str, cfg: Settings, timeout: float | None = None):
    from openai import OpenAI

    return OpenAI(
        base_url=_base_url(proveedor, cfg),
        api_key=_api_key(proveedor, cfg),
        timeout=timeout or cfg.timeout_s,
        max_retries=1,
    )


def _chat_openai(espec: EspecModelo, p: ParamsChat, cfg: Settings) -> BaseChatModel:
    from langchain_openai import ChatOpenAI

    extra = {"reasoning_effort": p.razonamiento} if p.razonamiento else {}
    return ChatOpenAI(
        model=espec.modelo,
        base_url=_base_url(espec.proveedor, cfg),
        api_key=_api_key(espec.proveedor, cfg),
        temperature=p.temperatura,
        **extra,
        max_tokens=cfg.max_tokens,
        timeout=cfg.timeout_s,
        max_retries=1,
    )


def _chat_anthropic(espec: EspecModelo, p: ParamsChat, cfg: Settings) -> BaseChatModel:
    try:
        from langchain_anthropic import ChatAnthropic
    except ImportError as e:
        raise ErrorLLM("Falta el extra de Anthropic: pip install -e .[anthropic]") from e
    if not cfg.anthropic_api_key:
        raise ErrorLLM("Falta ANTHROPIC_API_KEY en .env.")
    return ChatAnthropic(
        model=espec.modelo,
        api_key=cfg.anthropic_api_key,
        temperature=p.temperatura,
        max_tokens=cfg.max_tokens,
        timeout=cfg.timeout_s,
        max_retries=1,
    )


def _chat_google(espec: EspecModelo, p: ParamsChat, cfg: Settings) -> BaseChatModel:
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except ImportError as e:
        raise ErrorLLM("Falta el extra de Google: pip install -e .[google]") from e
    if not cfg.google_api_key:
        raise ErrorLLM("Falta GOOGLE_API_KEY en .env.")
    return ChatGoogleGenerativeAI(
        model=espec.modelo,
        google_api_key=cfg.google_api_key,
        temperature=p.temperatura,
        max_output_tokens=cfg.max_tokens,
    )


def _chat_fake(espec: EspecModelo, p: ParamsChat, cfg: Settings) -> BaseChatModel:
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    return FakeListChatModel(responses=["(fake)"])


# ─────────────────────────────────────────────────────────────────────────────
# Auxiliares
# ─────────────────────────────────────────────────────────────────────────────


def _nombre_valido(nombre: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", nombre)[:64] or "salida"


def _resumir_error(e: Exception) -> str:
    if isinstance(e, jsonschema.ValidationError):
        ruta = "/".join(str(p) for p in e.absolute_path) or "(raíz)"
        return f"en {ruta}: {e.message}"
    if isinstance(e, ValidationError):
        return "; ".join(f"{'/'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors()[:5])
    return str(e)


def _vector_fake(texto: str, dim: int = 64) -> list[float]:
    """Vector determinista a partir de trigramas (para pruebas sin servidor)."""
    v = [0.0] * dim
    t = f"  {texto.lower()}  "
    for i in range(len(t) - 2):
        h = int(hashlib.md5(t[i : i + 3].encode()).hexdigest(), 16)
        v[h % dim] += 1.0
    norma = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norma for x in v]


_actual: AdaptadorLLM | None = None


def obtener() -> AdaptadorLLM:
    """El adapter que usan los nodos (se crea al primer uso con la configuración de `.env`)."""
    global _actual
    if _actual is None:
        _actual = AdaptadorLLM()
    return _actual


def establecer(adaptador: AdaptadorLLM | None) -> None:
    """Reemplaza el adapter global (pruebas, evaluación, cambio de proveedor en caliente)."""
    global _actual
    _actual = adaptador


if __name__ == "__main__":  # python -m walker.llm → diagnóstico rápido
    print(json.dumps(obtener().salud(), ensure_ascii=False, indent=2))
