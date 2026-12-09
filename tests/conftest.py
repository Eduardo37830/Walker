"""Mundos mínimos para pruebas: uno de fantasía marítima y uno de ciencia ficción."""

from __future__ import annotations

import pytest

from walker.schemas import Cambio, Mundo
from walker.store.db import Canon
from walker.tools.canon import VistaCanon, aplicar_cambios, cambios_de_semilla, crear_mundo

CALENDARIO = {
    "id": "cal_mareas",
    "nombre": "Cómputo de las Mareas",
    "eras": [
        {"nombre": "Era de las Mareas", "abrev": "EM", "inicio_absoluto": -1200, "fin_absoluto": 0},
        {"nombre": "Tras la Caída", "abrev": "TC", "inicio_absoluto": 0, "fin_absoluto": None},
    ],
    "meses": ["Brasa", "Niebla", "Sal", "Ceniza", "Marea", "Ocaso"],
    "dias_por_mes": 60,
}

SEMILLA_FANTASIA = {
    "entidades": [
        {"id": "archipielago_sur", "tipo": "lugar", "nombre": "Archipiélago Sur", "resumen": "Islas del sur.",
         "atributos": {"escala": "archipielago"}},
        {"id": "mar_partido", "tipo": "mar", "nombre": "Mar Partido", "resumen": "Mar dividido."},
        {"id": "vaelm", "tipo": "isla", "nombre": "Vaelm", "resumen": "Isla puerto.", "nace_en": 100,
         "atributos": {"poblacion": 40000}},
        {"id": "cumbre_norte", "tipo": "isla", "nombre": "Cumbre Norte", "resumen": "Isla helada."},
        {"id": "kethrin", "tipo": "personaje", "nombre": "Kethrin", "resumen": "Reina de Vaelm.",
         "nace_en": 280, "muere_en": 340},
        {"id": "aldric", "tipo": "personaje", "nombre": "Aldric", "resumen": "Hijo de Kethrin.", "nace_en": 300},
        {"id": "nerea", "tipo": "deidad", "nombre": "Nerea", "resumen": "Diosa de las mareas.",
         "nace_en": -1000, "atributos": {"dominios": ["mareas"]}},
        {"id": "marea_rota", "tipo": "magia", "nombre": "Marea Rota", "resumen": "Magia que cuesta recuerdos."},
        {"id": "hermandad_faro", "tipo": "faccion", "nombre": "Hermandad del Faro", "resumen": "Guardianes.",
         "nace_en": 150},
    ],
    "hechos": [
        {"id": "H-0001", "sujeto_id": "kethrin", "predicado": "gobierna", "objeto_id": "vaelm",
         "valido_desde": 312, "valido_hasta": 340},
        {"id": "H-0002", "sujeto_id": "aldric", "predicado": "gobierna", "objeto_id": "vaelm", "valido_desde": 341},
        {"id": "H-0003", "sujeto_id": "aldric", "predicado": "hijo_de", "objeto_id": "kethrin"},
        {"id": "H-0004", "sujeto_id": "kethrin", "predicado": "adora", "objeto_id": "nerea"},
        {"id": "H-0005", "sujeto_id": "vaelm", "predicado": "ubicado_en", "objeto_id": "archipielago_sur"},
        {"id": "H-0006", "sujeto_id": "kethrin", "predicado": "domina", "objeto_id": "marea_rota"},
    ],
    "eventos": [
        {"id": "caida_primera_luna", "nombre": "Caída de la Primera Luna", "resumen": "La luna cae al mar.",
         "anio_inicio": 330, "lugar_id": "vaelm", "escala": "mundial",
         "participantes": [{"entidad_id": "kethrin", "rol": "testigo"}]},
    ],
    "leyes": [
        {"id": "L-001", "sistema_id": "marea_rota", "dominio": "magia", "tipo": "costo",
         "descripcion": "La Marea Rota cuesta memoria, no puede tocar dioses y alcanza 5 km como máximo.",
         "expresion": {"si": {"==": [{"var": "uso.sistema"}, "marea_rota"]},
                       "entonces": {"and": [{"in": ["memoria", {"var": "uso.costo"}]},
                                            {"!=": [{"var": "uso.objetivo_tipo"}, "deidad"]},
                                            {"<=": [{"var": "uso.alcance_km"}, 5]}]}},
         "alcance": {"regiones": ["archipielago_sur"]}},
    ],
}


def construir(tmp_path, mundo: Mundo, semilla: dict, calendario: dict | None = None) -> Canon:
    canon = crear_mundo(mundo, calendario=calendario, ruta=tmp_path / mundo.id / "canon.sqlite")
    with canon.escritura() as conn:
        aplicar_cambios(conn, cambios_de_semilla(semilla), aprobado_por="prueba")
    return canon


@pytest.fixture
def canon_fantasia(tmp_path) -> Canon:
    mundo = Mundo(id="mar_partido_w", nombre="El Mar Partido", generos=["fantasia", "maritimo_aventura"])
    return construir(tmp_path, mundo, SEMILLA_FANTASIA, CALENDARIO)


@pytest.fixture
def vista_fantasia(canon_fantasia) -> VistaCanon:
    return VistaCanon.desde_canon(canon_fantasia)


def cambio(op: str, objeto: str, **datos) -> Cambio:
    return Cambio(operacion=op, tipo_objeto=objeto, datos=datos, motivo="prueba", propuesto_por="prueba")
