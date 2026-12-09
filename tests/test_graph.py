"""Grafo de Walker con un LLM guionado: rutas, aprobación humana e invariante de escritura."""

from __future__ import annotations

import pytest
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from tests.conftest import CALENDARIO, SEMILLA_FANTASIA
from tests.llm_guionado import LLMGuionado, c, entidad, evento, intencion
from walker import llm as llm_mod
from walker.config import get_settings
from walker.graph import construir
from walker.nodes import aplicar
from walker.schemas import Mundo
from walker.store.db import Canon, ruta_canon
from walker.tools.canon import VistaCanon, aplicar_cambios, cambios_de_semilla, crear_mundo
from walker.tools.snapshots import GestorSnapshots


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "data_dir", tmp_path)
    mundo = Mundo(id="demo", nombre="El Mar Partido", generos=["fantasia", "maritimo_aventura"])
    canon = crear_mundo(mundo, calendario=CALENDARIO, data_dir=tmp_path)
    with canon.escritura() as conn:
        aplicar_cambios(conn, cambios_de_semilla(SEMILLA_FANTASIA))
    yield canon
    llm_mod.establecer(None)


def correr(grafo, entrada, hilo="t1"):
    """Ejecuta hasta el final o hasta un interrupt; devuelve (estado, interrupt|None, eventos custom)."""
    cfg = {"configurable": {"thread_id": hilo}}
    eventos, pausa = [], None
    for chunk in grafo.stream(entrada, cfg, stream_mode=["updates", "custom"], version="v2"):
        if chunk["type"] == "custom":
            eventos.append(chunk["data"])
        elif "__interrupt__" in chunk["data"]:
            pausa = chunk["data"]["__interrupt__"][0].value
    return grafo.get_state(cfg).values, pausa, eventos


def mensaje(texto, mundo_id="demo"):
    return {"messages": [HumanMessage(texto)], "mundo_id": mundo_id, "rama": "canon"}


def usar(guion, texto="Respuesta."):
    falso = LLMGuionado(guion, texto)
    llm_mod.establecer(falso)
    return falso


SIN_SEMANTICA = {"contradicciones": {"contradicciones": []}, "consecuencias": {"consecuencias": []}}


# ── consulta ────────────────────────────────────────────────────────────────


def test_consulta_temporal_con_citas(entorno):
    usar({"intencion": intencion("consulta", "¿Quién gobernaba Vaelm cuando cayó la Primera Luna?")},
         texto="Kethrin [E:kethrin] gobernaba Vaelm [E:vaelm] según [H:H-0001]. [E:inventada]")
    estado, pausa, eventos = correr(construir(), mensaje("¿Quién gobernaba Vaelm cuando cayó la Primera Luna?"))
    assert pausa is None and estado["anio"] == 330
    assert any("H-0001" in c_["texto"] for c_ in estado["contexto"])
    assert {(x["tipo"], x["id"]) for x in estado["citas"]} == {("E", "kethrin"), ("E", "vaelm"), ("H", "H-0001")}
    nombres = [e["datos"]["nodo"] for e in eventos if e["evento"] == "nodo_inicio"]
    assert nombres == ["walker", "consultar", "responder"]
    assert any(e["evento"] == "token" for e in eventos)


# ── suceso → cronista → aprobación → aplicar ────────────────────────────────

MUERTE_ALDRIC = [
    evento("batalla_tres_soles", "Batalla de los Tres Soles", 360, lugar_id="vaelm",
           participantes=[{"entidad_id": "aldric", "rol": "victima"}], causas=["caida_primera_luna"]),
    c("modificar", "entidad", id="aldric", muere_en=360),
]


def test_suceso_requiere_aprobacion_y_aplica(entorno):
    usar({"intencion": intencion("suceso", "Aldric muere en la Batalla de los Tres Soles en 360"),
          "propuesta": {"cambios": MUERTE_ALDRIC}, **SIN_SEMANTICA})
    grafo = construir()
    estado, pausa, eventos = correr(grafo, mensaje("Aldric muere en la Batalla de los Tres Soles"))

    # se detiene antes de escribir: el canon sigue igual
    assert pausa["tipo"] == "aprobacion_canon"
    assert VistaCanon.desde_canon(entorno).entidades["aldric"]["muere_en"] is None
    # el cronista cerró por código el gobierno de Aldric (H-0002)
    cierre = pausa["consecuencias"][0]
    assert cierre["cambios"][0]["datos"] == {"id": "H-0002", "valido_hasta": 360}
    assert not [h for h in pausa["hallazgos"] if h["severidad"] == "error"]
    assert any(e["evento"] == "propuesta" for e in eventos)

    estado, pausa, eventos = correr(grafo, Command(resume={"accion": "aprobar"}))
    vista = VistaCanon.desde_canon(entorno)
    assert vista.entidades["aldric"]["muere_en"] == 360
    assert vista.hechos["H-0002"]["valido_hasta"] == 360
    assert "batalla_tres_soles" in vista.eventos
    snap = estado["snapshot_previo"]
    assert snap and GestorSnapshots("demo").listar()[0]["snapshot_id"] == snap
    assert any(e["evento"] == "aplicado" for e in eventos)
    with entorno.lectura() as conn:
        assert {r["aprobado_por"] for r in conn.execute("SELECT aprobado_por FROM registro")} == {"humano", None}


