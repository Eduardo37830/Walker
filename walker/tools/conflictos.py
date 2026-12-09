"""Detector de contradicciones estructurales (parte de código del guardián, WALKER.md §11).

La contradicción *semántica* con el canon la explica el LLM; aquí solo hay reglas deterministas.
"""

from __future__ import annotations

import unicodedata
from itertools import combinations
from typing import Any

from walker.schemas import Hallazgo
from walker.tools.canon import VistaCanon
from walker.tools.tiempo import calendario_de

INF = float("inf")


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().replace("_", " ").split())


def _intervalo(h: dict[str, Any]) -> tuple[float, float]:
    return (-INF if h["valido_desde"] is None else h["valido_desde"],
            INF if h["valido_hasta"] is None else h["valido_hasta"])


def _se_solapan(a: dict[str, Any], b: dict[str, Any]) -> bool:
    (a1, a2), (b1, b2) = _intervalo(a), _intervalo(b)
    return a1 <= b2 and b1 <= a2


def solapes_funcionales(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    f = calendario_de(vista).a_calendario
    hallazgos: list[Hallazgo] = []
    grupos: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for h in vista.hechos.values():
        pred = vista.onto.predicados.get(h["predicado"])
        if not pred or pred.cardinalidad != "1":
            continue
        lados = ["sujeto", "objeto"] if pred.funcional_en == "ambos" else [pred.funcional_en]
        for lado in lados:
            clave = h["sujeto_id"] if lado == "sujeto" else (h["objeto_id"] or h["valor"])
            if clave:
                grupos.setdefault((h["predicado"], lado, clave), []).append(h)
    for (pred, lado, clave), hechos in grupos.items():
        for a, b in combinations(sorted(hechos, key=lambda h: h["id"]), 2):
            if not _se_solapan(a, b):
                continue
            if ids_tocados is not None and a["id"] not in ids_tocados and b["id"] not in ids_tocados:
                continue
            nuevo, previo = (b, a) if ids_tocados is None or b["id"] in (ids_tocados or []) else (a, b)
            otro = "sujeto_id" if lado == "objeto" else "objeto_id"
            ini = max(_intervalo(a)[0], _intervalo(b)[0])
            desde = f(int(ini)) if ini != -INF else "siempre"
            hallazgos.append(Hallazgo(
                severidad="error", tipo="contradiccion", regla_o_hecho=previo["id"],
                afecta=[x for x in dict.fromkeys([clave, nuevo[otro], previo[otro]]) if x],
                descripcion=f"«{pred}» admite un solo valor por {lado} a la vez: {vista.nombre(clave)} tendría "
                            f"a {vista.nombre(previo[otro] or '')} ({previo['id']}) y a "
                            f"{vista.nombre(nuevo[otro] or '')} ({nuevo['id'] or 'nuevo'}) desde {desde}.",
            ))
    return hallazgos


def duplicados(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    por_nombre: dict[tuple[str, str], list[str]] = {}
    for e in vista.entidades.values():
        por_nombre.setdefault((_normalizar(e["nombre"]), vista.onto.raiz(e["tipo"])), []).append(e["id"])
    hallazgos = []
    for (nombre, raiz), ids in por_nombre.items():
        if len(ids) < 2 or (ids_tocados is not None and not set(ids) & set(ids_tocados)):
            continue
        hallazgos.append(Hallazgo(
            severidad="advertencia", tipo="duplicado", afecta=sorted(ids),
            descripcion=f"Posible duplicado: {len(ids)} entidades de tipo {raiz} se llaman «{nombre}» "
                        f"({', '.join(sorted(ids))}).",
        ))
    return hallazgos


def referencias_rotas(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    hallazgos = []
    for ev in vista.eventos.values():
        if ids_tocados is not None and ev["entidad_id"] not in ids_tocados:
            continue
        for a in ev["acciones"]:
            for campo in ("actor", "objetivo", "destino", "sistema"):
                ref = a.get(campo)
                if ref and not vista.existe(ref):
                    hallazgos.append(Hallazgo(
                        severidad="error", tipo="referencia_rota", afecta=[ref, ev["entidad_id"]],
                        descripcion=f"La acción de «{vista.nombre(ev['entidad_id'])}» usa {campo} '{ref}', "
                                    f"que no existe en el canon"
                                    + (" (fue retirado)." if ref in vista.retiradas else "."),
                    ))
    for h in vista.hechos.values():
        if ids_tocados is not None and h["id"] not in ids_tocados:
            continue
        for ref in (h["sujeto_id"], h["objeto_id"]):
            if ref and ref in vista.retiradas:
                hallazgos.append(Hallazgo(
                    severidad="advertencia", tipo="referencia_rota", afecta=[ref], regla_o_hecho=h["id"],
                    descripcion=f"El hecho {h['id']} menciona a '{ref}', que fue retirado del canon.",
                ))
    return hallazgos


def causalidad_invertida(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    f = calendario_de(vista).a_calendario
    hallazgos = []
    for ev in vista.eventos.values():
        for causa in ev["causas"]:
            c = vista.eventos.get(causa)
            if not c or c["anio_inicio"] <= ev["anio_inicio"]:
                continue
            if ids_tocados is not None and ev["entidad_id"] not in ids_tocados and causa not in ids_tocados:
                continue
            hallazgos.append(Hallazgo(
                severidad="error", tipo="contradiccion", afecta=[ev["entidad_id"], causa],
                descripcion=f"«{vista.nombre(causa)}» ({f(c['anio_inicio'])}) no puede causar "
                            f"«{vista.nombre(ev['entidad_id'])}» ({f(ev['anio_inicio'])}): ocurre después.",
            ))
    return hallazgos


def buscar_conflictos(vista: VistaCanon, ids_tocados: list[str] | None = None) -> list[Hallazgo]:
    return (solapes_funcionales(vista, ids_tocados) + duplicados(vista, ids_tocados)
            + referencias_rotas(vista, ids_tocados) + causalidad_invertida(vista, ids_tocados))


# ─────────────────────────────────────────────────────────────────────────────
# Huecos (Salud del canon y notas al margen): código, sin LLM
# ─────────────────────────────────────────────────────────────────────────────

ESCALAS_GRANDES = ("regional", "mundial", "cosmica")


def huecos(vista: VistaCanon, salto_minimo: int = 150) -> list[dict[str, Any]]:
    f = calendario_de(vista).a_calendario
    salida: list[dict[str, Any]] = []
    for e in vista.entidades.values():
        if vista.onto.es_a(e["tipo"], "faccion") and not (e["atributos"] or {}).get("motivacion"):
            salida.append({"tipo": "sin_motivacion", "afecta": [e["id"]],
                           "descripcion": f"{e['nombre']} no tiene motivación registrada."})
    for ev in vista.eventos.values():
        if ev["escala"] in ESCALAS_GRANDES and not ev["causas"]:
            salida.append({"tipo": "evento_sin_causa", "afecta": [ev["entidad_id"]],
                           "descripcion": f"«{vista.nombre(ev['entidad_id'])}» ({ev['escala']}) no tiene causa."})
    anios = sorted({ev["anio_inicio"] for ev in vista.eventos.values()})
    for a, b in zip(anios, anios[1:], strict=False):
        if b - a >= salto_minimo:
            salida.append({"tipo": "vacio_temporal", "afecta": [], "desde": a, "hasta": b,
                           "descripcion": f"Entre {f(a)} y {f(b)} no ocurre nada registrado."})
    for e in vista.entidades.values():
        if vista.onto.es_a(e["tipo"], "era"):  # una era es un marco temporal, no necesita relaciones
            continue
        if not vista.hechos_de(e["id"]) and not vista.participaciones(e["id"]) and e["id"] not in vista.eventos:
            salida.append({"tipo": "aislada", "afecta": [e["id"]],
                           "descripcion": f"{e['nombre']} no está relacionada con nada."})
    return salida
