"""Acceso de solo lectura al canon para las rutas REST."""

from __future__ import annotations

from pathlib import Path

from fastapi import HTTPException

from walker.config import get_settings
from walker.store.db import Canon, ruta_canon
from walker.tools.canon import VistaCanon
from walker.tools.snapshots import GestorSnapshots


def data_dir() -> Path:
    return Path(get_settings().data_dir)


def canon(mundo_id: str, rama: str = "canon") -> Canon:
    c = Canon(ruta_canon(mundo_id, rama, data_dir()))
    if not c.existe():
        raise HTTPException(404, f"No existe el mundo '{mundo_id}' (rama {rama}).")
    return c


def vista(mundo_id: str, rama: str = "canon") -> VistaCanon:
    return VistaCanon.desde_canon(canon(mundo_id, rama))


def gestor(mundo_id: str) -> GestorSnapshots:
    canon(mundo_id)
    return GestorSnapshots(mundo_id, data_dir())


def mundos() -> list[VistaCanon]:
    base = data_dir() / "worlds"
    if not base.exists():
        return []
    return [VistaCanon.desde_canon(Canon(r)) for r in sorted(base.glob("*/canon.sqlite"))]
