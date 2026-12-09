"""Aplicar: el ÚNICO nodo que escribe en el canon, y solo con `decision_humana == "aprobar"`."""

from __future__ import annotations

import logging
import shutil

from walker import llm as llm_mod
from walker.config import get_settings
from walker.nodes.comun import cambios_de, canon_de, emitir, instrumentado, nota
from walker.schemas import Mundo
from walker.state import EstadoWalker
from walker.store.db import Canon, dir_mundo, ruta_canon
from walker.tools.auditoria import revisar_propuesta
from walker.tools.busqueda import reindexar
from walker.tools.canon import ErrorAplicar, VistaCanon, aplicar_cambios, crear_mundo
from walker.tools.ontologia import Ontologia
from walker.tools.snapshots import GestorSnapshots

log = logging.getLogger(__name__)


class EscrituraNoAutorizada(PermissionError):
    pass


def _canon_destino(s: EstadoWalker) -> tuple[Canon, str]:
    """Canon real donde escribir. En génesis crea el mundo con la ontología del canon temporal."""
    mn = s.get("mundo_nuevo")
    if not mn:
        return canon_de(s), s["mundo_id"]
    temporal = canon_de(s)
    with temporal.lectura() as conn:
        onto = Ontologia.desde_conn(conn)
    mundo = Mundo(**mn["mundo"])
    canon = crear_mundo(mundo, ontologia=onto, calendario=mn.get("calendario"), ruta=ruta_canon(mundo.id))
    return canon, mundo.id


def _nombre_snapshot(s: EstadoWalker, mundo_id: str) -> str | None:
    sid = s.get("snapshot_previo")
    if not sid:
        return None
    try:
        rama = s.get("rama") or "canon"
        return next((m["nombre"] for m in GestorSnapshots(mundo_id).listar(rama) if m["snapshot_id"] == sid), sid)
    except Exception:  # noqa: BLE001 — el nombre es cosmético
        return sid


@instrumentado("aplicar")
def nodo(s: EstadoWalker) -> dict:
    if s.get("decision_humana") != "aprobar":  # invariante principal (CLAUDE.md)
        raise EscrituraNoAutorizada("aplicar solo corre tras una aprobación humana explícita")
    cambios = cambios_de(s, incluir_descartadas=False)
    # última barrera, en código: aprobar no basta si la propuesta viola el canon (el Legislador la bloquea)
    rev = revisar_propuesta(canon_de(s), cambios)
    bloqueos = [h for hs in rev.values() for h in hs if h.severidad == "error"]
    if bloqueos:
        detalle = "; ".join(h.descripcion for h in bloqueos[:3])
        emitir("error", nodo="aplicar", mensaje=f"Bloqueado: la propuesta viola el canon. {detalle}")
        return {"ids_aplicados": [], "error_aplicar": detalle}
    canon, mundo_id = _canon_destino(s)
    try:
        with canon.escritura() as conn:  # una sola transacción: o entra todo o nada
            res = aplicar_cambios(conn, cambios, rama=s.get("rama") or "canon", aprobado_por="humano",
                                  snapshot_previo=s.get("snapshot_previo"))
    except ErrorAplicar as e:
        if s.get("mundo_nuevo"):  # génesis fallida: no dejar un mundo vacío a medio crear
            shutil.rmtree(dir_mundo(mundo_id), ignore_errors=True)
        emitir("error", nodo="aplicar", mensaje=f"No pude aplicar la propuesta; el canon no cambió. {e}")
        return {"ids_aplicados": [], "error_aplicar": str(e)}
    ids = res.ids_tocados
    nota("aplicar", f"Entinto {len(res.efectos)} cambios en el canon.")
    try:
        vista = VistaCanon.desde_canon(canon)
        tocar = None if s.get("mundo_nuevo") else ids
        reindexar(vista, get_settings().data_dir, llm_mod.obtener().embeber, tocar)
    except Exception as e:  # noqa: BLE001 — el índice se puede reconstruir; el canon ya está escrito
        log.warning("reindexación omitida: %s", e)
    emitir("aplicado", snapshot_id=s.get("snapshot_previo"), snapshot_nombre=_nombre_snapshot(s, mundo_id),
           ids_tocados=ids, mundo_id=mundo_id)
    return {"ids_aplicados": ids, "mundo_id": mundo_id, "mundo_nuevo": None}