HEREDERA = {"descripcion": "Nace una heredera en el luto.", "afecta": ["aldric"],
            "cambios": [entidad("ilsa", "personaje", "Ilsa", nace_en=360)]}
ROTA = {"descripcion": "Algo que rompe el canon.", "afecta": ["aldric"],
        "cambios": [c("crear", "hecho", sujeto_id="aldric", predicado="ubicado_en", objeto_id="isla_fantasma",
                      valor=None, valido_desde=361, valido_hasta=None)]}


def test_consecuencias_del_llm_validadas_y_descartables(entorno):
    usar({"intencion": intencion("suceso", "Aldric muere"), "propuesta": {"cambios": MUERTE_ALDRIC},
          "contradicciones": {"contradicciones": []}, "consecuencias": {"consecuencias": [HEREDERA, ROTA]}})
    grafo = construir()
    _, pausa, eventos = correr(grafo, mensaje("Aldric muere en 360"))
    # la consecuencia que rompe el canon se descarta por código; quedan el cierre (0) y la heredera (1)
    assert [x["descripcion"] for x in pausa["consecuencias"]][1:] == ["Nace una heredera en el luto."]
    assert any(e["evento"] == "nota" and "Descarto 1 consecuencia" in e["datos"]["texto"] for e in eventos)
    correr(grafo, Command(resume={"accion": "aprobar", "consecuencias_descartadas": [1]}))
    vista = VistaCanon.desde_canon(entorno)
    assert vista.entidades["aldric"]["muere_en"] == 360 and "ilsa" not in vista.entidades


def test_descartar_un_cierre_obligatorio_bloquea_la_escritura(entorno):
    """Sin cerrar su gobierno, Aldric gobernaría muerto: aplicar lo bloquea aunque el humano apruebe."""
    usar({"intencion": intencion("suceso", "Aldric muere"), "propuesta": {"cambios": MUERTE_ALDRIC},
          **SIN_SEMANTICA})
    grafo = construir()
    correr(grafo, mensaje("Aldric muere en 360"))
    estado, _, eventos = correr(grafo, Command(resume={"accion": "aprobar", "consecuencias_descartadas": [0]}))
    assert VistaCanon.desde_canon(entorno).entidades["aldric"]["muere_en"] is None
    assert estado["error_aplicar"] and any(e["evento"] == "error" and "Bloqueado" in e["datos"]["mensaje"]
                                           for e in eventos)


def test_rechazar_no_escribe(entorno):
    usar({"intencion": intencion("suceso", "Aldric muere"), "propuesta": {"cambios": MUERTE_ALDRIC},
          **SIN_SEMANTICA})
    grafo = construir()
    correr(grafo, mensaje("Aldric muere en 360"))
    estado, _, _ = correr(grafo, Command(resume={"accion": "rechazar"}))
    assert VistaCanon.desde_canon(entorno).entidades["aldric"]["muere_en"] is None
    assert "no cambió" in estado["respuesta"]
    assert GestorSnapshots("demo").listar() == []


def test_editar_vuelve_al_arquitecto_con_la_nota(entorno):
    vistos = []

    def propuesta(mensajes):
        vistos.append(mensajes[0].content)
        return {"cambios": [entidad("orla", "isla", "Orla")]}

    usar({"intencion": intencion("crear", "Crea la isla Orla"), "propuesta": propuesta, **SIN_SEMANTICA})
    grafo = construir()
    correr(grafo, mensaje("Crea la isla Orla"))
    _, pausa, _ = correr(grafo, Command(resume={"accion": "editar", "nota": "que sea volcánica"}))
    assert pausa["tipo"] == "aprobacion_canon" and len(vistos) == 2
    assert "que sea volcánica" in vistos[1]


# ── límites: la ley bloquea y el arquitecto no puede esquivarla ─────────────

