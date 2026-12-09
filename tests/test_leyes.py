"""Leyes del mundo: un solo validador para cualquier dominio (WALKER.md §11)."""

import pytest

from tests.conftest import cambio, construir
from walker.schemas import Mundo
from walker.tools.canon import simular
from walker.tools.leyes import ErrorLey, evaluar, validar_leyes, validar_ontologia

# ── evaluador JSON Logic ─────────────────────────────────────────────────────


@pytest.mark.parametrize(("expr", "datos", "esperado"), [
    ({"==": [1, 1]}, {}, True),
    ({"var": "a.b"}, {"a": {"b": 3}}, 3),
    ({"var": ["x", 7]}, {}, 7),
    ({"and": [True, {"<": [1, 2]}]}, {}, True),
    ({"or": [False, 0, "x"]}, {}, "x"),
    ({"!": [{"in": ["memoria", {"var": "c"}]}]}, {"c": ["sangre"]}, True),
    ({"in": ["ar", "mar"]}, {}, True),
    ({"if": [False, "a", True, "b", "c"]}, {}, "b"),
    ({"+": [1, 2, 3]}, {}, 6),
    ({"-": [10, {"var": "n"}]}, {"n": 4}, 6),
    ({"<=": [1, {"var": "x"}, 3]}, {"x": 2}, True),
    ({"max": [1, 5, 2]}, {}, 5),
    ({"some": [{"var": "xs"}, {">": [{"var": ""}, 2]}]}, {"xs": [1, 3]}, True),
    ({"all": [{"var": "xs"}, {">": [{"var": ""}, 2]}]}, {"xs": [1, 3]}, False),
])
def test_evaluador_json_logic(expr, datos, esperado):
    assert evaluar(expr, datos) == esperado


def test_operador_desconocido_falla_sin_eval():
    with pytest.raises(ErrorLey, match="__import__"):
        evaluar({"__import__": ["os"]}, {})


# ── magia (fantasía) ────────────────────────────────────────────────────────


def _ley(canon, *cambios):
    sim = simular(canon, list(cambios))
    return validar_leyes(sim.vista, sim.ids_tocados)


def _uso(costo, objetivo=None, alcance=2, lugar="vaelm", anio=345, actor="aldric"):
    return cambio("crear", "evento", id="hechizo", nombre="Hechizo", resumen=".", anio_inicio=anio,
                  lugar_id=lugar, acciones=[{"actor": actor, "verbos": ["invocar"], "sistema": "marea_rota",
                                             "costo": costo, "objetivo": objetivo, "alcance_km": alcance}])


def test_magia_sin_pagar_el_precio_viola_la_ley(canon_fantasia):
    h = _ley(canon_fantasia, _uso(costo=[]))
    assert len(h) == 1 and h[0].tipo == "ley" and h[0].regla_o_hecho == "L-001"
    assert "aldric" in h[0].afecta


def test_magia_pagando_el_precio_es_valida(canon_fantasia):
    assert _ley(canon_fantasia, _uso(costo=["memoria"])) == []


def test_magia_contra_una_deidad_viola_la_ley(canon_fantasia):
    assert _ley(canon_fantasia, _uso(costo=["memoria"], objetivo="nerea"))[0].regla_o_hecho == "L-001"


def test_ley_fuera_de_su_region_no_aplica(canon_fantasia):
    assert _ley(canon_fantasia, _uso(costo=[], lugar="cumbre_norte")) == []


def test_alcance_por_era(canon_fantasia):
    ley = cambio("crear", "ley", id="L-002", sistema_id="marea_rota", dominio="magia", tipo="prohibicion",
                 descripcion="Desde el 400 la Marea Rota está prohibida.",
                 expresion={"si": {"==": [{"var": "uso.sistema"}, "marea_rota"]}, "entonces": False},
                 alcance={"desde": 400})
    assert _ley(canon_fantasia, ley, _uso(costo=["memoria"], anio=345)) == []
    assert _ley(canon_fantasia, ley, _uso(costo=["memoria"], anio=420, actor="aldric"))[0].regla_o_hecho == "L-002"


def test_invariante_sobre_entidades(canon_fantasia):
    ley = cambio("crear", "ley", id="L-003", dominio="biologia", tipo="invariante",
                 descripcion="Ningún mortal vive más de 150 años.",
                 expresion={"si": {"and": [{"==": [{"var": "entidad.tipo"}, "personaje"]},
                                           {"!=": [{"var": "entidad.muere_en"}, None]}]},
                            "entonces": {"<=": [{"-": [{"var": "entidad.muere_en"}, {"var": "entidad.nace_en"}]},
                                                150]}})
    longevo = cambio("crear", "entidad", id="matusa", tipo="personaje", nombre="Matusa", resumen=".",
                     nace_en=100, muere_en=400)
    assert _ley(canon_fantasia, ley, longevo)[0].regla_o_hecho == "L-003"


def test_ley_mal_formada_se_reporta_como_advertencia(canon_fantasia):
    rota = cambio("crear", "ley", id="L-009", dominio="magia", descripcion="Rota.",
                  expresion={"si": {"operador_raro": [1]}, "entonces": True})
    h = _ley(canon_fantasia, rota, _uso(costo=["memoria"]))
    assert h and h[0].severidad == "advertencia" and h[0].regla_o_hecho == "L-009"


