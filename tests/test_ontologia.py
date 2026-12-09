"""Ontología dinámica: paquetes de género, herencia y validación (WALKER.md §8.4)."""

import jsonschema
import pytest

from walker.store.db import Canon
from walker.tools.ontologia import ErrorOntologia, Ontologia, listar_paquetes


@pytest.fixture(scope="module")
def onto() -> Ontologia:
    return Ontologia.desde_paquetes(["fantasia", "maritimo_aventura"])


def test_listar_paquetes_incluye_los_de_genero():
    ids = {p["id"] for p in listar_paquetes()}
    assert {"base", "fantasia", "ciencia_ficcion", "maritimo_aventura", "cyberpunk"} <= ids


def test_combinar_paquetes_incluye_base_y_generos(onto):
    assert {"personaje", "lugar", "deidad", "isla", "barco"} <= set(onto.tipos)
    assert {"gobierna", "adora", "capitan_de"} <= set(onto.predicados)


def test_paquete_inexistente_falla():
    with pytest.raises(ErrorOntologia, match="no_existe"):
        Ontologia.desde_paquetes(["no_existe"])


def test_mundos_de_otro_genero_no_heredan_tipos_ajenos():
    scifi = Ontologia.desde_paquetes(["ciencia_ficcion"])
    assert "nave" in scifi.tipos and "deidad" not in scifi.tipos


def test_herencia_de_tipos(onto):
    assert onto.es_a("deidad", "personaje")
    assert onto.es_a("isla", "lugar")
    assert not onto.es_a("lugar", "isla")
    props = onto.esquema_atributos("deidad")["properties"]
    assert "dominios" in props and "motivacion" in props  # propio + heredado


def test_validar_entidad_valida(onto):
    ent = {"id": "vaelm", "tipo": "isla", "nombre": "Vaelm", "resumen": "Isla puerto.",
           "atributos": {"poblacion": 40000, "mar": "Mar Partido"}}
    assert onto.validar_entidad(ent) == []


def test_validar_entidad_tipo_inexistente(onto):
    h = onto.validar_entidad({"id": "x1", "tipo": "nave", "nombre": "X", "resumen": "."})
    assert h[0].tipo == "ontologia" and "nave" in h[0].descripcion


def test_validar_entidad_atributos_contra_esquema_heredado(onto):
    h = onto.validar_entidad({"id": "vaelm", "tipo": "isla", "nombre": "Vaelm", "resumen": ".",
                              "atributos": {"poblacion": -5}})
    assert len(h) == 1 and "poblacion" in h[0].descripcion


def test_validar_hecho(onto):
    tipos = {"kethrin": "personaje", "nerea": "deidad", "vaelm": "isla", "barco1": "barco"}.get
    ok = {"sujeto_id": "nerea", "predicado": "gobierna", "objeto_id": "vaelm"}
    assert onto.validar_hecho(ok, tipos) == []  # deidad es personaje por herencia
    malo = onto.validar_hecho({"sujeto_id": "vaelm", "predicado": "capitan_de", "objeto_id": "barco1"}, tipos)
    assert malo and "sujeto" in malo[0].descripcion
    inexistente = onto.validar_hecho({"sujeto_id": "kethrin", "predicado": "teletransporta"}, tipos)
    assert inexistente[0].tipo == "ontologia"
    literal = {"sujeto_id": "vaelm", "predicado": "poblacion", "valor": "40000"}
    assert onto.validar_hecho(literal, tipos) == []


def test_esquema_de_propuesta_restringe_tipos_y_predicados(onto):
    esquema = onto.esquema_propuesta()
    buena = {"cambios": [{"operacion": "crear", "tipo_objeto": "entidad", "motivo": "m",
                          "datos": {"id": "orla", "tipo": "isla", "nombre": "Orla", "resumen": "r",
                                    "atributos": {}, "nace_en": None, "muere_en": None}}]}
    jsonschema.validate(buena, esquema)
    inventada = {"cambios": [{**buena["cambios"][0], "datos": {**buena["cambios"][0]["datos"], "tipo": "nave"}}]}
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(inventada, esquema)


def test_guardar_y_cargar_desde_canon(onto, tmp_path):
    canon = Canon.crear(tmp_path / "c.sqlite")
    with canon.escritura() as conn:
        onto.guardar(conn)
    with canon.lectura() as conn:
        copia = Ontologia.desde_conn(conn)
    assert set(copia.tipos) == set(onto.tipos)
    assert copia.predicados["gobierna"].funcional_en == "objeto"
    assert copia.esquema_atributos("deidad") == onto.esquema_atributos("deidad")


def test_esquema_propuesta_acota_cambios_y_distingue_ids(onto):
    """Con gramática el arquitecto no puede proponer 11 cambios ni invalidar `H-0019_x` o modificar `H-0041`."""
    esquema = onto.esquema_propuesta(max_cambios=6)
    assert esquema["properties"]["cambios"]["maxItems"] == 6
    assert "maxItems" not in onto.esquema_propuesta()["properties"]["cambios"]  # génesis crea mundos enteros

    def valido(cambio):
        try:
            jsonschema.validate({"cambios": [cambio]}, esquema)
            return True
        except jsonschema.ValidationError:
            return False

    inv = {"operacion": "invalidar", "tipo_objeto": "hecho", "motivo": "."}
    mod = {"operacion": "modificar", "tipo_objeto": "entidad", "motivo": "."}
    assert valido({**inv, "datos": {"id": "H-0041", "valido_hasta": 342}})
    assert not valido({**inv, "datos": {"id": "H-0019_ines_motivacion"}})
    assert valido({**mod, "datos": {"id": "nerea", "muere_en": 350}})
    assert not valido({**mod, "datos": {"id": "H-0041"}})