MAGIA_SIN_PRECIO = [evento("hechizo_de_aldric", "Hechizo de Aldric", 345, lugar_id="vaelm",
                           participantes=[{"entidad_id": "aldric", "rol": "invocador"}],
                           acciones=[{"actor": "aldric", "verbos": ["invocar"], "sistema": "marea_rota",
                                      "costo": [], "objetivo": None, "alcance_km": 2, "destino": None}])]


def test_violacion_de_ley_se_muestra_y_bloquea_aunque_se_apruebe(entorno):
    falso = usar({"intencion": intencion("crear", "Aldric usa la Marea Rota sin pagar el precio"),
                  "propuesta": {"cambios": MAGIA_SIN_PRECIO}, **SIN_SEMANTICA})
    grafo = construir()
    _, pausa, eventos = correr(grafo, mensaje("Haz que Aldric use magia sin pagar el precio"))
    assert falso.llamadas.count("propuesta") == 1  # el pedido mismo viola la ley: reintentar no lo arregla
    leyes = [h for h in pausa["hallazgos"] if h["tipo"] == "ley"]
    assert leyes and leyes[0]["regla_o_hecho"] == "L-001" and leyes[0]["severidad"] == "error"
    assert any(e["evento"] == "hallazgo" and e["datos"]["regla_o_hecho"] == "L-001" for e in eventos)
    estado, _, _ = correr(grafo, Command(resume={"accion": "aprobar"}))
    assert "hechizo_de_aldric" not in VistaCanon.desde_canon(entorno).eventos
    assert "L-001" in estado["error_aplicar"] or "Marea Rota" in estado["error_aplicar"]


def test_ley_violada_por_un_adorno_del_arquitecto_se_reintenta(entorno):
    """El usuario no pidió magia: si el arquitecto la agrega y viola una ley, vuelve a intentarlo."""
    limpio = [evento("coronacion_350", "Coronación de 350", 350, lugar_id="vaelm",
                     participantes=[{"entidad_id": "aldric", "rol": "coronado"}])]
    falso = usar({"intencion": intencion("suceso", "Aldric se corona de nuevo en 350"),
                  "propuesta": [{"cambios": MAGIA_SIN_PRECIO}, {"cambios": limpio}], **SIN_SEMANTICA})
    _, pausa, _ = correr(construir(), mensaje("Aldric se corona de nuevo en el año 350"))
    assert falso.llamadas.count("propuesta") == 2
    assert not [h for h in pausa["hallazgos"] if h["severidad"] == "error"]


def test_el_arquitecto_ve_el_mensaje_original(entorno):
    """La reescritura del supervisor puede perder datos (un año): el arquitecto recibe también el original."""
    vistos = []

    def proponer(mensajes):
        vistos.append(mensajes[-1].content)
        return {"cambios": [c("modificar", "entidad", id="aldric", muere_en=352)]}

    usar({"intencion": intencion("suceso", "Aldric muere en batalla"), "propuesta": proponer, **SIN_SEMANTICA})
    correr(construir(), mensaje("Aldric muere en la Batalla de los Tres Soles en el año 352"))
    assert "Aldric muere en batalla" in vistos[0] and "352" in vistos[0]


def test_un_adorno_roto_se_poda_sin_reintentar(entorno):
    """Una relación inválida que el usuario no pidió se quita por código: no cuesta otro viaje al LLM."""
    suceso = evento("coronacion_350", "Coronación de 350", 350, lugar_id="vaelm",
                    participantes=[{"entidad_id": "aldric", "rol": "coronado"}])
    adorno = c("crear", "hecho", sujeto_id="aldric", predicado="ubicado_en", objeto_id="isla_inventada",
               valor=None, valido_desde=350, valido_hasta=None)
    falso = usar({"intencion": intencion("suceso", "Aldric se corona de nuevo en 350"),
                  "propuesta": {"cambios": [suceso, adorno]}, **SIN_SEMANTICA})
    _, pausa, eventos = correr(construir(), mensaje("Aldric se corona de nuevo en el año 350"))
    assert falso.llamadas.count("propuesta") == 1
    assert [x["tipo_objeto"] for x in pausa["propuesta"]] == ["evento"]
    assert any(e["evento"] == "nota" and "Descarto 1 cambio accesorio" in e["datos"]["texto"] for e in eventos)


