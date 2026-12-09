"""Snapshots, ramas y archivos .walker (WALKER.md §13)."""

import shutil
import zipfile

import pytest

from tests.conftest import SEMILLA_FANTASIA, cambio
from walker.schemas import Mundo
from walker.tools.canon import VistaCanon, aplicar_cambios, cambios_de_semilla, crear_mundo
from walker.tools.snapshots import ErrorSnapshot, GestorSnapshots


@pytest.fixture
def gestor(tmp_path):
    mundo = Mundo(id="demo", nombre="El Mar Partido", generos=["fantasia", "maritimo_aventura"])
    canon = crear_mundo(mundo, data_dir=tmp_path)
    with canon.escritura() as conn:
        aplicar_cambios(conn, cambios_de_semilla(SEMILLA_FANTASIA))
    return GestorSnapshots("demo", data_dir=tmp_path)


def _matar_a_kethrin_antes(gestor):
    with gestor.canon().escritura() as conn:
        aplicar_cambios(conn, [cambio("modificar", "entidad", id="kethrin", muere_en=335),
                               cambio("crear", "entidad", id="orla", tipo="isla", nombre="Orla", resumen=".")])


def test_crear_y_listar(gestor):
    m = gestor.crear("Antes de la guerra", nota="estable")
    assert m["conteos"]["entidades"] == 10 and m["automatico"] is False and len(m["sha256_canon"]) == 64
    m2 = gestor.crear("auto", auto=True)
    lista = gestor.listar()
    assert [x["snapshot_id"] for x in lista] == [m2["snapshot_id"], m["snapshot_id"]]
    assert m2["padre"] == m["snapshot_id"]


def test_round_trip_crear_modificar_restaurar_comparar(gestor):
    antes = gestor.crear("base")
    _matar_a_kethrin_antes(gestor)
    diff = gestor.comparar(antes["snapshot_id"], "actual")
    assert diff["entidades"]["añadidas"] == ["orla"]
    assert diff["entidades"]["modificadas"][0]["id"] == "kethrin"
    respaldo = gestor.restaurar(antes["snapshot_id"])
    vista = VistaCanon.desde_canon(gestor.canon())
    assert not vista.existe("orla") and vista.entidades["kethrin"]["muere_en"] == 340
    # restaurar deja un snapshot automático del estado previo: se puede deshacer
    assert respaldo["automatico"] and gestor.comparar(antes["snapshot_id"], respaldo["snapshot_id"])[
        "entidades"]["añadidas"] == ["orla"]


def test_exportar_e_importar_verifica_hash(gestor, tmp_path):
    m = gestor.crear("exportable")
    destino = gestor.exportar(m["snapshot_id"], tmp_path / "fuera.walker")
    otro = GestorSnapshots("demo", data_dir=tmp_path / "otra_maquina")
    assert otro.importar(destino)["snapshot_id"] == m["snapshot_id"]

    manipulado = tmp_path / "manipulado.walker"
    with zipfile.ZipFile(destino) as z_in, zipfile.ZipFile(manipulado, "w") as z_out:
        for item in z_in.infolist():
            datos = z_in.read(item.filename)
            z_out.writestr(item, datos + b"x" if item.filename == "canon.sqlite" else datos)
    with pytest.raises(ErrorSnapshot, match="sha256"):
        GestorSnapshots("demo", data_dir=tmp_path / "tercera").importar(manipulado)


def test_rama_desde_snapshot_es_independiente(gestor):
    m = gestor.crear("punto de partida")
    _matar_a_kethrin_antes(gestor)
    rama = gestor.crear_rama("que_si_kethrin_vive", desde=m["snapshot_id"])
    assert VistaCanon.desde_canon(rama).entidades["kethrin"]["muere_en"] == 340
    assert VistaCanon.desde_canon(gestor.canon()).entidades["kethrin"]["muere_en"] == 335
    assert "que_si_kethrin_vive" in gestor.ramas()


def test_retencion_de_automaticos(gestor):
    manual = gestor.crear("manual")
    for _ in range(23):
        gestor.crear("auto", auto=True)
    lista = gestor.listar()
    assert sum(1 for x in lista if x["automatico"]) == 20
    assert manual["snapshot_id"] in {x["snapshot_id"] for x in lista}


def test_restaurar_inexistente(gestor):
    with pytest.raises(ErrorSnapshot):
        gestor.restaurar("no-existe")


def test_snapshot_no_deja_archivos_abiertos(gestor, tmp_path):
    gestor.crear("x")
    shutil.rmtree(tmp_path / "snapshots")  # en Windows fallaría si quedara un handle abierto
