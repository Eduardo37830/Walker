"""Auditoría completa de un canon: todos los validadores deterministas sobre el mundo entero.

La usan `GET /mundos/{m}/hallazgos` y `python -m walker.cli validar`.
"""

from __future__ import annotations

from typing import Any

from walker.schemas import Cambio, Hallazgo
from walker.store.db import Canon
from walker.tools.canon import Simulacion, VistaCanon, simular
from walker.tools.conflictos import buscar_conflictos, huecos
from walker.tools.leyes import validar_leyes, validar_ontologia
from walker.tools.tiempo import anacronismos

ORDEN_SEVERIDAD = {"error": 0, "advertencia": 1, "sugerencia": 2}


def auditar(vista: VistaCanon) -> dict[str, Any]:
    """Devuelve `{hallazgos, huecos}` del mundo completo, sin duplicados y ordenados por severidad."""
    crudos: list[Hallazgo] = (validar_ontologia(vista) + validar_leyes(vista) + anacronismos(vista)
                              + buscar_conflictos(vista))
    vistos: set[tuple[str, str]] = set()
    hallazgos = []
    for h in sorted(crudos, key=lambda h: (ORDEN_SEVERIDAD.get(h.severidad, 9), h.tipo)):
        if (h.tipo, h.descripcion) not in vistos:
            vistos.add((h.tipo, h.descripcion))
            hallazgos.append(h.model_dump())
    return {"hallazgos": hallazgos, "huecos": huecos(vista)}


def revision_legal(sim: Simulacion, cambios: list[Cambio]) -> list[Hallazgo]:
    """Lo que revisa el Legislador: estructura de cada cambio, firmas de hechos, simulación, ontología y leyes."""
    vista = sim.vista
    estructura = [h for c in cambios for h in vista.onto.validar_estructura(c)]
    # firmas de hechos que ni siquiera entraron en la simulación (p. ej. sujeto inexistente)
    simulados = {(h["sujeto_id"], h["predicado"], h["objeto_id"]) for h in vista.hechos.values()}
    firmas = [h for c in cambios if c.operacion == "crear" and c.tipo_objeto == "hecho"
              and (c.datos.get("sujeto_id"), c.datos.get("predicado"), c.datos.get("objeto_id")) not in simulados
              for h in vista.onto.validar_hecho(c.datos, vista.tipo_de)]
    return (estructura + firmas + sim.errores + validar_ontologia(vista, sim.ids_tocados)
            + validar_leyes(vista, sim.ids_tocados))


def revisar_propuesta(canon: Canon, cambios: list[Cambio]) -> dict[str, list[Hallazgo]]:
    """Revisión determinista completa de una propuesta (sin LLM), agrupada por agente. No escribe en el canon."""
    sim = simular(canon, cambios)
    return {"legislador": revision_legal(sim, cambios),
            "historiador": anacronismos(sim.vista, sim.ids_tocados),
            "guardian": buscar_conflictos(sim.vista, sim.ids_tocados)}


VIDA = ("nace_en", "muere_en")


def _accesorio(c: dict[str, Any]) -> bool:
    """Lo que se puede quitar sin dejar de cumplir el pedido: relaciones (`hecho`) y retoques de una entidad.

    Nunca un evento, una entidad nueva, una baja ni un cambio de fechas de vida: eso suele ser el pedido mismo.
    """
    if c["tipo_objeto"] == "hecho":
        return True
    if c["operacion"] == "modificar" and c["tipo_objeto"] == "entidad":
        return all(c["datos"].get(k) is None for k in VIDA)
    return False


def _errores(canon: Canon, cambios: list[dict[str, Any]]) -> int:
    rev = revisar_propuesta(canon, [Cambio(**c) for c in cambios])
    return sum(h.severidad == "error" for hs in rev.values() for h in hs)


def podar(canon: Canon, cambios: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Quita, de a uno y con avidez, los cambios accesorios cuya ausencia reduce los errores. Devuelve
    (cambios que quedan, cambios quitados). Determinista y sin LLM: un adorno roto no vale otro intento del modelo.
    """
    restantes = list(cambios)
    quitados: list[dict[str, Any]] = []
    actuales = _errores(canon, restantes)
    while actuales and len(restantes) > 1:
        mejor: tuple[int, int] | None = None  # (índice, errores sin él)
        for i, c in enumerate(restantes):
            if not _accesorio(c):
                continue
            sin = _errores(canon, restantes[:i] + restantes[i + 1:])
            if sin < actuales and (mejor is None or sin < mejor[1]):
                mejor = (i, sin)
        if mejor is None:
            break
        quitados.append(restantes.pop(mejor[0]))
        actuales = mejor[1]
    return restantes, quitados
