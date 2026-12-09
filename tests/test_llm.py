"""Pruebas del adapter de modelos (walker/llm.py)."""

import json

import pytest
from pydantic import BaseModel, ConfigDict

from walker.config import Settings
from walker.llm import (
    AdaptadorLLM,
    ErrorLLM,
    SalidaInvalida,
    extraer_json,
    limpiar_texto,
    parse_espec,
)

ESQUEMA = {
    "type": "object",
    "properties": {"nombre": {"type": "string"}, "anio": {"type": "integer"}},
    "required": ["nombre", "anio"],
    "additionalProperties": False,
}


def cfg(**kw) -> Settings:
    base = {"LLM_PROVEEDOR": "fake", "LLM_PRINCIPAL": "fake:guion", "EMBEDDINGS": "fake:hash"}
    return Settings(**{**base, **kw})


# ── especificaciones ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("qwen/qwen3.5-9b", ("lmstudio", "qwen/qwen3.5-9b")),
        ("lmstudio:qwen/qwen3.5-9b", ("lmstudio", "qwen/qwen3.5-9b")),
        ("anthropic:claude-haiku-5-5", ("anthropic", "claude-haiku-5-5")),
        ("qwen3:8b", ("lmstudio", "qwen3:8b")),  # ':' de un id de modelo, no de proveedor
        ("openai_compat:meta/llama:70b", ("openai_compat", "meta/llama:70b")),
    ],
)
def test_parse_espec(texto, esperado):
    e = parse_espec(texto, "lmstudio")
    assert (e.proveedor, e.modelo) == esperado


def test_parse_espec_rechaza_vacio_y_proveedor_desconocido():
    with pytest.raises(ErrorLLM):
        parse_espec("  ", "lmstudio")
    with pytest.raises(ErrorLLM):
        parse_espec("modelo", "ollama")


def test_auxiliar_cae_al_principal_si_esta_vacio():
    a = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b", LLM_AUXILIAR=""))
    assert str(a.espec("auxiliar")) == "lmstudio:qwen/qwen3.5-9b"
    b = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b", LLM_AUXILIAR="anthropic:claude-haiku-5-5"))
    assert b.espec("auxiliar").proveedor == "anthropic"


def test_temperatura_por_rol():
    a = AdaptadorLLM(cfg(LLM_TEMPERATURA_CREATIVA=0.8, LLM_TEMPERATURA_CONTROL=0.0))
    assert a.temperatura("creativo") == 0.8
    assert a.temperatura("control") == 0.0
    assert a.temperatura("auxiliar") == 0.0


# ── limpieza y extracción ────────────────────────────────────────────────────


def test_limpiar_texto_quita_razonamiento():
    assert limpiar_texto("<think>plan secreto</think>\nHola") == "Hola"
    assert limpiar_texto("Hola <think>sin cerrar") == "Hola"


@pytest.mark.parametrize(
    "texto",
    [
        '{"nombre": "Vaelm", "anio": 312}',
        '```json\n{"nombre": "Vaelm", "anio": 312}\n```',
        'Aquí va: {"nombre": "Vaelm", "anio": 312} ¡listo!',
        '<think>mmm</think>{"nombre": "Vaelm", "anio": 312}',
    ],
)
def test_extraer_json(texto):
    assert extraer_json(texto) == {"nombre": "Vaelm", "anio": 312}


def test_extraer_json_sin_json():
    with pytest.raises(ValueError):
        extraer_json("no hay nada aquí")


# ── salida estructurada con corrección ───────────────────────────────────────


def test_estructurado_valido_a_la_primera():
    a = AdaptadorLLM(cfg())
    a.guionar(['{"nombre": "Kethrin", "anio": 340}'])
    assert a.estructurado("control", ESQUEMA, [("user", "x")]) == {"nombre": "Kethrin", "anio": 340}


def test_estructurado_corrige_una_vez():
    a = AdaptadorLLM(cfg())
    a.guionar(['{"nombre": "Kethrin", "anio": "trescientos"}', '{"nombre": "Kethrin", "anio": 340}'])
    assert a.estructurado("control", ESQUEMA, [("user", "x")])["anio"] == 340


LISTA = {"type": "object", "required": ["cambios"], "additionalProperties": False,
         "properties": {"cambios": {"type": "array", "items": ESQUEMA}}}


@pytest.mark.parametrize("crudo", [
    '{"nombre": "Kethrin", "anio": 340}',                                   # elemento suelto
    '[{"nombre": "Kethrin", "anio": 340}, {"nombre": "Aldric", "anio": 360}]',  # lista sin envolver
    '{"nombre": "Kethrin", "anio": 340}\n{"nombre": "Aldric", "anio": 360}',    # varios objetos seguidos
])
def test_estructurado_envuelve_elementos_sueltos(crudo):
    a = AdaptadorLLM(cfg())
    a.guionar([crudo])  # un solo guion: no debe hacer falta el intento de corrección
    datos = a.estructurado("control", LISTA, [("user", "x")])
    assert datos["cambios"][0] == {"nombre": "Kethrin", "anio": 340}
    assert len(datos["cambios"]) == (1 if crudo.count("{") == 1 else 2)


