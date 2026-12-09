"""Ramificar: «¿y si…?» crea una rama (copia del canon) y el resto del flujo trabaja sobre ella."""

from __future__ import annotations

import re
import unicodedata

from walker.config import get_settings
from walker.nodes.comun import instrumentado, nota
from walker.state import EstadoWalker
from walker.tools.snapshots import GestorSnapshots


def nombre_rama(pedido: str, existentes: list[str]) -> str:
    t = unicodedata.normalize("NFKD", pedido).encode("ascii", "ignore").decode().lower()
    palabras = [p for p in re.findall(r"[a-z0-9]+", t) if p not in {"y", "si", "que", "pasaria", "el", "la", "de"}]
    base = "que_si_" + "_".join(palabras[:5])[:32].strip("_")
    nombre, n = base, 1
    while nombre in existentes:
        n += 1
        nombre = f"{base}_{n}"
    return nombre


@instrumentado("ramificar")
def nodo(s: EstadoWalker) -> dict:
    gestor = GestorSnapshots(s["mundo_id"], data_dir=get_settings().data_dir)
    rama = nombre_rama(s.get("pedido") or "", gestor.ramas())
    gestor.crear_rama(rama, desde="actual")
    nota("ramificar", f"Abro la rama «{rama}»; el canon principal no se toca.")
    return {"rama": rama}
