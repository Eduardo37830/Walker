"""Tiempo: calendarios, vigencia, estado en un año y anacronismos (WALKER.md §9)."""

import pytest

from tests.conftest import CALENDARIO, cambio
from walker.tools.canon import simular
from walker.tools.tiempo import Calendario, ErrorFecha, anacronismos, estado_en, linea_tiempo, vigente

cal = Calendario(CALENDARIO)


@pytest.mark.parametrize(("texto", "anio"), [("312 TC", 312), ("100 EM", -1100), ("0 TC", 0), ("-50", -50),
                                              ("año 312 TC", 312), ("312", 312)])
def test_a_absoluto(texto, anio):
    assert cal.a_absoluto(texto) == anio


def test_a_absoluto_rechaza_era_desconocida():
    with pytest.raises(ErrorFecha, match="XX"):
        cal.a_absoluto("12 XX")


@pytest.mark.parametrize(("anio", "texto"), [(312, "312 TC"), (-1100, "100 EM"), (-1300, "-1300")])
def test_a_calendario(anio, texto):
    assert cal.a_calendario(anio) == texto


def test_sin_calendario_los_anios_son_enteros():
    assert Calendario(None).a_calendario(312) == "312"
    assert Calendario(None).a_absoluto("312") == 312


def test_era_en():
    assert cal.era_en(312)["abrev"] == "TC"
    assert cal.era_en(-5)["abrev"] == "EM"


def test_vigente_con_limites_inclusivos_y_abiertos():
    h = {"valido_desde": 312, "valido_hasta": 340}
    assert vigente(h, 312) and vigente(h, 340) and not vigente(h, 341)
    assert vigente({"valido_desde": None, "valido_hasta": None}, -9999)


def test_estado_en_responde_quien_gobernaba(vista_fantasia):
    e320 = estado_en(vista_fantasia, "vaelm", 320)
    gob = [h for h in e320["hechos"] if h["predicado"] == "gobierna"]
    assert [h["sujeto_id"] for h in gob] == ["kethrin"]
    e350 = estado_en(vista_fantasia, "vaelm", 350)
    assert [h["sujeto_id"] for h in e350["hechos"] if h["predicado"] == "gobierna"] == ["aldric"]


def test_estado_en_edad_y_si_vive(vista_fantasia):
    assert estado_en(vista_fantasia, "kethrin", 320)["edad"] == 40
    assert estado_en(vista_fantasia, "kethrin", 350)["existe"] is False


def test_linea_tiempo_filtra_por_rango_y_entidad(vista_fantasia):
    assert [e["id"] for e in linea_tiempo(vista_fantasia, 300, 400)] == ["caida_primera_luna"]
    assert linea_tiempo(vista_fantasia, 0, 100) == []
    assert [e["id"] for e in linea_tiempo(vista_fantasia, entidad_id="kethrin")] == ["caida_primera_luna"]


def test_linea_tiempo_por_lugar_incluye_sublugares(vista_fantasia):
    assert [e["id"] for e in linea_tiempo(vista_fantasia, lugar_id="archipielago_sur")] == ["caida_primera_luna"]


def _ana(canon, *cambios):
    sim = simular(canon, list(cambios))
    return anacronismos(sim.vista, sim.ids_tocados)


def test_muerto_que_participa_en_evento(canon_fantasia):
    h = _ana(canon_fantasia, cambio("crear", "evento", id="batalla_350", nombre="Batalla", resumen=".",
                                    anio_inicio=350, participantes=[{"entidad_id": "kethrin", "rol": "lider"}]))
    assert len(h) == 1 and h[0].tipo == "anacronismo" and "kethrin" in h[0].afecta


def test_actor_no_nacido_en_una_accion(canon_fantasia):
    h = _ana(canon_fantasia, cambio("crear", "evento", id="rito_250", nombre="Rito", resumen=".",
                                    anio_inicio=250, acciones=[{"actor": "aldric", "verbos": ["rezar"]}]))
    assert h and "aldric" in h[0].afecta


def test_hecho_antes_del_nacimiento(canon_fantasia):
    h = _ana(canon_fantasia, cambio("crear", "hecho", sujeto_id="hermandad_faro", predicado="aliado_de",
                                    objeto_id="aldric", valido_desde=200))
    assert h and "aldric" in h[0].afecta and "200" in h[0].descripcion


def test_hecho_vigente_tras_la_muerte(canon_fantasia):
    h = _ana(canon_fantasia, cambio("modificar", "entidad", id="aldric", muere_en=360))
    assert h and h[0].regla_o_hecho == "H-0002"  # Aldric sigue gobernando sin fecha de fin


def test_hijo_que_nace_antes_que_su_progenitor(canon_fantasia):
    h = _ana(canon_fantasia,
             cambio("crear", "entidad", id="sira", tipo="personaje", nombre="Sira", resumen=".", nace_en=270),
             cambio("crear", "hecho", sujeto_id="sira", predicado="hijo_de", objeto_id="kethrin"))
    assert h and "sira" in h[0].afecta


def test_intervalos_invertidos(canon_fantasia):
    h = _ana(canon_fantasia, cambio("crear", "hecho", sujeto_id="aldric", predicado="adora", objeto_id="nerea",
                                    valido_desde=400, valido_hasta=380))
    assert any("380" in x.descripcion for x in h)


def test_cambio_valido_sin_anacronismos(canon_fantasia):
    assert _ana(canon_fantasia, cambio("crear", "evento", id="coronacion", nombre="Coronación", resumen=".",
                                       anio_inicio=341, lugar_id="vaelm",
                                       participantes=[{"entidad_id": "aldric", "rol": "coronado"}])) == []


def test_solo_reporta_lo_tocado(canon_fantasia, vista_fantasia):
    assert anacronismos(vista_fantasia, ["cumbre_norte"]) == []
