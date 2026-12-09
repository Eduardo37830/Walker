"""Búsqueda: tarjetas citables, léxico, año de la pregunta e índice vectorial (con embeddings falsos)."""

from walker.llm import _vector_fake
from walker.tools.busqueda import anio_de_pregunta, buscar, buscar_lexico, reindexar, tarjeta


def test_tarjeta_cita_entidad_y_hechos(vista_fantasia):
    t = tarjeta(vista_fantasia, "vaelm")
    assert t.startswith("[E:vaelm] Vaelm (isla)")
    assert "[H:H-0001] Kethrin gobierna Vaelm (312 TC–340 TC)" in t


def test_tarjeta_filtrada_por_anio(vista_fantasia):
    t = tarjeta(vista_fantasia, "vaelm", anio=350)
    assert "H-0002" in t and "H-0001" not in t


def test_lexico_encuentra_nombres_inventados(vista_fantasia):
    ids = [i for i, _ in buscar_lexico(vista_fantasia, "¿Quién gobernaba Vaelm cuando cayó la Primera Luna?")]
    assert ids[:2] == ["caida_primera_luna", "vaelm"] or set(ids[:2]) == {"caida_primera_luna", "vaelm"}


def test_anio_de_pregunta(vista_fantasia):
    assert anio_de_pregunta(vista_fantasia, "¿Quién gobernaba Vaelm en el año 320?") == 320
    assert anio_de_pregunta(vista_fantasia, "¿Y en 100 EM?") == -1100
    assert anio_de_pregunta(vista_fantasia, "¿Quién gobernaba Vaelm cuando cayó la Primera Luna?") == 330
    assert anio_de_pregunta(vista_fantasia, "¿Quién es Nerea?") is None


def test_indice_vectorial_y_fusion(vista_fantasia, tmp_path):
    def embeber(textos):
        return [_vector_fake(t) for t in textos]

    assert reindexar(vista_fantasia, tmp_path, embeber) == 10
    ids = buscar(vista_fantasia, "diosa de las mareas", 3, data_dir=tmp_path, embeber=embeber)
    assert "nerea" in ids
    # reindexación incremental de un id borrado no falla
    assert reindexar(vista_fantasia, tmp_path, embeber, ids=["nerea", "no_existe"]) == 1


def test_buscar_sin_indice_cae_a_lexico(vista_fantasia, tmp_path):
    def embeber_roto(_):
        raise ConnectionError("LM Studio apagado")

    assert buscar(vista_fantasia, "Kethrin", 3, data_dir=tmp_path, embeber=embeber_roto)[0] == "kethrin"