def test_estructurado_recorta_textos_y_listas_largas_sin_reintentar():
    """Un texto que se pasa de `maxLength` se recorta en palabra completa: no vale un intento de corrección."""
    esquema = {"type": "object", "required": ["ideas"], "additionalProperties": False, "properties": {
        "ideas": {"type": "array", "maxItems": 2, "items": {
            "type": "object", "required": ["descripcion", "id"], "additionalProperties": False,
            "properties": {"descripcion": {"type": "string", "maxLength": 30}, "id": {"type": "string"}}}}}}
    largo = "La marea se retira de las islas y nadie recuerda por qué"
    a = AdaptadorLLM(cfg())
    a.guionar([json.dumps({"ideas": [{"descripcion": largo, "id": "x"}, {"descripcion": "b", "id": "y"},
                                     {"descripcion": "c", "id": "z"}]})])
    datos = a.estructurado("control", esquema, [("user", "x")])
    d = datos["ideas"][0]["descripcion"]
    assert len(d) <= 30 and d.endswith("…") and largo.startswith(d[:-1].rstrip())
    assert [i["id"] for i in datos["ideas"]] == ["x", "y"]  # maxItems: se quedan las primeras


def test_estructurado_falla_tras_dos_intentos():
    a = AdaptadorLLM(cfg())
    a.guionar(["no es json", '{"nombre": "Kethrin"}'])
    with pytest.raises(SalidaInvalida) as exc:
        a.estructurado("control", ESQUEMA, [("user", "x")], nombre="ficha")
    assert "anio" in str(exc.value)
    assert exc.value.crudo == '{"nombre": "Kethrin"}'


def test_estructurado_con_pydantic():
    class Ficha(BaseModel):
        model_config = ConfigDict(extra="forbid")
        nombre: str
        anio: int

    a = AdaptadorLLM(cfg())
    a.guionar(['{"nombre": "Vaelm", "anio": 1, "extra": 2}', '{"nombre": "Vaelm", "anio": 1}'])
    ficha = a.estructurado("control", Ficha, [("user", "x")])
    assert isinstance(ficha, Ficha) and ficha.nombre == "Vaelm"


# ── embeddings y fábricas ────────────────────────────────────────────────────


def test_embeddings_fake_deterministas_y_normalizados():
    a = AdaptadorLLM(cfg())
    v1, v2, v3 = a.embeber(["Vaelm", "Vaelm", "Kethrin"])
    assert v1 == v2 and v1 != v3
    assert abs(sum(x * x for x in v1) - 1.0) < 1e-9


def test_fabrica_inyectada_para_proveedor_nuevo():
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    llamadas = []

    def fabrica(espec, params, cfg_):
        llamadas.append((espec.modelo, params.temperatura, params.razonamiento))
        return FakeListChatModel(responses=["hola desde mi proveedor"])

    a = AdaptadorLLM(cfg(LLM_PRINCIPAL="openai:mi-modelo"), fabricas={"openai": fabrica})
    assert a.generar("creativo", [("user", "x")]) == "hola desde mi proveedor"
    assert llamadas == [("mi-modelo", 0.8, "none")]


def test_razonamiento_se_envia_solo_si_esta_definido():
    con = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b", LLM_RAZONAMIENTO_CONTROL="none"))
    assert con.chat("control").reasoning_effort == "none"
    sin = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b", LLM_RAZONAMIENTO_CONTROL=""))
    assert sin.chat("control").reasoning_effort is None


def test_metodo_json_local_gramatica_salvo_que_se_pida_prompt():
    local = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b"))
    assert [local._metodo_json("creativo", i) for i in (0, 1)] == ["response_format", "prompt"]
    rapido = AdaptadorLLM(cfg(LLM_PRINCIPAL="lmstudio:qwen/qwen3.5-9b", LLM_JSON_METODO="prompt"))
    assert [rapido._metodo_json("creativo", i) for i in (0, 1)] == ["prompt", "response_format"]
    nube = AdaptadorLLM(cfg(LLM_PRINCIPAL="openai:gpt-x", OPENAI_API_KEY="k"))
    assert nube._metodo_json("creativo", 0) == "response_format"  # en la nube la gramática no encarece
    anthropic = AdaptadorLLM(cfg(LLM_PRINCIPAL="anthropic:claude-haiku-5-5"))
    assert anthropic._metodo_json("creativo", 0) == "function_calling"


def test_proveedor_sin_clave_da_error_accionable():
    a = AdaptadorLLM(cfg(LLM_PRINCIPAL="openai:mi-modelo", OPENAI_API_KEY=""))
    with pytest.raises(ErrorLLM, match="clave"):
        a.chat("control")


# ── en vivo (LM Studio) ──────────────────────────────────────────────────────


@pytest.fixture
def lmstudio():
    a = AdaptadorLLM()
    if a.espec("control").proveedor != "lmstudio" or not a.salud()["modelos"]["principal"]["ok"]:
        pytest.skip("LM Studio no disponible")
    return a


@pytest.mark.vivo
def test_vivo_estructurado_lmstudio(lmstudio):
    datos = lmstudio.estructurado(
        "control",
        ESQUEMA,
        [("system", "Eres un generador de datos."), ("user", "Inventa una ciudad fundada en el año 312.")],
        nombre="ciudad",
    )
    assert isinstance(datos["anio"], int)


@pytest.mark.vivo
def test_vivo_embeddings_lmstudio(lmstudio):
    v = lmstudio.embeber(["Vaelm es una ciudad portuaria"])
    assert len(v) == 1 and len(v[0]) > 100
