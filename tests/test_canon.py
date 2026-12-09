"""Canon: crear mundo, aplicar cambios, simular y el invariante de solo lectura."""

import sqlite3

import pytest

from tests.conftest import cambio
from walker.tools.canon import ErrorAplicar, VistaCanon, aplicar_cambios, simular


def test_crear_mundo_desde_semilla(vista_fantasia):
    v = vista_fantasia
    assert v.mundo["nombre"] == "El Mar Partido"
    assert v.mundo["generos"] == ["fantasia", "maritimo_aventura"]
    assert v.conteos() == {"entidades": 10, "hechos": 6, "eventos": 1, "leyes": 1}
    assert v.tipo_de("nerea") == "deidad"
    assert v.calendario["eras"][1]["abrev"] == "TC"
    assert v.leyes["L-001"]["alcance"] == {"regiones": ["archipielago_sur"]}


def test_la_conexion_de_lectura_no_puede_escribir(canon_fantasia):
    with canon_fantasia.lectura() as conn, pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("UPDATE entidad SET nombre = 'X'")


def test_crear_hecho_asigna_id_y_registra(canon_fantasia):
    with canon_fantasia.escritura() as conn:
        res = aplicar_cambios(conn, [cambio("crear", "hecho", sujeto_id="aldric", predicado="adora",
                                            objeto_id="nerea", valido_desde=330)],
                              aprobado_por="eduardo", snapshot_previo="snap1")
    assert res.efectos[0].objetivo == "H-0007"
    with canon_fantasia.lectura() as conn:
        reg = conn.execute("SELECT * FROM registro WHERE objetivo = 'H-0007'").fetchone()
    assert reg["aprobado_por"] == "eduardo" and reg["snapshot_previo"] == "snap1"


def test_modificar_fusiona_atributos_y_sube_version(canon_fantasia):
    with canon_fantasia.escritura() as conn:
        res = aplicar_cambios(conn, [cambio("modificar", "entidad", id="vaelm",
                                            atributos={"clima": "niebla"}, muere_en=500)])
    ef = res.efectos[0]
    assert ef.antes["atributos"] == {"poblacion": 40000}
    assert ef.despues["atributos"] == {"poblacion": 40000, "clima": "niebla"}
    assert ef.despues["version"] == 2 and ef.despues["muere_en"] == 500


def test_invalidar_hecho_cierra_vigencia_o_lo_retira(canon_fantasia):
    with canon_fantasia.escritura() as conn:
        aplicar_cambios(conn, [cambio("invalidar", "hecho", id="H-0002", valido_hasta=360),
                               cambio("invalidar", "hecho", id="H-0004")])
    v = VistaCanon.desde_canon(canon_fantasia)
    assert v.hechos["H-0002"]["valido_hasta"] == 360
    assert "H-0004" not in v.hechos


def test_modo_real_es_todo_o_nada(canon_fantasia):
    with pytest.raises(ErrorAplicar), canon_fantasia.escritura() as conn:
        aplicar_cambios(conn, [
            cambio("crear", "entidad", id="orla", tipo="isla", nombre="Orla", resumen="."),
            cambio("crear", "hecho", sujeto_id="orla", predicado="ubicado_en", objeto_id="no_existe"),
        ])
    assert not VistaCanon.desde_canon(canon_fantasia).existe("orla")


def test_simular_no_toca_el_archivo_y_reporta_cada_error(canon_fantasia):
    sim = simular(canon_fantasia, [
        cambio("crear", "entidad", id="orla", tipo="isla", nombre="Orla", resumen="."),
        cambio("crear", "hecho", sujeto_id="orla", predicado="ubicado_en", objeto_id="no_existe"),
        cambio("crear", "entidad", id="vaelm", tipo="isla", nombre="Vaelm bis", resumen="."),
    ])
    assert sim.vista.existe("orla")  # el cambio válido sí se ve en la simulación
    assert {h.tipo for h in sim.errores} == {"referencia_rota", "duplicado"}
    assert not VistaCanon.desde_canon(canon_fantasia).existe("orla")  # el archivo sigue igual


def test_crear_evento_con_participantes_y_causas(canon_fantasia):
    sim = simular(canon_fantasia, [cambio(
        "crear", "evento", id="batalla_tres_soles", nombre="Batalla de los Tres Soles", resumen=".",
        anio_inicio=345, lugar_id="vaelm", escala="regional", causas=["caida_primera_luna"],
        participantes=[{"entidad_id": "aldric", "rol": "vencedor"}, {"entidad_id": "nerea", "rol": "victima"}],
        acciones=[{"actor": "aldric", "verbos": ["invocar"], "sistema": "marea_rota", "costo": ["memoria"]}],
    )])
    assert sim.errores == []
    ev = sim.vista.eventos["batalla_tres_soles"]
    assert ev["causas"] == ["caida_primera_luna"] and len(ev["participantes"]) == 2
    assert sim.vista.participaciones("nerea")[0]["roles"] == ["victima"]
    assert sim.efectos[0].despues["acciones"][0]["sistema"] == "marea_rota"
