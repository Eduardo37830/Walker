"""Reparación determinista de ids mal escritos por el LLM (prefijos, tildes, nombres)."""

from __future__ import annotations

from tests.conftest import cambio
from walker.tools.referencias import resolver_ids


def test_quita_prefijos_de_cita_y_renombra_ids_nuevos(vista_fantasia):
    cambios = [
        cambio("crear", "evento", id="e_hundimiento", nombre="Hundimiento", anio_inicio=350, lugar_id="E:vaelm",
               participantes=[{"entidad_id": "e_kethrin", "rol": "testigo"}], causas=["e_caida_primera_luna"],
               acciones=[{"actor": "e_aldric", "verbos": ["invocar"], "sistema": "e_marea_rota", "costo": [],
                          "objetivo": "nerea", "alcance_km": 1, "destino": None}]),
        cambio("modificar", "entidad", id="e_aldric", muere_en=350),
        cambio("crear", "hecho", sujeto_id="e_aldric", predicado="ubicado_en", objeto_id="e_hundimiento"),
    ]
    reparados, notas = resolver_ids([c.model_dump() for c in cambios], vista_fantasia)
    ev = reparados[0]["datos"]
    assert ev["id"] == "hundimiento" and ev["lugar_id"] == "vaelm"
    assert ev["participantes"][0]["entidad_id"] == "kethrin" and ev["causas"] == ["caida_primera_luna"]
    assert ev["acciones"][0]["actor"] == "aldric" and ev["acciones"][0]["sistema"] == "marea_rota"
    assert reparados[1]["datos"]["id"] == "aldric"
    assert reparados[2]["datos"] == {**reparados[2]["datos"], "sujeto_id": "aldric", "objeto_id": "hundimiento"}
    assert "e_aldric → aldric" in notas


def test_resuelve_por_nombre_con_tildes_y_no_toca_lo_desconocido(vista_fantasia):
    cambios = [cambio("crear", "hecho", sujeto_id="Kethrin", predicado="ubicado_en", objeto_id="Archipiélago Sur"),
               cambio("crear", "hecho", sujeto_id="aldric", predicado="ubicado_en", objeto_id="isla_fantasma")]
    reparados, notas = resolver_ids([c.model_dump() for c in cambios], vista_fantasia)
    assert reparados[0]["datos"]["sujeto_id"] == "kethrin"
    assert reparados[0]["datos"]["objeto_id"] == "archipielago_sur"
    assert reparados[1]["datos"]["objeto_id"] == "isla_fantasma"  # sin candidato: lo detectará el validador
    assert len(notas) == 2


def test_quita_prefijo_de_cita_en_hechos_y_leyes_y_normaliza_nulos(vista_fantasia):
    cambios = [cambio("invalidar", "hecho", id="H:H-0002", valido_hasta=360),
               cambio("crear", "evento", id="viaje", nombre="Viaje", anio_inicio=350, lugar_id="null",
                      acciones=[{"actor": "aldric", "verbos": ["navegar"], "sistema": "None", "costo": [],
                                 "objetivo": "", "alcance_km": None, "destino": "null"}])]
    reparados, notas = resolver_ids([c.model_dump() for c in cambios], vista_fantasia)
    assert reparados[0]["datos"]["id"] == "H-0002"
    ev = reparados[1]["datos"]
    assert ev["lugar_id"] is None
    assert (ev["acciones"][0]["sistema"], ev["acciones"][0]["objetivo"], ev["acciones"][0]["destino"]) == (None,) * 3
    assert "H:H-0002 → H-0002" in notas


def test_no_cambia_ids_validos_ni_ids_de_hechos(vista_fantasia):
    cambios = [cambio("invalidar", "hecho", id="H-0002", valido_hasta=360),
               cambio("crear", "entidad", id="eco", tipo="personaje", nombre="Eco", resumen="")]
    originales = [c.model_dump() for c in cambios]
    reparados, notas = resolver_ids(originales, vista_fantasia)
    assert reparados == originales and notas == []


def test_corrige_el_tipo_de_lo_invalidado_y_renumera_leyes_nuevas(vista_fantasia):
    """`invalidar hecho L-001` es la ley L-001; una ley nueva con id ocupado recibe el siguiente libre."""
    nueva = {"id": "L-001", "sistema_id": "marea_rota", "dominio": "magia", "tipo": "costo",
             "descripcion": "Otra ley.", "expresion": {"==": [1, 1]}}
    cambios = [{"operacion": "invalidar", "tipo_objeto": "hecho", "motivo": "", "datos": {"id": "L-001"}},
               {"operacion": "crear", "tipo_objeto": "ley", "motivo": "", "datos": nueva},
               {"operacion": "invalidar", "tipo_objeto": "ley", "motivo": "", "datos": {"id": "H-0002"}}]
    reparados, notas = resolver_ids(cambios, vista_fantasia)
    assert (reparados[0]["tipo_objeto"], reparados[0]["datos"]["id"]) == ("ley", "L-001")
    libre = reparados[1]["datos"]["id"]
    assert libre not in vista_fantasia.leyes and libre.startswith("L-")
    assert reparados[2]["tipo_objeto"] == "hecho"
    assert any("L-001 →" in n for n in notas)
