"""Poda determinista: los adornos rotos del generador se quitan por código, sin otro viaje al LLM."""

from __future__ import annotations

from tests.conftest import cambio
from walker.tools.auditoria import podar


def _d(*cambios):
    return [c.model_dump() for c in cambios]


def test_quita_el_hecho_accesorio_que_rompe_y_conserva_el_suceso(canon_fantasia):
    suceso = cambio("crear", "evento", id="batalla", nombre="Batalla", resumen=".", anio_inicio=345,
                    lugar_id="vaelm", participantes=[{"entidad_id": "aldric", "rol": "combatiente"}])
    roto = cambio("crear", "hecho", sujeto_id="aldric", predicado="ubicado_en", objeto_id="isla_inventada")
    bueno = cambio("invalidar", "hecho", id="H-0002", valido_hasta=360)
    cambios, quitados = podar(canon_fantasia, _d(suceso, roto, bueno))
    assert [c["tipo_objeto"] for c in cambios] == ["evento", "hecho"]
    assert cambios[1]["operacion"] == "invalidar"
    assert len(quitados) == 1 and quitados[0]["datos"]["objeto_id"] == "isla_inventada"


def test_no_quita_lo_esencial_aunque_tenga_errores(canon_fantasia):
    """El evento pedido y una muerte no se podan: si rompen algo, decide el reintento o la persona."""
    anacronico = cambio("crear", "evento", id="audiencia", nombre="Audiencia", resumen=".", anio_inicio=360,
                        lugar_id="vaelm", participantes=[{"entidad_id": "kethrin", "rol": "testigo"}])
    muerte = cambio("modificar", "entidad", id="aldric", muere_en=200)  # antes de nacer
    cambios, quitados = podar(canon_fantasia, _d(anacronico, muerte))
    assert len(cambios) == 2 and quitados == []


def test_sin_errores_no_toca_nada(canon_fantasia):
    validos = _d(cambio("modificar", "entidad", id="aldric", resumen="Rey prudente."))
    assert podar(canon_fantasia, validos) == (validos, [])
