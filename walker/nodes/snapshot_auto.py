"""Snapshot automático antes de escribir en el canon (WALKER.md §2.4)."""

from __future__ import annotations

from walker.config import get_settings
from walker.nodes.comun import instrumentado, nota
from walker.state import EstadoWalker
from walker.tools.snapshots import GestorSnapshots


@instrumentado("snapshot_auto")
def nodo(s: EstadoWalker) -> dict:
    if s.get("mundo_nuevo") or not s.get("mundo_id"):
        return {"snapshot_previo": None}
    gestor = GestorSnapshots(s["mundo_id"], data_dir=get_settings().data_dir)
    m = gestor.crear(f"auto · antes de: {(s.get('pedido') or '')[:40]}", auto=True, rama=s.get("rama") or "canon")
    nota("snapshot_auto", f"Guardo el estado actual como «{m['snapshot_id']}».")
    return {"snapshot_previo": m["snapshot_id"]}
