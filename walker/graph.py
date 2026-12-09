"""Construcción y compilación del grafo de Walker (WALKER.md §10).

START → walker ─┬─ consulta ─► consultar ─► responder → END
                ├─ crear ─────► arquitecto ─────────────┐
                ├─ suceso ────► arquitecto ─► cronista ─┤
                ├─ que_si ────► ramificar ─► arquitecto ─► cronista ─┤
                ├─ crear_lote ─► Send × N ─► arquitecto_lote ─► consolidar ─┤
                ├─ ontologia ─► ontologo ───────────────┤
                ├─ genesis ───► genesis ────────────────┤
                ├─ snapshot ──► gestor_snapshots ─► responder
                └─ fuera_de_alcance ─► responder
  … ─► legislador ─► historiador ─► guardian ─┬─ (errores e intentos < máx) ─► generador
                                               ├─ (sin cambios) ─► responder
                                               └─ aprobar [interrupt] ─┬─ aprobar ─► snapshot_auto ─► aplicar ─► resp.
                                                                       ├─ editar ──► generador
                                                                       └─ rechazar ► responder
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from walker.config import get_settings
from walker.nodes import (
    aplicar,
    aprobar,
    arquitecto,
    consultar,
    cronista,
    genesis,
    gestor_snapshots,
    guardian,
    historiador,
    legislador,
    ontologo,
    ramificar,
    responder,
    snapshot_auto,
    walker,
)
from walker.nodes.comun import errores, ultimo_mensaje, vista_de
from walker.state import EstadoWalker
from walker.tools.leyes import ley_nombrada

GENERADOR = {"genesis": "genesis", "ontologia": "ontologo"}


def generador(s: EstadoWalker) -> str:
    return GENERADOR.get(s.get("intencion") or "", "arquitecto")


def enrutar(s: EstadoWalker):
    intencion = s["intencion"]
    if intencion == "crear_lote":  # fan-out: un arquitecto por sub-pedido, en paralelo
        return [Send("arquitecto_lote", {**s, "pedido": sub}) for sub in s["lote"]]
    return {"consulta": "consultar", "crear": "arquitecto", "suceso": "arquitecto", "que_si": "ramificar",
            "ontologia": "ontologo", "genesis": "genesis", "snapshot": "gestor_snapshots",
            "fuera_de_alcance": "responder"}[intencion]


def tras_arquitecto(s: EstadoWalker) -> str:
    return "cronista" if s.get("intencion") in ("suceso", "que_si") and s.get("propuesta") else "legislador"


def reparable(s: EstadoWalker, error: dict) -> bool:
    """Una ley violada por el pedido mismo (el usuario nombró lo que regula) no se corrige reintentando:
    el arquitecto es literal a propósito. Si la violación es un adorno del generador, sí se reintenta."""
    if error["tipo"] != "ley":
        return True
    if s.get("mundo_nuevo") or not s.get("mundo_id"):
        return True
    return not ley_nombrada(vista_de(s), error.get("regla_o_hecho"), ultimo_mensaje(s))


def hay_problemas(s: EstadoWalker) -> str:
    """Reintenta solo lo que el generador puede arreglar; lo demás va a la aprobación, donde se ve el bloqueo."""
    if not (s.get("propuesta") or s.get("consecuencias")):
        return "responder"
    reparables = [e for e in errores(s) if reparable(s, e)]
    if reparables and (s.get("intentos") or 0) < get_settings().max_reintentos:
        return "reintentar"
    return "aprobar"


def tras_aprobar(s: EstadoWalker) -> str:
    return {"aprobar": "snapshot_auto", "editar": "reintentar"}.get(s.get("decision_humana") or "", "responder")


def construir(checkpointer: BaseCheckpointSaver | None = None):
    g = StateGraph(EstadoWalker)
    nodos = {
        "walker": walker.nodo, "consultar": consultar.nodo, "arquitecto": arquitecto.nodo,
        "arquitecto_lote": arquitecto.nodo_lote, "consolidar": arquitecto.consolidar, "ontologo": ontologo.nodo,
        "genesis": genesis.nodo, "ramificar": ramificar.nodo, "cronista": cronista.nodo,
        "legislador": legislador.nodo, "historiador": historiador.nodo, "guardian": guardian.nodo,
        "aprobar": aprobar.nodo, "snapshot_auto": snapshot_auto.nodo, "aplicar": aplicar.nodo,
        "gestor_snapshots": gestor_snapshots.nodo, "responder": responder.nodo,
    }
    for nombre, fn in nodos.items():
        g.add_node(nombre, fn)

    g.add_edge(START, "walker")
    g.add_conditional_edges("walker", enrutar, ["consultar", "arquitecto", "arquitecto_lote", "ramificar",
                                                "ontologo", "genesis", "gestor_snapshots", "responder"])
    g.add_edge("consultar", "responder")
    g.add_edge("ramificar", "arquitecto")
    g.add_conditional_edges("arquitecto", tras_arquitecto, ["cronista", "legislador"])
    g.add_edge("arquitecto_lote", "consolidar")  # espera a todas las ramas del Send
    g.add_edge("consolidar", "legislador")
    g.add_edge("ontologo", "legislador")
    g.add_edge("genesis", "legislador")
    g.add_edge("cronista", "legislador")
    g.add_edge("legislador", "historiador")
    g.add_edge("historiador", "guardian")

    destinos_generador = {"arquitecto": "arquitecto", "ontologo": "ontologo", "genesis": "genesis"}

    def reintento_o(otro):
        def f(s: EstadoWalker) -> str:
            r = otro(s)
            return generador(s) if r == "reintentar" else r
        return f

    g.add_conditional_edges("guardian", reintento_o(hay_problemas),
                            {**destinos_generador, "aprobar": "aprobar", "responder": "responder"})
    g.add_conditional_edges("aprobar", reintento_o(tras_aprobar),
                            {**destinos_generador, "snapshot_auto": "snapshot_auto", "responder": "responder"})
    g.add_edge("snapshot_auto", "aplicar")
    g.add_edge("aplicar", "responder")
    g.add_edge("gestor_snapshots", "responder")
    g.add_edge("responder", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())


def construir_persistente(ruta: Path | None = None):
    """Grafo con checkpoints en SQLite (un archivo para todas las conversaciones)."""
    ruta = Path(ruta or Path(get_settings().data_dir) / "checkpoints.sqlite")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta, check_same_thread=False)
    return construir(SqliteSaver(conn))


def thread_id(mundo_id: str | None, rama: str, sesion: str) -> str:
    return f"{mundo_id or 'genesis'}:{rama}:{sesion}"
