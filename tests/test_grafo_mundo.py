"""Grafo del mundo (NetworkX): propagación, caminos, genealogía y vista por año."""

from walker.tools.grafo import camino, genealogia, grafo_para_ui, vecinos_afectados


def test_vecinos_afectados_por_profundidad(vista_fantasia):
    v = {x["id"]: x["profundidad"] for x in vecinos_afectados(vista_fantasia, ["nerea"], 2)}
    assert v["kethrin"] == 1  # Kethrin adora a Nerea
    assert v["vaelm"] == 2 and v["aldric"] == 2
    assert "nerea" not in v


def test_camino_entre_entidades(vista_fantasia):
    pasos = camino(vista_fantasia, "aldric", "nerea")
    assert [p["hasta"] for p in pasos][-1] == "nerea" and len(pasos) == 2


def test_genealogia(vista_fantasia):
    g = genealogia(vista_fantasia, "kethrin")
    assert g["descendientes"][0]["id"] == "aldric"


def test_grafo_en_un_anio(vista_fantasia):
    g = grafo_para_ui(vista_fantasia, 320)
    nodos = {n["id"]: n for n in g["nodos"]}
    assert nodos["kethrin"]["vivo"] and nodos["aldric"]["vivo"]  # ambos viven en el 320
    assert nodos["vaelm"]["grado"] >= 3
    aristas = {a["id"]: a for a in g["aristas"]}
    assert aristas["H-0001"]["vigente"] and not aristas["H-0002"]["vigente"]
    assert grafo_para_ui(vista_fantasia, 350)["nodos"][[n["id"] for n in g["nodos"]].index("kethrin")]["vivo"] is False
