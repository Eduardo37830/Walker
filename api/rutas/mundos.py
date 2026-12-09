"""Rutas de lectura del canon, snapshots y ramas (docs/api.md § REST)."""

from __future__ import annotations

from collections import Counter
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from api import deps
from walker.tools.auditoria import auditar
from walker.tools.busqueda import normalizar
from walker.tools.canon import VistaCanon
from walker.tools.grafo import grafo_para_ui
from walker.tools.snapshots import ErrorSnapshot
from walker.tools.tiempo import calendario_de, existe_en, linea_tiempo, vigente

router = APIRouter(prefix="/mundos", tags=["mundos"])

CAMPOS_ENTIDAD = ("id", "tipo", "nombre", "resumen", "atributos", "nace_en", "muere_en", "estado", "version")
CAMPOS_HECHO = ("id", "sujeto_id", "predicado", "objeto_id", "valor", "valido_desde", "valido_hasta", "fuente",
                "certeza")


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PedidoSnapshot(Estricto):
    nombre: str = Field(min_length=1, max_length=80)
    nota: str = ""


class PedidoRestaurar(Estricto):
    accion: Literal["aprobar"]  # restaurar reemplaza el canon: exige aprobación humana explícita


class PedidoRama(Estricto):
    nombre: str = Field(min_length=1, max_length=60)
    desde: str = "actual"


# ── helpers ─────────────────────────────────────────────────────────────────


def _entidad(e: dict[str, Any]) -> dict[str, Any]:
    return {k: e.get(k) for k in CAMPOS_ENTIDAD}


def _resumen_mundo(v: VistaCanon) -> dict[str, Any]:
    m = v.mundo
    return {"id": m["id"], "nombre": m["nombre"], "premisa": m.get("premisa"), "generos": m.get("generos") or [],
            "tono": m.get("tono"), "escala": m.get("escala"), "conteos": v.conteos()}


def _rango(v: VistaCanon) -> dict[str, int] | None:
    anios = [ev["anio_inicio"] for ev in v.eventos.values()]
    anios += [ev["anio_fin"] for ev in v.eventos.values() if ev["anio_fin"] is not None]
    for e in v.entidades.values():
        if e["tipo"] not in ("era",):
            anios += [x for x in (e.get("nace_en"), e.get("muere_en")) if x is not None]
    return {"min": min(anios), "max": max(anios)} if anios else None


def _tipos(v: VistaCanon) -> list[dict[str, Any]]:
    n = Counter(e["tipo"] for e in v.entidades.values())
    salida = []
    for t in v.onto.a_dict()["tipos"]:
        salida.append({**t, "esquema_atributos": v.onto.esquema_atributos(t["id"]), "raiz": v.onto.raiz(t["id"]),
                       "n_entidades": n.get(t["id"], 0)})
    return salida


# ── mundos ──────────────────────────────────────────────────────────────────


@router.get("")
def listar_mundos() -> list[dict[str, Any]]:
    return [_resumen_mundo(v) for v in deps.mundos()]


@router.get("/{mundo_id}")
def detalle_mundo(mundo_id: str, rama: str = "canon") -> dict[str, Any]:
    v = deps.vista(mundo_id, rama)
    return {**_resumen_mundo(v), "calendario": v.calendario, "rango": _rango(v),
            "ramas": [r for r in deps.gestor(mundo_id).ramas() if r != "canon"]}


@router.get("/{mundo_id}/ontologia")
def ontologia(mundo_id: str, rama: str = "canon") -> dict[str, Any]:
    v = deps.vista(mundo_id, rama)
    return {**v.onto.a_dict(), "tipos": _tipos(v)}


@router.get("/{mundo_id}/grafo")
def grafo(mundo_id: str, rama: str = "canon", anio: int | None = None) -> dict[str, Any]:
    return grafo_para_ui(deps.vista(mundo_id, rama), anio)


@router.get("/{mundo_id}/entidades")
def entidades(mundo_id: str, rama: str = "canon", tipo: str | None = None, q: str | None = None) -> list[dict]:
    v = deps.vista(mundo_id, rama)
    consulta = normalizar(q) if q else None
    salida = []
    for e in v.entidades.values():
        if tipo and not v.onto.es_a(e["tipo"], tipo):
            continue
        if consulta and consulta not in normalizar(f"{e['nombre']} {e['resumen']} {e['id']}"):
            continue
        salida.append(_entidad(e))
    return sorted(salida, key=lambda e: (e["tipo"], normalizar(e["nombre"])))