def test_errores_reparables_si_reintentan(entorno):
    """Un error en lo esencial (un evento en un lugar que no existe) no se poda: vuelve al generador."""
    falso = usar({"intencion": intencion("suceso", "Ilsa llega a Atlantis en 350"),
                  "propuesta": {"cambios": [entidad("ilsa", "personaje", "Ilsa"),
                                            evento("llegada", "Llegada", 350, lugar_id="atlantis")]},
                  **SIN_SEMANTICA})
    correr(construir(), mensaje("Ilsa llega a Atlantis en 350"))
    assert falso.llamadas.count("propuesta") == 1 + get_settings().max_reintentos


# ── invariante de escritura ─────────────────────────────────────────────────


def test_aplicar_sin_aprobacion_es_un_error(entorno):
    with pytest.raises(aplicar.EscrituraNoAutorizada):
        aplicar.nodo({"mundo_id": "demo", "rama": "canon", "decision_humana": "editar",
                      "propuesta": [entidad("orla", "isla", "Orla")]})
    assert not VistaCanon.desde_canon(entorno).existe("orla")


def test_ningun_nodo_salvo_aplicar_abre_escritura():
    import inspect
    import pkgutil

    from walker import nodes as paquete
    for mod in pkgutil.iter_modules(paquete.__path__):
        fuente = inspect.getsource(__import__(f"walker.nodes.{mod.name}", fromlist=["x"]))
        if mod.name != "aplicar":
            assert ".escritura(" not in fuente, f"walker/nodes/{mod.name}.py abre una conexión de escritura"


# ── otras rutas ─────────────────────────────────────────────────────────────


def test_crear_lote_en_paralelo(entorno):
    def por_pedido(mensajes):
        pedido = mensajes[-1].content
        nombre = "Orla" if "Orla" in pedido else "Brumaria"
        return {"cambios": [entidad(nombre.lower(), "isla", nombre)]}

    usar({"intencion": intencion("crear_lote", "Crea dos islas", lote=["Crea la isla Orla", "Crea la isla Brumaria"]),
          "propuesta": por_pedido, **SIN_SEMANTICA})
    _, pausa, eventos = correr(construir(), mensaje("Crea dos islas: Orla y Brumaria"))
    assert sorted(c_["datos"]["id"] for c_ in pausa["propuesta"]) == ["brumaria", "orla"]
    assert sum(1 for e in eventos if e["evento"] == "nodo_inicio" and e["datos"]["nodo"] == "arquitecto_lote") == 2


def test_fuera_de_alcance(entorno):
    usar({"intencion": intencion("fuera_de_alcance", "Copia la Tierra Media")}, texto="No copio mundos ajenos.")
    estado, pausa, _ = correr(construir(), mensaje("Copia la Tierra Media"))
    assert pausa is None and estado["respuesta"] == "No copio mundos ajenos."


def test_snapshot_por_chat(entorno):
    usar({"intencion": intencion("snapshot", "Guarda una versión llamada Antes de la guerra"),
          "snapshot": {"accion": "crear", "nombre": "Antes de la guerra", "nota": "", "ref": None, "ref_b": None}})
    estado, _, _ = correr(construir(), mensaje("Guarda una versión: Antes de la guerra"))
    assert GestorSnapshots("demo").listar()[0]["nombre"] == "Antes de la guerra"
    assert "Antes de la guerra" in estado["respuesta"]


def test_que_si_trabaja_en_una_rama(entorno):
    usar({"intencion": intencion("que_si", "¿Y si Kethrin nunca hubiera muerto?"),
          "propuesta": {"cambios": [c("modificar", "entidad", id="kethrin", muere_en=None)]}, **SIN_SEMANTICA})
    grafo = construir()
    estado, pausa, _ = correr(grafo, mensaje("¿Y si Kethrin nunca hubiera muerto?"))
    rama = pausa["rama"]
    assert rama.startswith("que_si_")
    correr(grafo, Command(resume={"accion": "aprobar"}))
    assert VistaCanon.desde_canon(Canon(ruta_canon("demo", rama))).entidades["kethrin"]["muere_en"] is None
    assert VistaCanon.desde_canon(entorno).entidades["kethrin"]["muere_en"] == 340


