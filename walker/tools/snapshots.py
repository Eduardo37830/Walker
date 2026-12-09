"""Snapshots, ramas y archivos `.walker` (WALKER.md §13).

Un `.walker` es un ZIP con `manifest.json`, `canon.sqlite` (copia consistente vía backup API de
SQLite) y `registro.jsonl`. Restaurar siempre deja antes un snapshot automático del estado actual.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import sqlite3
import tempfile
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from walker.config import get_settings
from walker.store.db import Canon, dir_mundo, ruta_canon
from walker.tools.canon import VistaCanon

FORMATO = "walker/1"
RETENCION_AUTOMATICOS = 20


class ErrorSnapshot(RuntimeError):
    pass


def _slug(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "snapshot"


def _sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _bytes_de_canon(canon: Canon) -> bytes:
    """Copia consistente del canon (backup API) como bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        destino_ruta = Path(tmp) / "canon.sqlite"
        destino = sqlite3.connect(destino_ruta)
        try:
            with canon.lectura() as origen:
                origen.backup(destino)
        finally:
            destino.close()
        return destino_ruta.read_bytes()


def _vista_de_bytes(datos: bytes) -> VistaCanon:
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "canon.sqlite"
        ruta.write_bytes(datos)
        return VistaCanon.desde_canon(Canon(ruta))


