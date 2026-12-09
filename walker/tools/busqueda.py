"""Búsqueda en el canon (WALKER.md §12): léxica (nombres inventados) + vectorial (LanceDB), fusionadas.

- `tarjeta(vista, id, anio)`: texto citable de una entidad o evento (lo que ve el LLM).
- `buscar(vista, texto, k)`: ids relevantes. Si el índice vectorial no existe o el modelo de
  embeddings no responde, cae a búsqueda léxica sin fallar.
- `anio_de_pregunta(vista, texto)`: año explícito ("312 TC", "año 340") o el de un evento mencionado
  ("cuando cayó la Primera Luna" → 330).
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from typing import Any

from walker.tools.canon import VistaCanon
from walker.tools.tiempo import Calendario, ErrorFecha, calendario_de, vigente

log = logging.getLogger(__name__)

PALABRAS_VACIAS = {
    "el", "la", "los", "las", "de", "del", "y", "o", "en", "a", "que", "quien", "quienes", "un", "una", "por",
    "con", "para", "su", "sus", "es", "fue", "cuando", "como", "al", "se", "lo", "le", "mas", "anio", "ano",
    "the", "of", "and",
}


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _tokens(texto: str) -> set[str]:
    return {t for t in normalizar(texto).split() if len(t) > 2 and t not in PALABRAS_VACIAS}


# ─────────────────────────────────────────────────────────────────────────────
# Tarjetas
# ─────────────────────────────────────────────────────────────────────────────


def _vigencia(h: dict[str, Any], cal: Calendario) -> str:
    d, hst = h["valido_desde"], h["valido_hasta"]
    if d is None and hst is None:
        return ""
    return f" ({cal.a_calendario(d) if d is not None else '…'}–{cal.a_calendario(hst) if hst is not None else '…'})"


def linea_hecho(vista: VistaCanon, h: dict[str, Any], cal: Calendario | None = None) -> str:
    cal = cal or calendario_de(vista)
    objeto = vista.nombre(h["objeto_id"]) if h["objeto_id"] else h["valor"]
    certeza = "" if h["certeza"] == "canon" else f" [{h['certeza']}]"
    return f"[H:{h['id']}] {vista.nombre(h['sujeto_id'])} {h['predicado']} {objeto}{_vigencia(h, cal)}{certeza}"


def tarjeta(vista: VistaCanon, eid: str, anio: int | None = None, max_hechos: int = 12) -> str:
    e = vista.entidades.get(eid)
    if e is None:
        return f"[E:{eid}] (no existe en el canon)"
    cal = calendario_de(vista)
    partes = [f"[E:{eid}] {e['nombre']} ({e['tipo']}): {e['resumen']}"]
    if e.get("nace_en") is not None or e.get("muere_en") is not None:
        partes.append(f"  Existe: {cal.a_calendario(e.get('nace_en'))} → {cal.a_calendario(e.get('muere_en'))}")
    if e["atributos"]:
        attrs = ", ".join(f"{k}: {v}" for k, v in list(e["atributos"].items())[:6])
        partes.append(f"  Atributos: {attrs}")
    ev = vista.eventos.get(eid)
    if ev:
        lugar = f" en {vista.nombre(ev['lugar_id'])}" if ev["lugar_id"] else ""
        partes.append(f"  Evento {ev['escala']} en {cal.a_calendario(ev['anio_inicio'])}{lugar}.")
        if ev["participantes"]:
            partes.append("  Participantes: " + ", ".join(
                f"{vista.nombre(p['entidad_id'])} [E:{p['entidad_id']}] ({p['rol']})" for p in ev["participantes"]))
        if ev["causas"]:
            partes.append("  Causas: " + ", ".join(f"{vista.nombre(c)} [E:{c}]" for c in ev["causas"]))
        for a in ev["acciones"]:
            partes.append(f"  Acción: {vista.nombre(a.get('actor') or '')} {', '.join(a.get('verbos', []))}"
                          + (f" usando {a['sistema']}" if a.get("sistema") else "")
                          + (f" (costo: {', '.join(a['costo'])})" if a.get("costo") else ""))
    hechos = vista.hechos_de(eid)
    if anio is not None:
        hechos = [h for h in hechos if vigente(h, anio)]
    for h in sorted(hechos, key=lambda h: (h["valido_desde"] or -10**9, h["id"]))[:max_hechos]:
        partes.append("  " + linea_hecho(vista, h, cal))
    for p in vista.participaciones(eid)[:6]:
        partes.append(f"  Participa en {vista.nombre(p['evento_id'])} [E:{p['evento_id']}] "
                      f"({cal.a_calendario(p['anio'])}, {', '.join(p['roles'])})")
    leyes = [l_ for l_ in vista.leyes.values() if l_.get("sistema_id") == eid]
    for l_ in leyes:
        partes.append(f"  [L:{l_['id']}] {l_['descripcion']}")
    return "\n".join(partes)


# ─────────────────────────────────────────────────────────────────────────────
# Búsqueda
# ─────────────────────────────────────────────────────────────────────────────


def buscar_lexico(vista: VistaCanon, texto: str, k: int = 8) -> list[tuple[str, float]]:
    consulta = normalizar(texto)
    tokens = _tokens(texto)
    puntajes: dict[str, float] = {}
    for e in vista.entidades.values():
        nombre = normalizar(e["nombre"])
        s = 0.0
        if nombre and nombre in consulta:
            s += 10 + len(nombre.split())  # nombre completo mencionado
        elif e["id"].replace("_", " ") in consulta:
            s += 9
        tn = _tokens(e["nombre"])
        s += 3 * len(tn & tokens)
        s += 0.5 * len(_tokens(e["resumen"]) & tokens)
        if s > 0:
            puntajes[e["id"]] = s
    return sorted(puntajes.items(), key=lambda x: -x[1])[:k]


def dir_indice(vista: VistaCanon, data_dir: Path) -> Path:
    return Path(data_dir) / "worlds" / vista.mundo["id"] / "lancedb"


def buscar(vista: VistaCanon, texto: str, k: int = 8, *, data_dir: Path | None = None,
           embeber=None) -> list[str]:
    """Fusión por rango recíproco de léxico + vector. `embeber(textos)->vectores` es opcional."""
    lex = [eid for eid, _ in buscar_lexico(vista, texto, k * 2)]
    vec: list[str] = []
    if data_dir is not None and embeber is not None:
        try:
            vec = _buscar_vector(dir_indice(vista, data_dir), embeber([texto])[0], k * 2)
            vec = [v for v in vec if v in vista.entidades]
        except Exception as e:  # noqa: BLE001 — sin índice o sin embeddings: solo léxico
            log.info("búsqueda vectorial no disponible: %s", e)
    puntaje: dict[str, float] = {}
    for lista, peso in ((lex, 1.2), (vec, 1.0)):
        for rango, eid in enumerate(lista):
            puntaje[eid] = puntaje.get(eid, 0) + peso / (60 + rango)
    return [eid for eid, _ in sorted(puntaje.items(), key=lambda x: -x[1])[:k]]


def _buscar_vector(ruta: Path, vector: list[float], k: int) -> list[str]:
    import lancedb

    if not ruta.exists():
        return []
    db = lancedb.connect(str(ruta))
    if not db.table_exists(["tarjetas"]):
        return []
    filas = db.open_table("tarjetas").search(vector).limit(k).select(["id"]).to_list()
    return [f["id"] for f in filas]


def reindexar(vista: VistaCanon, data_dir: Path, embeber, ids: list[str] | None = None) -> int:
    """Reescribe las tarjetas de `ids` (o de todo el mundo) en LanceDB. Devuelve cuántas indexó."""
    import lancedb

    objetivo = [i for i in (ids if ids is not None else list(vista.entidades)) if i in vista.entidades]
    borrar = [i for i in (ids or []) if i not in vista.entidades]
    ruta = dir_indice(vista, data_dir)
    ruta.mkdir(parents=True, exist_ok=True)
    db = lancedb.connect(str(ruta))
    textos = [tarjeta(vista, i) for i in objetivo]
    vectores = embeber(textos) if textos else []
    filas = [{"id": i, "tipo": vista.entidades[i]["tipo"], "texto": t, "vector": v}
             for i, t, v in zip(objetivo, textos, vectores, strict=True)]
    if not db.table_exists(["tarjetas"]) or ids is None:
        if filas:
            db.create_table("tarjetas", data=filas, mode="overwrite")
        return len(filas)
    tabla = db.open_table("tarjetas")
    quitar = objetivo + borrar
    if quitar:
        lista = ", ".join("'" + q.replace("'", "''") + "'" for q in quitar)
        tabla.delete(f"id IN ({lista})")
    if filas:
        tabla.add(filas)
    return len(filas)


# ─────────────────────────────────────────────────────────────────────────────
# Año de una pregunta
# ─────────────────────────────────────────────────────────────────────────────

_RE_ANIO = re.compile(r"(?:a[ñn]o\s+)?(-?\d{1,6})\s*([A-ZÁÉÍÓÚÑ]{1,4})?\b")


def anio_de_pregunta(vista: VistaCanon, texto: str) -> int | None:
    cal = calendario_de(vista)
    for m in _RE_ANIO.finditer(texto):
        numero, abrev = m.group(1), (m.group(2) or "")
        explicito = "año" in texto[max(0, m.start() - 5):m.start() + 4].lower() or abrev
        if not explicito:
            continue
        try:
            return cal.a_absoluto(f"{numero} {abrev}".strip())
        except ErrorFecha:
            return int(numero)
    # un evento mencionado por su nombre fija el año
    for eid, puntaje in buscar_lexico(vista, texto, 5):
        if eid in vista.eventos and puntaje >= 6:
            return vista.eventos[eid]["anio_inicio"]
    return None