@router.get("/{mundo_id}/entidades/{entidad_id}")
def ficha(mundo_id: str, entidad_id: str, rama: str = "canon", anio: int | None = None) -> dict[str, Any]:
    c = deps.canon(mundo_id, rama)
    v = VistaCanon.desde_canon(c)
    e = v.entidades.get(entidad_id)
    if e is None:
        raise HTTPException(404, f"No existe la entidad '{entidad_id}'.")
    cal = calendario_de(v)
    hechos = []
    for h in sorted(v.hechos_de(entidad_id), key=lambda h: (h["predicado"], h["id"])):
        es_vigente = vigente(h, anio) if anio is not None else h.get("valido_hasta") is None
        hechos.append({**{k: h.get(k) for k in CAMPOS_HECHO}, "vigente": es_vigente,
                       "sujeto_nombre": v.nombre(h["sujeto_id"]),
                       "objeto_nombre": v.nombre(h["objeto_id"]) if h.get("objeto_id") else None})
    eventos = [{"evento_id": p["evento_id"], "nombre": v.nombre(p["evento_id"]), "anio": p["anio"],
                "fecha": cal.a_calendario(p["anio"]), "roles": p["roles"]}
               for p in v.participaciones(entidad_id) if anio is None or p["anio"] <= anio]
    with c.lectura() as conn:
        historial = [dict(r) for r in conn.execute(
            "SELECT id, ts, operacion, motivo, propuesto_por, aprobado_por, snapshot_previo FROM registro "
            "WHERE objetivo = ? ORDER BY id DESC LIMIT 50", (entidad_id,))]
    tipo = next(t for t in _tipos(v) if t["id"] == e["tipo"])
    edad = None
    if anio is not None and e.get("nace_en") is not None and anio >= e["nace_en"]:
        edad = anio - e["nace_en"]
    return {"entidad": _entidad(e), "tipo": tipo, "anio": anio,
            "fecha": cal.a_calendario(anio) if anio is not None else None,
            "existe": existe_en(e, anio) if anio is not None else True, "edad": edad,
            "hechos": hechos, "eventos": eventos, "historial": historial}


@router.get("/{mundo_id}/hechos/{hecho_id}")
def hecho(mundo_id: str, hecho_id: str, rama: str = "canon", anio: int | None = None) -> dict[str, Any]:
    """Un hecho citado como `[H:id]`, con los nombres de sus extremos."""
    v = deps.vista(mundo_id, rama)
    h = v.hechos.get(hecho_id)
    if h is None:
        raise HTTPException(404, f"No existe el hecho '{hecho_id}'.")
    return {**{k: h.get(k) for k in CAMPOS_HECHO}, "sujeto_nombre": v.nombre(h["sujeto_id"]),
            "objeto_nombre": v.nombre(h["objeto_id"]) if h.get("objeto_id") else None,
            "vigente": vigente(h, anio) if anio is not None else h.get("valido_hasta") is None}


@router.get("/{mundo_id}/linea_tiempo")
def cronologia(mundo_id: str, rama: str = "canon", desde: int | None = None, hasta: int | None = None,
               entidad_id: str | None = None, lugar_id: str | None = None) -> dict[str, Any]:
    v = deps.vista(mundo_id, rama)
    eventos = linea_tiempo(v, desde, hasta, entidad_id=entidad_id, lugar_id=lugar_id)
    densidad = Counter(ev["anio_inicio"] for ev in eventos)
    return {"eras": (v.calendario or {}).get("eras", []), "eventos": eventos, "rango": _rango(v),
            "densidad": [{"anio": a, "n": n} for a, n in sorted(densidad.items())]}


@router.get("/{mundo_id}/leyes")
def leyes(mundo_id: str, rama: str = "canon") -> list[dict[str, Any]]:
    v = deps.vista(mundo_id, rama)
    return [{k: ley.get(k) for k in ("id", "sistema_id", "dominio", "tipo", "descripcion", "expresion", "alcance")}
            for ley in sorted(v.leyes.values(), key=lambda x: x["id"])]


@router.get("/{mundo_id}/hallazgos")
def hallazgos(mundo_id: str, rama: str = "canon") -> dict[str, Any]:
    return auditar(deps.vista(mundo_id, rama))


# ── snapshots y ramas ───────────────────────────────────────────────────────


@router.get("/{mundo_id}/snapshots")
def listar_snapshots(mundo_id: str, rama: str = "canon") -> list[dict[str, Any]]:
    return deps.gestor(mundo_id).listar(rama)


@router.post("/{mundo_id}/snapshots")
def crear_snapshot(mundo_id: str, pedido: PedidoSnapshot, rama: str = "canon") -> dict[str, Any]:
    return deps.gestor(mundo_id).crear(pedido.nombre, pedido.nota, rama=rama)


@router.get("/{mundo_id}/snapshots/comparar")
def comparar(mundo_id: str, a: str, b: str = "actual", rama: str = "canon") -> dict[str, Any]:
    try:
        return deps.gestor(mundo_id).comparar(a, b, rama)
    except ErrorSnapshot as e:
        raise HTTPException(404, str(e)) from e


@router.post("/{mundo_id}/snapshots/{snapshot_id}/restaurar")
def restaurar(mundo_id: str, snapshot_id: str, pedido: PedidoRestaurar, rama: str = "canon") -> dict[str, Any]:
    try:
        respaldo = deps.gestor(mundo_id).restaurar(snapshot_id, rama)
    except ErrorSnapshot as e:
        raise HTTPException(404, str(e)) from e
    return {"restaurado": snapshot_id, "respaldo": respaldo}


@router.get("/{mundo_id}/ramas")
def ramas(mundo_id: str) -> list[str]:
    return deps.gestor(mundo_id).ramas()


@router.post("/{mundo_id}/ramas")
def crear_rama(mundo_id: str, pedido: PedidoRama) -> dict[str, str]:
    try:
        canon = deps.gestor(mundo_id).crear_rama(pedido.nombre, pedido.desde)
    except ErrorSnapshot as e:
        raise HTTPException(409, str(e)) from e
    return {"rama": canon.ruta.parent.name}