class GestorSnapshots:
    def __init__(self, mundo_id: str, data_dir: Path | None = None):
        self.mundo_id = mundo_id
        self.data_dir = Path(data_dir or get_settings().data_dir)
        self.dir = self.data_dir / "snapshots" / mundo_id

    # ── rutas ───────────────────────────────────────────────────────────────
    def canon(self, rama: str = "canon") -> Canon:
        return Canon(ruta_canon(self.mundo_id, rama, self.data_dir))

    def ramas(self) -> list[str]:
        base = dir_mundo(self.mundo_id, self.data_dir) / "ramas"
        return sorted(p.name for p in base.iterdir() if (p / "canon.sqlite").exists()) if base.exists() else []

    def _ruta(self, snapshot_id: str) -> Path:
        ruta = self.dir / f"{snapshot_id}.walker"
        if not ruta.exists():
            raise ErrorSnapshot(f"No existe el snapshot '{snapshot_id}'.")
        return ruta

    # ── crear / listar ─────────────────────────────────────────────────────
    def crear(self, nombre: str, nota: str = "", *, auto: bool = False, rama: str = "canon") -> dict[str, Any]:
        canon = self.canon(rama)
        datos = _bytes_de_canon(canon)
        vista = _vista_de_bytes(datos)
        ahora = datetime.now().astimezone()
        base_id = f"{ahora.strftime('%Y-%m-%dT%H-%M-%S')}_{_slug(nombre)}"
        snapshot_id, n = base_id, 1
        while (self.dir / f"{snapshot_id}.walker").exists():
            n += 1
            snapshot_id = f"{base_id}-{n}"
        previos = self.listar(rama)
        manifiesto = {
            "formato": FORMATO, "mundo_id": self.mundo_id, "rama": rama, "snapshot_id": snapshot_id,
            "nombre": nombre, "nota": nota, "automatico": auto, "creado_en": ahora.isoformat(timespec="seconds"),
            "padre": previos[0]["snapshot_id"] if previos else None, "conteos": vista.conteos(),
            "sha256_canon": _sha256(datos),
        }
        with canon.lectura() as conn:
            registro = "\n".join(json.dumps({k: r[k] for k in r.keys()}, ensure_ascii=False)
                                 for r in conn.execute("SELECT * FROM registro ORDER BY id"))
        self.dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(self.dir / f"{snapshot_id}.walker", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifiesto, ensure_ascii=False, indent=2))
            z.writestr("canon.sqlite", datos)
            z.writestr("registro.jsonl", registro)
        if auto:
            self._aplicar_retencion(rama)
        return manifiesto

    def listar(self, rama: str | None = "canon") -> list[dict[str, Any]]:
        """Manifiestos de la rama (o de todas si `rama` es None), del más reciente al más antiguo."""
        if not self.dir.exists():
            return []
        salida = []
        for ruta in self.dir.glob("*.walker"):
            m = self.manifiesto(ruta)
            if rama is None or m["rama"] == rama:
                salida.append(m)
        return sorted(salida, key=lambda m: (m["creado_en"], m["snapshot_id"]), reverse=True)

    @staticmethod
    def manifiesto(ruta: Path) -> dict[str, Any]:
        with zipfile.ZipFile(ruta) as z:
            return json.loads(z.read("manifest.json"))

    def _leer_canon(self, snapshot_id: str) -> bytes:
        with zipfile.ZipFile(self._ruta(snapshot_id)) as z:
            m = json.loads(z.read("manifest.json"))
            datos = z.read("canon.sqlite")
        if _sha256(datos) != m["sha256_canon"]:
            raise ErrorSnapshot(f"El snapshot '{snapshot_id}' está dañado: el sha256 no coincide.")
        return datos

    def _aplicar_retencion(self, rama: str) -> None:
        automaticos = [m for m in self.listar(rama) if m["automatico"]]
        for m in automaticos[RETENCION_AUTOMATICOS:]:
            (self.dir / f"{m['snapshot_id']}.walker").unlink(missing_ok=True)

    # ── restaurar / comparar ───────────────────────────────────────────────
    def restaurar(self, snapshot_id: str, rama: str = "canon") -> dict[str, Any]:
        """Reemplaza el canon de `rama` por el del snapshot. Devuelve el snapshot automático previo."""
        datos = self._leer_canon(snapshot_id)
        respaldo = self.crear(f"antes de restaurar {snapshot_id}", auto=True, rama=rama)
        destino = self.canon(rama).ruta
        tmp = destino.with_suffix(".restaurando")
        tmp.write_bytes(datos)
        tmp.replace(destino)
        return respaldo

    def _vista(self, ref: str, rama: str = "canon") -> VistaCanon:
        if ref == "actual":
            return VistaCanon.desde_canon(self.canon(rama))
        return _vista_de_bytes(self._leer_canon(ref))

    def comparar(self, a: str, b: str = "actual", rama: str = "canon") -> dict[str, Any]:
        va, vb = self._vista(a, rama), self._vista(b, rama)

        def diff(x: dict[str, dict], y: dict[str, dict]) -> dict[str, Any]:
            return {
                "añadidas": sorted(set(y) - set(x)),
                "eliminadas": sorted(set(x) - set(y)),
                "modificadas": [{"id": k, "antes": x[k], "despues": y[k]}
                                for k in sorted(set(x) & set(y)) if _sin_version(x[k]) != _sin_version(y[k])],
            }

        return {"a": a, "b": b, "entidades": diff(va.entidades, vb.entidades),
                "hechos": diff(va.hechos, vb.hechos), "leyes": diff(va.leyes, vb.leyes),
                "conteos": {"a": va.conteos(), "b": vb.conteos()}}

    # ── ramas ───────────────────────────────────────────────────────────────
    def crear_rama(self, nombre: str, desde: str = "actual") -> Canon:
        nombre = _slug(nombre).replace("-", "_")
        destino = ruta_canon(self.mundo_id, nombre, self.data_dir)
        if destino.exists():
            raise ErrorSnapshot(f"Ya existe la rama '{nombre}'.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        if desde == "actual":
            destino.write_bytes(_bytes_de_canon(self.canon()))
        else:
            destino.write_bytes(self._leer_canon(desde))
        return Canon(destino)

    # ── exportar / importar ────────────────────────────────────────────────
    def exportar(self, snapshot_id: str, ruta: Path) -> Path:
        ruta = Path(ruta)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._ruta(snapshot_id), ruta)
        return ruta

    def importar(self, ruta: Path) -> dict[str, Any]:
        contenido = Path(ruta).read_bytes()
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as z:
                m = json.loads(z.read("manifest.json"))
                datos = z.read("canon.sqlite")
        except (zipfile.BadZipFile, KeyError) as e:
            raise ErrorSnapshot(f"'{Path(ruta).name}' no es un archivo .walker válido.") from e
        if m.get("formato") != FORMATO:
            raise ErrorSnapshot(f"Formato no soportado: {m.get('formato')}")
        if _sha256(datos) != m["sha256_canon"]:
            raise ErrorSnapshot("El archivo fue manipulado: el sha256 del canon no coincide con el manifiesto.")
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / f"{m['snapshot_id']}.walker").write_bytes(contenido)
        return m


def _sin_version(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if k != "version"}
