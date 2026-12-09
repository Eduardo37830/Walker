"""Canon: lectura en memoria (`VistaCanon`), aplicación de cambios y simulación.

- `VistaCanon.desde_conn(conn)`: carga el canon a estructuras de Python (los mundos caben en memoria).
- `aplicar_cambios(conn, cambios, ...)`: la ÚNICA función que escribe en el canon. En modo simulación
  aísla cada cambio con un SAVEPOINT y reporta los que fallan sin detenerse; en modo real es todo o nada.
- `simular(canon, cambios)`: aplica sobre una copia en memoria y devuelve el estado resultante.
  Los validadores (ontología, leyes, tiempo, conflictos) revisan ese estado, no la propuesta suelta.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from walker.schemas import Cambio, Evento, Hallazgo, Mundo
from walker.store.db import Canon, ruta_canon
from walker.tools.ontologia import Ontologia

CAMPOS_ENTIDAD = ("nombre", "resumen", "atributos", "nace_en", "muere_en", "tipo")
CAMPOS_EVENTO = ("anio_inicio", "anio_fin", "lugar_id", "escala", "acciones")
CAMPOS_HECHO = ("objeto_id", "valor", "valido_desde", "valido_hasta", "fuente", "certeza")


class ErrorAplicar(RuntimeError):
    def __init__(self, hallazgos: list[Hallazgo]):
        super().__init__("; ".join(h.descripcion for h in hallazgos))
        self.hallazgos = hallazgos


# ─────────────────────────────────────────────────────────────────────────────
# Vista en memoria
# ─────────────────────────────────────────────────────────────────────────────


def _fila(r: sqlite3.Row) -> dict[str, Any]:
    return {k: r[k] for k in r.keys()}


@dataclass
class VistaCanon:
    mundo: dict[str, Any]
    onto: Ontologia
    entidades: dict[str, dict[str, Any]] = field(default_factory=dict)  # sin retiradas
    hechos: dict[str, dict[str, Any]] = field(default_factory=dict)  # sin retirados
    eventos: dict[str, dict[str, Any]] = field(default_factory=dict)  # entidad_id → datos de evento
    leyes: dict[str, dict[str, Any]] = field(default_factory=dict)
    calendario: dict[str, Any] | None = None
    retiradas: set[str] = field(default_factory=set)

    @classmethod
    def desde_conn(cls, conn: sqlite3.Connection) -> VistaCanon:
        fila_mundo = conn.execute("SELECT * FROM mundo LIMIT 1").fetchone()
        mundo = _fila(fila_mundo) if fila_mundo else {"id": "?", "nombre": "?", "generos": "[]"}
        mundo["generos"] = json.loads(mundo.get("generos") or "[]")
        vista = cls(mundo=mundo, onto=Ontologia.desde_conn(conn))
        for r in conn.execute("SELECT * FROM entidad"):
            e = _fila(r)
            e["atributos"] = json.loads(e["atributos"] or "{}")
            if e["estado"] == "retirado":
                vista.retiradas.add(e["id"])
            else:
                vista.entidades[e["id"]] = e
        for r in conn.execute("SELECT * FROM hecho WHERE estado != 'retirado'"):
            vista.hechos[r["id"]] = _fila(r)
        for r in conn.execute("SELECT * FROM evento"):
            ev = _fila(r)
            ev["acciones"] = json.loads(ev["acciones"] or "[]")
            ev["participantes"] = []
            ev["causas"] = []
            vista.eventos[ev["entidad_id"]] = ev
        for r in conn.execute("SELECT * FROM evento_participante"):
            if r["evento_id"] in vista.eventos:
                vista.eventos[r["evento_id"]]["participantes"].append(
                    {"entidad_id": r["entidad_id"], "rol": r["rol"]}
                )
        for r in conn.execute("SELECT * FROM causalidad"):
            if r["efecto_id"] in vista.eventos:
                vista.eventos[r["efecto_id"]]["causas"].append(r["causa_id"])
        for r in conn.execute("SELECT * FROM ley"):
            ley = _fila(r)
            ley["expresion"] = json.loads(ley["expresion"])
            ley["alcance"] = json.loads(ley["alcance"]) if ley["alcance"] else None
            vista.leyes[ley["id"]] = ley
        if mundo.get("calendario_id"):
            cal = conn.execute("SELECT * FROM calendario WHERE id = ?", (mundo["calendario_id"],)).fetchone()
            if cal:
                vista.calendario = {"id": cal["id"], "nombre": cal["nombre"], **json.loads(cal["definicion"])}
        return vista

    @classmethod
    def desde_canon(cls, canon: Canon) -> VistaCanon:
        with canon.lectura() as conn:
            return cls.desde_conn(conn)

    # ── consultas básicas ──────────────────────────────────────────────────
    def tipo_de(self, eid: str) -> str | None:
        e = self.entidades.get(eid)
        return e["tipo"] if e else None

    def existe(self, eid: str) -> bool:
        return eid in self.entidades

    def nombre(self, eid: str) -> str:
        e = self.entidades.get(eid)
        return e["nombre"] if e else eid

    def hechos_de(self, eid: str, predicado: str | None = None) -> list[dict[str, Any]]:
        """Hechos donde `eid` es sujeto u objeto."""
        return [
            h for h in self.hechos.values()
            if (h["sujeto_id"] == eid or h["objeto_id"] == eid) and (predicado is None or h["predicado"] == predicado)
        ]

    def participaciones(self, eid: str) -> list[dict[str, Any]]:
        """Eventos en los que participa `eid` (como participante o actor de una acción)."""
        salida = []
        for ev in self.eventos.values():
            roles = [p["rol"] for p in ev["participantes"] if p["entidad_id"] == eid]
            roles += ["actor" for a in ev["acciones"] if a.get("actor") == eid and "actor" not in roles]
            if roles:
                salida.append({"evento_id": ev["entidad_id"], "anio": ev["anio_inicio"], "roles": roles})
        return sorted(salida, key=lambda x: x["anio"])

    def conteos(self) -> dict[str, int]:
        return {"entidades": len(self.entidades), "hechos": len(self.hechos),
                "eventos": len(self.eventos), "leyes": len(self.leyes)}


# ─────────────────────────────────────────────────────────────────────────────
# Aplicación de cambios
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class Efecto:
    """Lo que un cambio hizo (o haría) en el canon: base de la hoja de cambios y del registro."""

    operacion: str
    tipo_objeto: str
    objetivo: str
    antes: dict[str, Any] | None
    despues: dict[str, Any] | None
    motivo: str = ""
    propuesto_por: str = ""


@dataclass
class ResultadoAplicar:
    efectos: list[Efecto] = field(default_factory=list)
    errores: list[Hallazgo] = field(default_factory=list)

    @property
    def ids_tocados(self) -> list[str]:
        ids: list[str] = []
        for e in self.efectos:
            for x in (e.objetivo, *(_ids_relacionados(e.despues) + _ids_relacionados(e.antes))):
                if x and x not in ids:
                    ids.append(x)
        return ids


def _ids_relacionados(d: dict[str, Any] | None) -> list[str]:
    if not d:
        return []
    ids = [d.get(k) for k in ("sujeto_id", "objeto_id", "lugar_id", "sistema_id")]
    ids += [p.get("entidad_id") for p in d.get("participantes", []) or []]
    return [x for x in ids if isinstance(x, str)]


def _leer_entidad(conn: sqlite3.Connection, eid: str) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM entidad WHERE id = ?", (eid,)).fetchone()
    if not r:
        return None
    e = _fila(r)
    e["atributos"] = json.loads(e["atributos"] or "{}")
    ev = conn.execute("SELECT * FROM evento WHERE entidad_id = ?", (eid,)).fetchone()
    if ev:
        e.update({k: ev[k] for k in ("anio_inicio", "anio_fin", "lugar_id", "escala")})
        e["acciones"] = json.loads(ev["acciones"] or "[]")
        e["participantes"] = [
            {"entidad_id": p["entidad_id"], "rol": p["rol"]}
            for p in conn.execute("SELECT * FROM evento_participante WHERE evento_id = ?", (eid,))
        ]
        e["causas"] = [c["causa_id"] for c in conn.execute("SELECT * FROM causalidad WHERE efecto_id = ?", (eid,))]
    return e


def _leer(conn: sqlite3.Connection, tabla: str, oid: str) -> dict[str, Any] | None:
    r = conn.execute(f"SELECT * FROM {tabla} WHERE id = ?", (oid,)).fetchone()  # noqa: S608 — tabla fija
    return _fila(r) if r else None


def siguiente_id_hecho(conn: sqlite3.Connection) -> str:
    maximo = 0
    for (hid,) in conn.execute("SELECT id FROM hecho WHERE id LIKE 'H-%'"):
        m = re.match(r"H-(\d+)$", hid)
        if m:
            maximo = max(maximo, int(m.group(1)))
    return f"H-{maximo + 1:04d}"


def _aplicar_uno(conn: sqlite3.Connection, c: Cambio) -> Efecto:
    d = dict(c.datos)
    op, obj = c.operacion, c.tipo_objeto

    if op == "crear" and obj == "entidad":
        conn.execute(
            "INSERT INTO entidad (id, tipo, nombre, resumen, atributos, nace_en, muere_en, creado_por)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (d["id"], d["tipo"], d["nombre"], d.get("resumen", ""),
             json.dumps(d.get("atributos") or {}, ensure_ascii=False), d.get("nace_en"), d.get("muere_en"),
             c.propuesto_por),
        )
        return Efecto(op, obj, d["id"], None, _leer_entidad(conn, d["id"]))

    if op == "crear" and obj == "evento":
        ev = Evento.model_validate(d)
        conn.execute(
            "INSERT INTO entidad (id, tipo, nombre, resumen, atributos, nace_en, muere_en, creado_por)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (ev.id, ev.tipo, ev.nombre, ev.resumen, json.dumps(ev.atributos, ensure_ascii=False),
             ev.anio_inicio, ev.anio_fin if ev.anio_fin is not None else ev.anio_inicio, c.propuesto_por),
        )
        conn.execute(
            "INSERT INTO evento (entidad_id, anio_inicio, anio_fin, lugar_id, escala, acciones) VALUES (?,?,?,?,?,?)",
            (ev.id, ev.anio_inicio, ev.anio_fin, ev.lugar_id, ev.escala,
             json.dumps([a.model_dump() for a in ev.acciones], ensure_ascii=False)),
        )
        for p in ev.participantes:
            conn.execute("INSERT OR IGNORE INTO evento_participante (evento_id, entidad_id, rol) VALUES (?,?,?)",
                         (ev.id, p.entidad_id, p.rol))
        for causa in ev.causas:
            conn.execute("INSERT OR IGNORE INTO causalidad (causa_id, efecto_id) VALUES (?,?)", (causa, ev.id))
        return Efecto(op, obj, ev.id, None, _leer_entidad(conn, ev.id))

    if op == "crear" and obj == "hecho":
        hid = d.get("id") or siguiente_id_hecho(conn)
        conn.execute(
            "INSERT INTO hecho (id, sujeto_id, predicado, objeto_id, valor, valido_desde, valido_hasta, fuente,"
            " certeza) VALUES (?,?,?,?,?,?,?,?,?)",
            (hid, d["sujeto_id"], d["predicado"], d.get("objeto_id"),
             None if d.get("valor") is None else str(d["valor"]), d.get("valido_desde"), d.get("valido_hasta"),
             d.get("fuente"), d.get("certeza") or "canon"),
        )
        return Efecto(op, obj, hid, None, _leer(conn, "hecho", hid))

    if op == "crear" and obj == "ley":
        conn.execute(
            "INSERT INTO ley (id, sistema_id, dominio, tipo, descripcion, expresion, alcance) VALUES (?,?,?,?,?,?,?)",
            (d["id"], d.get("sistema_id"), d["dominio"], d.get("tipo") or "limite", d["descripcion"],
             json.dumps(d["expresion"], ensure_ascii=False),
             json.dumps(d["alcance"], ensure_ascii=False) if d.get("alcance") else None),
        )
        return Efecto(op, obj, d["id"], None, _leer(conn, "ley", d["id"]))

    if op == "crear" and obj in ("tipo_entidad", "predicado"):
        from walker.schemas import Predicado, TipoEntidad

        modelo = TipoEntidad if obj == "tipo_entidad" else Predicado
        onto = Ontologia.desde_conn(conn)
        item = modelo.model_validate({"origen": "generado", **d})
        destino = onto.tipos if obj == "tipo_entidad" else onto.predicados
        destino[item.id] = item  # type: ignore[index]
        Ontologia(onto.tipos, onto.predicados).guardar(conn)
        return Efecto(op, obj, item.id, None, item.model_dump())

    if op == "modificar" and obj in ("entidad", "evento"):
        antes = _leer_entidad(conn, d["id"])
        if antes is None:
            raise KeyError(f"no existe la entidad '{d['id']}'")
        sets = {k: d[k] for k in CAMPOS_ENTIDAD if k in d}
        if "atributos" in sets:
            sets["atributos"] = json.dumps({**antes["atributos"], **(sets["atributos"] or {})}, ensure_ascii=False)
        if sets:
            asignaciones = ", ".join(f"{k} = ?" for k in sets)
            conn.execute(f"UPDATE entidad SET {asignaciones}, version = version + 1 WHERE id = ?",  # noqa: S608
                         (*sets.values(), d["id"]))
        sets_ev = {k: d[k] for k in CAMPOS_EVENTO if k in d}
        if sets_ev and "anio_inicio" in antes:
            if "acciones" in sets_ev:
                sets_ev["acciones"] = json.dumps(sets_ev["acciones"], ensure_ascii=False)
            asignaciones = ", ".join(f"{k} = ?" for k in sets_ev)
            conn.execute(f"UPDATE evento SET {asignaciones} WHERE entidad_id = ?",  # noqa: S608
                         (*sets_ev.values(), d["id"]))
        return Efecto(op, obj, d["id"], antes, _leer_entidad(conn, d["id"]))

    if op == "modificar" and obj == "hecho":
        antes = _leer(conn, "hecho", d["id"])
        if antes is None:
            raise KeyError(f"no existe el hecho '{d['id']}'")
        sets = {k: d[k] for k in CAMPOS_HECHO if k in d}
        if sets:
            asignaciones = ", ".join(f"{k} = ?" for k in sets)
            conn.execute(f"UPDATE hecho SET {asignaciones} WHERE id = ?", (*sets.values(), d["id"]))  # noqa: S608
        return Efecto(op, obj, d["id"], antes, _leer(conn, "hecho", d["id"]))

    if op == "invalidar" and obj in ("entidad", "evento"):
        antes = _leer_entidad(conn, d["id"])
        if antes is None:
            raise KeyError(f"no existe la entidad '{d['id']}'")
        conn.execute("UPDATE entidad SET estado = 'retirado', version = version + 1 WHERE id = ?", (d["id"],))
        return Efecto(op, obj, d["id"], antes, _leer_entidad(conn, d["id"]))

    if op == "invalidar" and obj == "hecho":
        antes = _leer(conn, "hecho", d["id"])
        if antes is None:
            raise KeyError(f"no existe el hecho '{d['id']}'")
        if d.get("valido_hasta") is not None:
            conn.execute("UPDATE hecho SET valido_hasta = ? WHERE id = ?", (d["valido_hasta"], d["id"]))
        else:
            conn.execute("UPDATE hecho SET estado = 'retirado' WHERE id = ?", (d["id"],))
        return Efecto(op, obj, d["id"], antes, _leer(conn, "hecho", d["id"]))

    if op == "invalidar" and obj == "ley":
        antes = _leer(conn, "ley", d["id"])
        if antes is None:
            raise KeyError(f"no existe la ley '{d['id']}'")
        conn.execute("DELETE FROM ley WHERE id = ?", (d["id"],))
        return Efecto(op, obj, d["id"], antes, None)

    raise ValueError(f"operación no soportada: {op} {obj}")


def _hallazgo_de_error(c: Cambio, e: Exception, conn: sqlite3.Connection | None = None) -> Hallazgo:
    objetivo = str(c.datos.get("id") or c.datos.get("sujeto_id") or "?")
    texto = str(e)
    if isinstance(e, sqlite3.IntegrityError):
        if "FOREIGN KEY" in texto:
            refs = [str(v) for k, v in c.datos.items() if k.endswith("_id") and v] + [
                p.get("entidad_id") for p in c.datos.get("participantes", []) or [] if isinstance(p, dict)
            ] + [x for x in c.datos.get("causas", []) or [] if isinstance(x, str)]
            if conn is not None:  # solo los que faltan de verdad
                refs = [r for r in dict.fromkeys(refs)
                        if not conn.execute("SELECT 1 FROM entidad WHERE id = ?", (r,)).fetchone()]
            return Hallazgo(severidad="error", tipo="referencia_rota", afecta=[objetivo, *refs],
                            descripcion=f"{c.operacion} {c.tipo_objeto} '{objetivo}' menciona ids que no existen "
                                        f"en el canon ni en la propuesta ({', '.join(refs) or 'tipo'}).")
        if "UNIQUE" in texto or "PRIMARY KEY" in texto:
            return Hallazgo(severidad="error", tipo="duplicado", afecta=[objetivo],
                            descripcion=f"Ya existe un {c.tipo_objeto} con id '{objetivo}'.")
    if isinstance(e, KeyError):
        return Hallazgo(severidad="error", tipo="referencia_rota", afecta=[objetivo],
                        descripcion=f"{c.operacion} {c.tipo_objeto}: {e.args[0]}.")
    return Hallazgo(severidad="error", tipo="ontologia", afecta=[objetivo],
                    descripcion=f"No se pudo {c.operacion} {c.tipo_objeto} '{objetivo}': {texto}")


def _ordenar(cambios: list[Cambio]) -> list[Cambio]:
    """Ontología → entidades → eventos → hechos/leyes → modificaciones → invalidaciones (respeta FKs)."""
    prioridad = {("crear", "tipo_entidad"): 0, ("crear", "predicado"): 1, ("crear", "entidad"): 2,
                 ("crear", "evento"): 3, ("crear", "ley"): 4, ("crear", "hecho"): 5}
    return sorted(cambios, key=lambda c: prioridad.get((c.operacion, c.tipo_objeto), 6))


def aplicar_cambios(
    conn: sqlite3.Connection,
    cambios: list[Cambio],
    *,
    rama: str = "canon",
    aprobado_por: str | None = None,
    snapshot_previo: str | None = None,
    simulacion: bool = False,
) -> ResultadoAplicar:
    """Aplica `cambios` sobre `conn` (que debe estar en una transacción abierta por el llamador).

    - simulacion=False: el primer error lanza `ErrorAplicar` (el llamador hace rollback de todo).
    - simulacion=True: cada cambio va en un SAVEPOINT; los que fallan se reportan y se omiten.
    """
    res = ResultadoAplicar()
    for i, c in enumerate(_ordenar(cambios)):
        conn.execute(f"SAVEPOINT c{i}")
        try:
            ef = _aplicar_uno(conn, c)
            ef.motivo, ef.propuesto_por = c.motivo, c.propuesto_por
            if not simulacion:
                conn.execute(
                    "INSERT INTO registro (rama, operacion, objetivo, antes, despues, motivo, propuesto_por,"
                    " aprobado_por, snapshot_previo) VALUES (?,?,?,?,?,?,?,?,?)",
                    (rama, f"{c.operacion}:{c.tipo_objeto}", ef.objetivo,
                     json.dumps(ef.antes, ensure_ascii=False) if ef.antes else None,
                     json.dumps(ef.despues, ensure_ascii=False) if ef.despues else None,
                     c.motivo, c.propuesto_por, aprobado_por, snapshot_previo),
                )
            conn.execute(f"RELEASE c{i}")
            res.efectos.append(ef)
        except (sqlite3.Error, KeyError, ValueError) as e:
            conn.execute(f"ROLLBACK TO c{i}")
            conn.execute(f"RELEASE c{i}")
            res.errores.append(_hallazgo_de_error(c, e, conn))
            if not simulacion:
                raise ErrorAplicar(res.errores) from e
    return res


@dataclass
class Simulacion:
    vista: VistaCanon
    efectos: list[Efecto]
    errores: list[Hallazgo]

    @property
    def ids_tocados(self) -> list[str]:
        return ResultadoAplicar(self.efectos, self.errores).ids_tocados


def simular(canon: Canon, cambios: list[Cambio]) -> Simulacion:
    """Aplica `cambios` sobre una copia en memoria; el archivo del canon no se toca."""
    conn = canon.copia_en_memoria()
    try:
        conn.execute("BEGIN")
        res = aplicar_cambios(conn, cambios, simulacion=True)
        vista = VistaCanon.desde_conn(conn)
        conn.rollback()
    finally:
        conn.close()
    return Simulacion(vista, res.efectos, res.errores)


# ─────────────────────────────────────────────────────────────────────────────
# Creación de mundos y semillas
# ─────────────────────────────────────────────────────────────────────────────


def crear_mundo(
    mundo: Mundo,
    *,
    ontologia: Ontologia | None = None,
    calendario: dict[str, Any] | None = None,
    ruta: Path | None = None,
    data_dir: Path | None = None,
) -> Canon:
    """Crea `canon.sqlite` con el registro del mundo, su ontología y (opcional) su calendario."""
    ruta = ruta or ruta_canon(mundo.id, data_dir=data_dir)
    canon = Canon.crear(ruta)
    onto = ontologia or Ontologia.desde_paquetes(mundo.generos)
    with canon.escritura() as conn:
        cal_id = None
        if calendario:
            cal_id = calendario.get("id", f"cal_{mundo.id}")
            definicion = {k: v for k, v in calendario.items() if k not in ("id", "nombre")}
            conn.execute("INSERT INTO calendario (id, nombre, definicion) VALUES (?,?,?)",
                         (cal_id, calendario.get("nombre", "Calendario"), json.dumps(definicion, ensure_ascii=False)))
        conn.execute(
            "INSERT INTO mundo (id, nombre, premisa, calendario_id, generos, tono, escala) VALUES (?,?,?,?,?,?,?)",
            (mundo.id, mundo.nombre, mundo.premisa, cal_id, json.dumps(mundo.generos), mundo.tono, mundo.escala),
        )
        onto.guardar(conn)
    return canon


def cambios_de_semilla(semilla: dict[str, Any]) -> list[Cambio]:
    """Convierte un JSON de semilla (`entidades`, `eventos`, `hechos`, `leyes`) en cambios."""
    cambios: list[Cambio] = []
    for clave, objeto in (("entidades", "entidad"), ("eventos", "evento"), ("leyes", "ley"), ("hechos", "hecho")):
        for d in semilla.get(clave, []):
            cambios.append(Cambio(operacion="crear", tipo_objeto=objeto, datos=d,
                                  motivo="semilla", propuesto_por="semilla"))
    return cambios


def cargar_semilla(ruta_json: Path, *, ruta: Path | None = None, data_dir: Path | None = None) -> Canon:
    """Crea un mundo completo desde un JSON de semilla (datos de confianza: no pasa por el grafo)."""
    semilla = json.loads(Path(ruta_json).read_text(encoding="utf-8"))
    mundo = Mundo(**semilla["mundo"])
    canon = crear_mundo(mundo, calendario=semilla.get("calendario"), ruta=ruta, data_dir=data_dir)
    with canon.escritura() as conn:
        aplicar_cambios(conn, cambios_de_semilla(semilla), aprobado_por="semilla")
    return canon
