"""API REST + SSE (docs/api.md) sobre el mundo demo, con el grafo real y un LLM guionado."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import crear_app
from tests.llm_guionado import LLMGuionado, c, evento, intencion
from walker import llm as llm_mod
from walker.config import RAIZ, get_settings
from walker.graph import construir
from walker.store.db import Canon, ruta_canon
from walker.tools.canon import VistaCanon, cargar_semilla

SEMILLA = RAIZ / "seeds" / "mundo_demo.json"
SIN_SEMANTICA = {"contradicciones": {"contradicciones": []}, "consecuencias": {"consecuencias": []}}


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    cargar_semilla(SEMILLA, data_dir=tmp_path)
    with TestClient(crear_app(construir())) as cl:
        yield cl
    llm_mod.establecer(None)


def eventos_sse(texto: str) -> list[tuple[str, dict]]:
    salida = []
    for bloque in texto.replace("\r\n", "\n").split("\n\n"):
        ev = data = None
        for linea in bloque.split("\n"):
            if linea.startswith("event:"):
                ev = linea[6:].strip()
            elif linea.startswith("data:"):
                data = linea[5:].strip()
        if ev:
            salida.append((ev, json.loads(data) if data else {}))
    return salida


def chat(cl, ruta: str, cuerpo: dict) -> list[tuple[str, dict]]:
    r = cl.post(ruta, json=cuerpo)
    assert r.status_code == 200, r.text
    return eventos_sse(r.text)


# ── REST ────────────────────────────────────────────────────────────────────


def test_mundos_y_detalle(cliente):
    [m] = cliente.get("/mundos").json()
    assert m["id"] == "demo" and m["conteos"]["leyes"] == 4
    d = cliente.get("/mundos/demo").json()
    assert d["calendario"]["eras"][1]["abrev"] == "TC" and d["ramas"] == []
    assert d["rango"]["min"] <= 0 <= 347 <= d["rango"]["max"]
    assert cliente.get("/mundos/no_existe").status_code == 404


def test_ontologia_combina_herencia(cliente):
    tipos = {t["id"]: t for t in cliente.get("/mundos/demo/ontologia").json()["tipos"]}
    deidad = tipos["deidad"]
    assert deidad["raiz"] == "personaje" and deidad["n_entidades"] == 3
    assert {"dominios", "motivacion"} <= set(deidad["esquema_atributos"]["properties"])


def test_grafo_en_el_tiempo(cliente):
    def kethrin(anio):
        g = cliente.get("/mundos/demo/grafo", params={"anio": anio}).json()
        return next(n for n in g["nodos"] if n["id"] == "kethrin")
    assert kethrin(330)["vivo"] and not kethrin(350)["vivo"]


def test_atlas_filtra_subtipos_y_texto(cliente):
    personajes = {e["id"] for e in cliente.get("/mundos/demo/entidades", params={"tipo": "personaje"}).json()}
    assert {"kethrin", "nerea"} <= personajes  # deidad es subtipo de personaje
    gaviota = cliente.get("/mundos/demo/entidades", params={"q": "gaviota"}).json()
    assert [e["id"] for e in gaviota] == ["gaviota_roja", "sabeth"]  # Sabeth la menciona en su resumen


def test_ficha_en_un_anio(cliente):
    f = cliente.get("/mundos/demo/entidades/kethrin", params={"anio": 330}).json()
    assert f["existe"] and f["edad"] == 50 and f["fecha"] == "330 TC"
    gobierno = next(h for h in f["hechos"] if h["predicado"] == "gobierna")
    assert gobierno["vigente"] and gobierno["objeto_nombre"] == "Reino de Vaelm"
    assert [e["evento_id"] for e in f["eventos"]] == ["coronacion_de_kethrin", "caida_primera_luna"]
    assert f["historial"][0]["propuesto_por"] == "semilla"
    assert not cliente.get("/mundos/demo/entidades/kethrin", params={"anio": 345}).json()["existe"]
    assert cliente.get("/mundos/demo/entidades/fantasma").status_code == 404


def test_linea_tiempo_y_hallazgos(cliente):
    lt = cliente.get("/mundos/demo/linea_tiempo", params={"desde": 300}).json()
    anios = [e["anio_inicio"] for e in lt["eventos"]]
    assert anios == sorted(anios) and min(anios) >= 300 and lt["eventos"][0]["fecha"].endswith("TC")
    assert sum(d["n"] for d in lt["densidad"]) == len(anios)
    h = cliente.get("/mundos/demo/hallazgos").json()
    assert not [x for x in h["hallazgos"] if x["severidad"] == "error"]


def test_snapshots_restaurar_exige_aprobacion(cliente):
    snap = cliente.post("/mundos/demo/snapshots", json={"nombre": "antes de la guerra"}).json()
    assert cliente.get("/mundos/demo/snapshots").json()[0]["snapshot_id"] == snap["snapshot_id"]
    diff = cliente.get("/mundos/demo/snapshots/comparar", params={"a": snap["snapshot_id"]}).json()
    assert diff["entidades"]["añadidas"] == [] and diff["conteos"]["a"] == diff["conteos"]["b"]
    ruta = f"/mundos/demo/snapshots/{snap['snapshot_id']}/restaurar"
    assert cliente.post(ruta).status_code == 422
    assert cliente.post(ruta, json={"accion": "rechazar"}).status_code == 422
    r = cliente.post(ruta, json={"accion": "aprobar"}).json()
    assert r["restaurado"] == snap["snapshot_id"] and r["respaldo"]["automatico"]


def test_ramas(cliente):
    assert cliente.post("/mundos/demo/ramas", json={"nombre": "que si Kethrin vive"}).json() == {
        "rama": "que_si_kethrin_vive"}
    assert "que_si_kethrin_vive" in cliente.get("/mundos/demo/ramas").json()
    assert cliente.get("/mundos/demo/grafo", params={"rama": "que_si_kethrin_vive"}).status_code == 200
    assert cliente.post("/mundos/demo/ramas", json={"nombre": "que si Kethrin vive"}).status_code == 409


def test_paquetes_y_eval(cliente):
    ids = {p["id"] for p in cliente.get("/paquetes").json()}
    assert {"fantasia", "ciencia_ficcion", "maritimo_aventura"} <= ids
    assert cliente.get("/eval/ultimo").json() is None


# ── chat SSE ────────────────────────────────────────────────────────────────


def test_chat_consulta_emite_contrato(cliente):
    llm_mod.establecer(LLMGuionado(
        {"intencion": intencion("consulta", "¿Quién gobernaba Vaelm cuando cayó la Primera Luna?")},
        "Gobernaba Kethrin [E:kethrin] [H:H-0011]."))
    evs = chat(cliente, "/chat/stream", {"mundo_id": "demo", "mensaje": "¿Quién gobernaba Vaelm en 330?"})
    nombres = [e for e, _ in evs]
    assert nombres[0] == "inicio" and nombres[-1] == "fin"
    assert {"nodo_inicio", "nodo_fin", "intencion", "contexto", "token", "respuesta"} <= set(nombres)
    respuesta = dict(evs)["respuesta"]
    assert {(x["tipo"], x["id"]) for x in respuesta["citas"]} == {("E", "kethrin"), ("H", "H-0011")}
    assert dict(evs)["fin"]["estado"] == "completo"


def test_chat_suceso_espera_aprobacion_y_aplica(cliente):
    llm_mod.establecer(LLMGuionado({
        "intencion": intencion("suceso", "Aldric muere en la Batalla de los Tres Soles en 360"),
        "propuesta": {"cambios": [
            evento("batalla_tres_soles", "Batalla de los Tres Soles", 360, lugar_id="vaelm",
                   participantes=[{"entidad_id": "aldric", "rol": "victima"}], causas=["guerra_de_las_brumas"]),
            c("modificar", "entidad", id="aldric", muere_en=360)]},
        **SIN_SEMANTICA}))
    evs = chat(cliente, "/chat/stream", {"mundo_id": "demo", "mensaje": "Aldric muere en 360"})
    d = dict(evs)
    tid = d["inicio"]["thread_id"]
    assert d["fin"] == {"thread_id": tid, "estado": "esperando_aprobacion"}
    assert d["interrupt"]["tipo"] == "aprobacion_canon" and d["interrupt"]["thread_id"] == tid
    canon = Canon(ruta_canon("demo", data_dir=Path(get_settings().data_dir)))
    assert VistaCanon.desde_canon(canon).entidades["aldric"]["muere_en"] is None  # nada escrito aún

    evs = chat(cliente, "/chat/resume", {"thread_id": tid, "accion": "aprobar"})
    d = dict(evs)
    assert "aldric" in d["aplicado"]["ids_tocados"] and d["fin"]["estado"] == "completo"
    assert d["aplicado"]["mundo_id"] == "demo" and d["aplicado"]["snapshot_nombre"].startswith("auto")
    assert VistaCanon.desde_canon(canon).entidades["aldric"]["muere_en"] == 360
    assert cliente.post("/chat/resume", json={"thread_id": tid, "accion": "aprobar"}).status_code == 409


def test_chat_rechaza_campos_extra(cliente):
    assert cliente.post("/chat/stream", json={"mundo_id": "demo", "mensaje": "hola", "x": 1}).status_code == 422
    assert cliente.post("/chat/resume", json={"thread_id": "t", "accion": "borrar"}).status_code == 422


def test_hecho_citado(cliente):
    h = cliente.get("/mundos/demo/hechos/H-0011", params={"anio": 330}).json()
    assert h["sujeto_nombre"] == "Kethrin" and h["objeto_nombre"] == "Reino de Vaelm" and h["vigente"]
    assert cliente.get("/mundos/demo/hechos/H-9999").status_code == 404
