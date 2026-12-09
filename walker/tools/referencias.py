"""Reparación determinista de referencias en una propuesta del LLM.

Los modelos pequeños escriben a veces `e_nerea` o `E:nerea` (contaminados por las citas `[E:nerea]` del contexto),
o el nombre en lugar del id (`Archipiélago Sur`). Esta función los lleva al id real cuando hay UN candidato claro.
No inventa nada: lo que no se puede resolver queda igual y lo marcan los validadores como `referencia_rota`.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from walker.tools.busqueda import normalizar
from walker.tools.canon import VistaCanon

PREFIJO = re.compile(r"^(?:[eE]|ent|entidad)[_:]+")
PREFIJO_CITA = re.compile(r"^[HLhl]:\s*")  # `H:H-0031` → `H-0031`, `L:L-001` → `L-001`
ID_HECHO = re.compile(r"^H-\d+$")
NULOS = {"", "null", "none", "nulo", "ninguno", "n/a"}
OPCIONALES = {"objeto_id", "lugar_id", "sistema_id", "objetivo", "sistema", "destino"}


def _clave(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", normalizar(texto)).strip("_")


def _campos_ref(c: dict[str, Any]) -> list[tuple[dict | list, str | int]]:
    """(contenedor, clave) de cada referencia a entidad en los datos de un cambio."""
    d = c["datos"]
    refs: list[tuple[dict | list, str | int]] = []
    if c["operacion"] != "crear" and c["tipo_objeto"] in ("entidad", "evento"):
        refs.append((d, "id"))
    for k in ("sujeto_id", "objeto_id", "lugar_id", "sistema_id"):
        if isinstance(d.get(k), str):
            refs.append((d, k))
    for p in d.get("participantes") or []:
        if isinstance(p, dict) and isinstance(p.get("entidad_id"), str):
            refs.append((p, "entidad_id"))
    causas = d.get("causas") or []
    refs += [(causas, i) for i, x in enumerate(causas) if isinstance(x, str)]
    for a in d.get("acciones") or []:
        if isinstance(a, dict):
            refs += [(a, k) for k in ("actor", "objetivo", "sistema", "destino") if isinstance(a.get(k), str)]
    regiones = (d.get("alcance") or {}).get("regiones") or [] if isinstance(d.get("alcance"), dict) else []
    refs += [(regiones, i) for i, x in enumerate(regiones) if isinstance(x, str)]
    return refs


def resolver_ids(cambios: list[dict[str, Any]], vista: VistaCanon) -> tuple[list[dict[str, Any]], list[str]]:
    """Devuelve (cambios reparados, notas "viejo → nuevo"). No modifica la lista de entrada."""
    cambios = copy.deepcopy(cambios)
    existentes = set(vista.entidades)
    renombrar: dict[str, str] = {}

    # 1. ids nuevos con prefijo de cita: `e_hundimiento` → `hundimiento` (si no choca con nada)
    nuevos = set()
    for c in cambios:
        if c["operacion"] == "crear" and c["tipo_objeto"] in ("entidad", "evento") and c["datos"].get("id"):
            viejo = c["datos"]["id"]
            limpio = PREFIJO.sub("", viejo)
            if limpio != viejo and len(limpio) >= 2 and limpio not in existentes:
                renombrar[viejo] = limpio
                c["datos"]["id"] = limpio
            nuevos.add(c["datos"]["id"])
    conocidos = existentes | nuevos

    por_nombre: dict[str, list[str]] = {}
    for eid, e in vista.entidades.items():
        por_nombre.setdefault(_clave(e["nombre"]), []).append(eid)

    def resolver(ref: str) -> str:
        if ref in conocidos or ID_HECHO.match(ref):
            return ref
        if ref in renombrar:
            return renombrar[ref]
        for candidato in (PREFIJO.sub("", ref), _clave(ref), _clave(PREFIJO.sub("", ref))):
            if candidato in conocidos:
                return candidato
            if len(por_nombre.get(candidato, [])) == 1:
                return por_nombre[candidato][0]
        return ref

    notas: list[str] = [f"{v} → {n}" for v, n in renombrar.items()]
    leyes_usadas = set(vista.leyes)
    for c in cambios:
        d = c["datos"]
        if c["operacion"] != "crear" and c["tipo_objeto"] in ("hecho", "ley") and isinstance(d.get("id"), str):
            limpio = PREFIJO_CITA.sub("", d["id"])
            if limpio != d["id"]:
                notas.append(f"{d['id']} → {limpio}")
                d["id"] = limpio
            # el id dice qué es: `invalidar hecho L-001` es la ley L-001 (y al revés)
            if c["tipo_objeto"] == "hecho" and limpio in vista.leyes and limpio not in vista.hechos:
                c["tipo_objeto"] = "ley"
                notas.append(f"hecho {limpio} → ley {limpio}")
            elif c["tipo_objeto"] == "ley" and limpio in vista.hechos and limpio not in vista.leyes:
                c["tipo_objeto"] = "hecho"
                notas.append(f"ley {limpio} → hecho {limpio}")
        if c["operacion"] == "crear" and c["tipo_objeto"] == "ley" and isinstance(d.get("id"), str):
            if d["id"] in leyes_usadas:  # id ocupado: el siguiente libre (L-005, L-006…)
                n = 1
                while f"L-{n:03d}" in leyes_usadas:
                    n += 1
                notas.append(f"{d['id']} → L-{n:03d}")
                d["id"] = f"L-{n:03d}"
            leyes_usadas.add(d["id"])
        for contenedor, k in _campos_ref(c):
            viejo = contenedor[k]
            if k in OPCIONALES and viejo.strip().lower() in NULOS:  # "null" escrito como texto
                contenedor[k] = None
                continue
            nuevo = resolver(viejo)
            if nuevo != viejo:
                contenedor[k] = nuevo
                if f"{viejo} → {nuevo}" not in notas:
                    notas.append(f"{viejo} → {nuevo}")
    return cambios, notas