def test_genesis_crea_un_mundo_nuevo(entorno, tmp_path):
    meta = {"nombre": "Las Lunas de Cobre", "id": "lunas_de_cobre", "generos": ["ciencia_ficcion"],
            "tono": "melancólico",
            "escala": "sistema", "calendario": {"nombre": "Ciclo", "eras": [
                {"nombre": "Antes del Silencio", "abrev": "AS", "inicio_absoluto": -500, "fin_absoluto": 0},
                {"nombre": "Ciclo del Cobre", "abrev": "CC", "inicio_absoluto": 0, "fin_absoluto": None}]}}
    semilla = {"cambios": [
        entidad("sol_cobre", "sistema_estelar", "Sol de Cobre"),
        entidad("ila", "personaje", "Ila", nace_en=10),
        c("crear", "hecho", sujeto_id="ila", predicado="ubicado_en", objeto_id="sol_cobre", valor=None,
          valido_desde=20, valido_hasta=None),
    ]}
    usar({"genesis": meta, "propuesta": semilla, **SIN_SEMANTICA})
    grafo = construir()
    _, pausa, _ = correr(grafo, mensaje("Un sistema donde las lunas son de cobre", mundo_id=None), hilo="g1")
    assert pausa["mundo_nuevo"]["mundo"]["id"] == "lunas_de_cobre"
    assert not ruta_canon("lunas_de_cobre").exists()
    estado, _, _ = correr(grafo, Command(resume={"accion": "aprobar"}), hilo="g1")
    vista = VistaCanon.desde_canon(Canon(ruta_canon("lunas_de_cobre")))
    assert vista.existe("ila") and vista.mundo["generos"] == ["ciencia_ficcion"]
    assert vista.calendario["eras"][1]["abrev"] == "CC" and estado["mundo_id"] == "lunas_de_cobre"


def test_aprobar_algo_inaplicable_no_rompe_ni_escribe(entorno):
    """Si el humano aprueba una propuesta con referencias rotas, aplicar falla en limpio y el canon queda igual."""
    usar({"intencion": intencion("suceso", "Zoltan muere en 360"),
          "propuesta": {"cambios": [c("modificar", "entidad", id="zoltan_inexistente", muere_en=360)]},
          **SIN_SEMANTICA})
    grafo = construir()
    antes = VistaCanon.desde_canon(entorno).conteos()
    _, pausa, _ = correr(grafo, mensaje("Zoltan muere en 360"))
    assert any(h["tipo"] == "referencia_rota" for h in pausa["hallazgos"])
    estado, _, eventos = correr(grafo, Command(resume={"accion": "aprobar"}))
    assert estado["error_aplicar"] and "no cambió" in estado["respuesta"]
    assert any(e["evento"] == "error" and e["datos"]["nodo"] == "aplicar" for e in eventos)
    assert VistaCanon.desde_canon(entorno).conteos() == antes


def test_arquitecto_repara_ids_con_prefijo_de_cita(entorno):
    usar({"intencion": intencion("suceso", "Aldric muere en 360"),
          "propuesta": {"cambios": [c("modificar", "entidad", id="e_aldric", muere_en=360)]}, **SIN_SEMANTICA})
    _, pausa, eventos = correr(construir(), mensaje("Aldric muere en 360"))
    assert pausa["propuesta"][0]["datos"]["id"] == "aldric"
    assert not [h for h in pausa["hallazgos"] if h["severidad"] == "error"]
    assert any(e["evento"] == "nota" and "e_aldric → aldric" in e["datos"]["texto"] for e in eventos)


def test_hallazgo_semantico_exige_cita_verificable(entorno):
    from walker.nodes.guardian import citas_del_canon, revision_semantica

    vista = VistaCanon.desde_canon(entorno)
    assert citas_del_canon("[E:kethrin],[H:H-0001]", vista) == ["kethrin", "H-0001"]
    assert citas_del_canon("Kethrin (personaje): reina de vaelm", vista) == []  # prosa
    assert citas_del_canon("inventada", vista) == [] and citas_del_canon(None, vista) == []
    assert citas_del_canon("[E:kethrin] Kethrin (personaje): reina", vista) == ["kethrin"]  # id marcado + prosa

    permitidas = []

    def responder(mensajes):
        return {"contradicciones": [{"descripcion": "Choca con su gobierno.", "afecta": ["aldric"], "cita": "H-0002"}]}

    falso = usar({"contradicciones": responder})
    original = falso.estructurado

    def espiar(rol, esquema, mensajes, nombre="salida"):
        permitidas.extend(esquema["properties"]["contradicciones"]["items"]["properties"]["cita"]["enum"])
        return original(rol, esquema, mensajes, nombre)

    falso.estructurado = espiar
    s = {"mundo_id": "demo", "rama": "canon", "propuesta": [c("modificar", "entidad", id="aldric", muere_en=360)]}
    [h] = revision_semantica(s, ["aldric"])
    assert h.regla_o_hecho == "H-0002" and h.severidad == "advertencia"
    assert "aldric" in permitidas and "H-0002" in permitidas and "inventada" not in permitidas
