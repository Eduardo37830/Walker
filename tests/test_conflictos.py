"""Guardián (parte de código): solapes funcionales, duplicados, referencias rotas y causalidad."""

from tests.conftest import cambio
from walker.tools.canon import simular
from walker.tools.conflictos import buscar_conflictos, huecos


def _conf(canon, *cambios):
    sim = simular(canon, list(cambios))
    return buscar_conflictos(sim.vista, sim.ids_tocados)


def test_dos_gobernantes_a_la_vez(canon_fantasia):
    h = _conf(canon_fantasia, cambio("crear", "hecho", sujeto_id="hermandad_faro", predicado="gobierna",
                                     objeto_id="vaelm", valido_desde=320, valido_hasta=330))
    assert len(h) == 1 and h[0].tipo == "contradiccion" and h[0].regla_o_hecho == "H-0001"
    assert "vaelm" in h[0].afecta


def test_gobernantes_sucesivos_no_chocan(canon_fantasia):
    assert _conf(canon_fantasia, cambio("invalidar", "hecho", id="H-0002", valido_hasta=360),
                 cambio("crear", "hecho", sujeto_id="hermandad_faro", predicado="gobierna", objeto_id="vaelm",
                        valido_desde=361)) == []


def test_funcional_en_sujeto(canon_fantasia):
    h = _conf(canon_fantasia, cambio("crear", "hecho", sujeto_id="vaelm", predicado="ubicado_en",
                                     objeto_id="mar_partido"))
    assert h and h[0].regla_o_hecho == "H-0005"


def test_un_rey_puede_gobernar_dos_lugares(canon_fantasia):
    assert _conf(canon_fantasia, cambio("crear", "hecho", sujeto_id="aldric", predicado="gobierna",
                                        objeto_id="cumbre_norte", valido_desde=350)) == []


def test_posible_duplicado_por_nombre(canon_fantasia):
    h = _conf(canon_fantasia, cambio("crear", "entidad", id="vaelm_2", tipo="isla", nombre="VAELM",
                                     resumen="."))
    assert h and h[0].tipo == "duplicado" and h[0].severidad == "advertencia"


def test_accion_con_ids_inexistentes(canon_fantasia):
    h = _conf(canon_fantasia, cambio("crear", "evento", id="rito", nombre="Rito", resumen=".", anio_inicio=345,
                                     acciones=[{"actor": "fantasma", "verbos": ["x"], "sistema": "magia_x"}]))
    assert {x.tipo for x in h} == {"referencia_rota"}
    assert {"fantasma", "magia_x"} <= {a for x in h for a in x.afecta}


def test_causa_posterior_al_efecto(canon_fantasia):
    h = _conf(canon_fantasia, cambio("crear", "evento", id="presagio", nombre="Presagio", resumen=".",
                                     anio_inicio=320, causas=["caida_primera_luna"]))
    assert h and h[0].tipo == "contradiccion" and "caida_primera_luna" in h[0].afecta


def test_huecos_del_canon(vista_fantasia):
    textos = " ".join(h["descripcion"] for h in huecos(vista_fantasia))
    assert "Hermandad del Faro" in textos  # facción sin motivación
    assert "Caída de la Primera Luna" in textos  # evento mundial sin causa


def test_una_era_sin_relaciones_no_es_un_hueco(canon_fantasia):
    """Una era es un marco temporal: no necesita hechos ni participaciones (sí un personaje)."""
    sim = simular(canon_fantasia, [cambio("crear", "entidad", id="era_x", tipo="era", nombre="Era X", resumen="."),
                                   cambio("crear", "entidad", id="ermitano", tipo="personaje", nombre="Ermitaño",
                                          resumen=".")])
    aisladas = {h["afecta"][0] for h in huecos(sim.vista) if h["tipo"] == "aislada"}
    assert "ermitano" in aisladas and "era_x" not in aisladas
