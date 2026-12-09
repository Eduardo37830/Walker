"""Los mundos semilla de la demo cargan limpios y la auditoría detecta lo que se les rompa."""

from __future__ import annotations

import pytest

from walker.config import RAIZ
from walker.schemas import Cambio
from walker.tools.auditoria import auditar
from walker.tools.canon import VistaCanon, cargar_semilla, simular

SEMILLAS = sorted((RAIZ / "seeds").glob("mundo_*.json"))


@pytest.mark.parametrize("ruta", SEMILLAS, ids=lambda p: p.stem)
def test_semilla_sin_errores(ruta, tmp_path):
    vista = VistaCanon.desde_canon(cargar_semilla(ruta, data_dir=tmp_path))
    rep = auditar(vista)
    assert [h for h in rep["hallazgos"] if h["severidad"] == "error"] == []
    assert vista.conteos()["entidades"] >= 15 and vista.leyes


def test_auditoria_detecta_ley_violada(tmp_path):
    canon = cargar_semilla(RAIZ / "seeds" / "mundo_demo.json", data_dir=tmp_path)
    ataque = Cambio(operacion="crear", tipo_objeto="evento", motivo="prueba", propuesto_por="prueba", datos={
        "id": "ilen_contra_nerea", "nombre": "Ilen desafía a Nerea",
        "resumen": "Ilen lanza la Marea Rota contra la diosa.",
        "anio_inicio": 350, "lugar_id": "fosa_de_nerea", "escala": "regional",
        "participantes": [{"entidad_id": "ilen_varo", "rol": "atacante"}],
        "acciones": [{"actor": "ilen_varo", "verbos": ["invocar"], "sistema": "marea_rota", "costo": ["memoria"],
                      "objetivo": "nerea", "alcance_km": 2, "destino": None}]})
    sim = simular(canon, [ataque])
    rep = auditar(sim.vista)
    assert any(h["tipo"] == "ley" and h["regla_o_hecho"] == "L-001" for h in rep["hallazgos"])
