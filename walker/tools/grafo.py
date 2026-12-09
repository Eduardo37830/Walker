"""Grafo del mundo con NetworkX: vecinos afectados, caminos, genealogía y grafo vigente en un año."""

from __future__ import annotations

from typing import Any

import networkx as nx

from walker.tools.canon import VistaCanon
from walker.tools.tiempo import existe_en, vigente


def construir(vista: VistaCanon, anio: int | None = None) -> nx.MultiGraph:
    """Grafo no dirigido: entidades + hechos (+ participación y causalidad de eventos)."""
    g = nx.MultiGraph()
    for e in vista.entidades.values():
        g.add_node(e["id"], tipo=e["tipo"], nombre=e["nombre"])
    for h in vista.hechos.values():
        if h["objeto_id"] and h["objeto_id"] in g and h["sujeto_id"] in g and (anio is None or vigente(h, anio)):
            g.add_edge(h["sujeto_id"], h["objeto_id"], key=h["id"], predicado=h["predicado"])
    for ev in vista.eventos.values():
        if ev["entidad_id"] not in g:
            continue
        for p in ev["participantes"]:
            if p["entidad_id"] in g:
                g.add_edge(ev["entidad_id"], p["entidad_id"], key=f"part:{p['rol']}", predicado=p["rol"])
        for c in ev["causas"]:
            if c in g:
                g.add_edge(c, ev["entidad_id"], key="causa", predicado="causa")
        if ev["lugar_id"] in g:
            g.add_edge(ev["entidad_id"], ev["lugar_id"], key="lugar", predicado="ocurre_en")
    return g


def vecinos_afectados(vista: VistaCanon, origen: list[str], profundidad: int = 2) -> list[dict[str, Any]]:
    """Entidades a distancia 1..profundidad de cualquier id de `origen` (BFS), más cercanas primero."""
    g = construir(vista)
    distancias: dict[str, int] = {}
    for o in origen:
        if o not in g:
            continue
        for nodo, d in nx.single_source_shortest_path_length(g, o, cutoff=profundidad).items():
            if d > 0 and nodo not in origen and (nodo not in distancias or d < distancias[nodo]):
                distancias[nodo] = d
    return [{"id": n, "profundidad": d, "nombre": vista.nombre(n), "tipo": vista.tipo_de(n)}
            for n, d in sorted(distancias.items(), key=lambda x: (x[1], x[0]))]


def camino(vista: VistaCanon, a: str, b: str) -> list[dict[str, Any]]:
    """Ruta más corta entre dos entidades, con el predicado de cada salto."""
    g = construir(vista)
    try:
        nodos = nx.shortest_path(g, a, b)
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return []
    pasos = []
    for x, y in zip(nodos, nodos[1:], strict=False):
        datos = next(iter(g.get_edge_data(x, y).items()))
        pasos.append({"desde": x, "hasta": y, "via": datos[0], "predicado": datos[1]["predicado"]})
    return pasos


def genealogia(vista: VistaCanon, eid: str) -> dict[str, Any]:
    padres_de: dict[str, list[str]] = {}
    for h in vista.hechos.values():
        if h["predicado"] == "hijo_de" and h["objeto_id"]:
            padres_de.setdefault(h["sujeto_id"], []).append(h["objeto_id"])
        elif h["predicado"] == "padre_de" and h["objeto_id"]:
            padres_de.setdefault(h["objeto_id"], []).append(h["sujeto_id"])
    hijos_de: dict[str, list[str]] = {}
    for hijo, padres in padres_de.items():
        for p in padres:
            hijos_de.setdefault(p, []).append(hijo)

    def ancestros(x: str, vistos: set[str]) -> list[dict[str, Any]]:
        return [{"id": p, "nombre": vista.nombre(p), "padres": ancestros(p, vistos | {p})}
                for p in padres_de.get(x, []) if p not in vistos]

    def descendientes(x: str, vistos: set[str]) -> list[dict[str, Any]]:
        return [{"id": h, "nombre": vista.nombre(h), "hijos": descendientes(h, vistos | {h})}
                for h in hijos_de.get(x, []) if h not in vistos]

    return {"id": eid, "nombre": vista.nombre(eid), "ancestros": ancestros(eid, {eid}),
            "descendientes": descendientes(eid, {eid})}


def grafo_para_ui(vista: VistaCanon, anio: int | None = None) -> dict[str, Any]:
    """Forma `{anio, nodos, aristas}` del contrato `GET /grafo` (docs/api.md)."""
    grado: dict[str, int] = {}
    aristas = []
    for h in vista.hechos.values():
        if not h["objeto_id"] or h["objeto_id"] not in vista.entidades or h["sujeto_id"] not in vista.entidades:
            continue
        aristas.append({"id": h["id"], "fuente": h["sujeto_id"], "destino": h["objeto_id"],
                        "predicado": h["predicado"], "valido_desde": h["valido_desde"],
                        "valido_hasta": h["valido_hasta"], "vigente": anio is None or vigente(h, anio)})
        for x in (h["sujeto_id"], h["objeto_id"]):
            grado[x] = grado.get(x, 0) + 1
    for ev in vista.eventos.values():
        for p in ev["participantes"]:
            if p["entidad_id"] in vista.entidades and ev["entidad_id"] in vista.entidades:
                aristas.append({"id": f"{ev['entidad_id']}:{p['entidad_id']}:{p['rol']}",
                                "fuente": p["entidad_id"], "destino": ev["entidad_id"], "predicado": p["rol"],
                                "valido_desde": ev["anio_inicio"], "valido_hasta": None,
                                "vigente": anio is None or anio >= ev["anio_inicio"]})
                for x in (p["entidad_id"], ev["entidad_id"]):
                    grado[x] = grado.get(x, 0) + 1
    nodos = [{"id": e["id"], "nombre": e["nombre"], "tipo": e["tipo"], "raiz": vista.onto.raiz(e["tipo"]),
              "resumen": e["resumen"], "nace_en": e.get("nace_en"), "muere_en": e.get("muere_en"),
              "vivo": anio is None or existe_en(e, anio), "grado": grado.get(e["id"], 0)}
             for e in vista.entidades.values()]
    return {"anio": anio, "nodos": nodos, "aristas": aristas}
