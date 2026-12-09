"""Acceso al canon de un mundo (SQLite).

Invariante (WALKER.md §21): solo `tools/canon.aplicar_cambios` abre `escritura()`. La conexión de
`lectura()` se abre en modo `ro` de SQLite, así que cualquier intento de escribir con ella falla.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from walker.config import get_settings

SCHEMA = Path(__file__).with_name("schema.sql")


def dir_mundo(mundo_id: str, data_dir: Path | None = None) -> Path:
    return Path(data_dir or get_settings().data_dir) / "worlds" / mundo_id


def ruta_canon(mundo_id: str, rama: str = "canon", data_dir: Path | None = None) -> Path:
    base = dir_mundo(mundo_id, data_dir)
    if rama == "canon":
        return base / "canon.sqlite"
    return base / "ramas" / rama.removeprefix("rama/") / "canon.sqlite"


def _preparar(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def inicializar(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))


class Canon:
    """Un archivo `canon.sqlite`. No guarda conexiones abiertas: cada uso abre y cierra la suya."""

    def __init__(self, ruta: Path | str):
        self.ruta = Path(ruta)

    @classmethod
    def crear(cls, ruta: Path | str) -> Canon:
        ruta = Path(ruta)
        if ruta.exists():
            raise FileExistsError(f"Ya existe un canon en {ruta}")
        ruta.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(ruta)
        try:
            inicializar(conn)
            conn.commit()
        finally:
            conn.close()
        return cls(ruta)

    def existe(self) -> bool:
        return self.ruta.exists()

    @contextmanager
    def lectura(self) -> Iterator[sqlite3.Connection]:
        if not self.ruta.exists():
            raise FileNotFoundError(f"No existe el canon {self.ruta}")
        conn = _preparar(sqlite3.connect(f"{self.ruta.resolve().as_uri()}?mode=ro", uri=True))
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def escritura(self) -> Iterator[sqlite3.Connection]:
        """Transacción de escritura: commit al salir sin errores, rollback si hay excepción."""
        conn = _preparar(sqlite3.connect(self.ruta))
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def copia_en_memoria(self) -> sqlite3.Connection:
        """Copia consistente del canon en memoria (para simular propuestas sin tocar el archivo)."""
        destino = _preparar(sqlite3.connect(":memory:", check_same_thread=False))
        with self.lectura() as origen:
            origen.backup(destino)
        return destino