# ── tecnología (ciencia ficción): mismo validador ───────────────────────────

SEMILLA_SCIFI = {
    "entidades": [
        {"id": "sol_kepler", "tipo": "sistema_estelar", "nombre": "Kepler", "resumen": "."},
        {"id": "sol_vega", "tipo": "sistema_estelar", "nombre": "Vega", "resumen": "."},
        {"id": "ancla_k1", "tipo": "ancla_salto", "nombre": "Ancla K1", "resumen": ".", "nace_en": 2200},
        {"id": "salto_pliegue", "tipo": "tecnologia", "nombre": "Salto de pliegue", "resumen": "."},
        {"id": "ines", "tipo": "personaje", "nombre": "Inés", "resumen": "Piloto.", "nace_en": 2180},
    ],
    "hechos": [{"id": "H-0001", "sujeto_id": "ancla_k1", "predicado": "ubicado_en", "objeto_id": "sol_kepler",
                "valido_desde": 2200}],
    "leyes": [{"id": "L-001", "sistema_id": "salto_pliegue", "dominio": "tecnologia", "tipo": "requisito",
               "descripcion": "Ningún salto sin un ancla activa en el destino.",
               "expresion": {"si": {"==": [{"var": "uso.sistema"}, "salto_pliegue"]},
                             "entonces": {"canon_existe": ["ancla_salto", {"ubicado_en": {"var": "uso.destino"}},
                                                           {"vigente_en": {"var": "evento.anio"}}]}}}],
}


@pytest.fixture
def canon_scifi(tmp_path):
    return construir(tmp_path, Mundo(id="kepler", nombre="Kepler", generos=["ciencia_ficcion"]), SEMILLA_SCIFI)


def _salto(destino, anio=2210):
    return cambio("crear", "evento", id="salto", nombre="Salto", resumen=".", anio_inicio=anio,
                  acciones=[{"actor": "ines", "verbos": ["saltar"], "sistema": "salto_pliegue", "costo": [],
                             "destino": destino}])


def test_salto_con_ancla_es_valido(canon_scifi):
    assert _ley(canon_scifi, _salto("sol_kepler")) == []


def test_salto_sin_ancla_viola_la_ley(canon_scifi):
    assert _ley(canon_scifi, _salto("sol_vega"))[0].regla_o_hecho == "L-001"


def test_salto_antes_de_que_exista_el_ancla(canon_scifi):
    assert _ley(canon_scifi, _salto("sol_kepler", anio=2190))[0].regla_o_hecho == "L-001"


# ── poder (aventura marítima): mismo validador ──────────────────────────────


def test_quien_tiene_el_fruto_no_puede_nadar(canon_fantasia):
    fruto = cambio("crear", "entidad", id="fruto_abismo", tipo="fruto_poder", nombre="Fruto del Abismo",
                   resumen=".")
    posee = cambio("crear", "hecho", sujeto_id="aldric", predicado="posee_poder", objeto_id="fruto_abismo",
                   valido_desde=320)
    ley = cambio("crear", "ley", id="L-004", dominio="poder", tipo="prohibicion",
                 descripcion="Quien come un fruto del abismo no puede nadar.",
                 expresion={"si": {"canon_hecho": [{"var": "actor"}, "posee_poder", "fruto_abismo"]},
                            "entonces": {"!": {"in": ["nadar", {"var": "accion.verbos"}]}}})
    nado = cambio("crear", "evento", id="naufragio", nombre="Naufragio", resumen=".", anio_inicio=350,
                  acciones=[{"actor": "aldric", "verbos": ["nadar"], "sistema": None, "costo": []}])
    h = _ley(canon_fantasia, fruto, posee, ley, nado)
    assert [x.regla_o_hecho for x in h] == ["L-004"]


# ── ontología sobre el estado resultante ────────────────────────────────────


def test_validar_ontologia_de_lo_tocado(canon_fantasia):
    sim = simular(canon_fantasia, [
        cambio("crear", "entidad", id="orla", tipo="isla", nombre="Orla", resumen=".", atributos={"poblacion": -1}),
        cambio("crear", "hecho", sujeto_id="vaelm", predicado="adora", objeto_id="nerea"),
    ])
    h = validar_ontologia(sim.vista, sim.ids_tocados)
    assert {x.tipo for x in h} == {"ontologia"} and len(h) == 2


@pytest.mark.parametrize("texto, esperado", [
    ("Haz que Aldric use magia sin pagar el precio", True),        # el dominio de la ley
    ("Aldric usa la Marea Rota sin pagar nada", True),             # el sistema, por su nombre
    ("La diosa de las mareas muere en la Batalla de los Tres Soles", False),  # «mareas» no es «Marea Rota»
    ("Aldric se corona en 350", False),
])
def test_ley_nombrada_por_el_pedido(vista_fantasia, texto, esperado):
    """Si el usuario nombra lo que la ley regula, el pedido mismo la viola: reintentar no sirve."""
    from walker.tools.leyes import ley_nombrada

    assert ley_nombrada(vista_fantasia, "L-001", texto) is esperado
    assert ley_nombrada(vista_fantasia, "L-999", texto) is False
