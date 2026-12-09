"""Ontología dinámica por mundo (WALKER.md §8.4).

El código no conoce géneros: conoce *tipos* (con herencia y JSON Schema de atributos), *predicados*
(con tipos permitidos y cardinalidad) y *dominios de ley*. Todo sale de `generos/*.yaml` o de las
tablas `tipo_entidad` / `predicado` del canon.
"""

from __future__ import annotations

import copy
import json
import sqlite3
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Any

import jsonschema
import yaml
from pydantic import ValidationError

from walker.config import RAIZ
from walker.schemas import ID_ENTIDAD, MODELO_CREAR, Cambio, Hallazgo, Predicado, TipoEntidad

DIR_GENEROS = RAIZ / "generos"
TipoDe = Callable[[str], str | None]


class ErrorOntologia(ValueError):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Paquetes de género
# ─────────────────────────────────────────────────────────────────────────────


@lru_cache
def cargar_paquete(paquete_id: str, directorio: Path = DIR_GENEROS) -> dict[str, Any]:
    ruta = directorio / f"{paquete_id}.yaml"
    if not ruta.exists():
        raise ErrorOntologia(f"No existe el paquete de género '{paquete_id}' ({ruta.name}).")
    return yaml.safe_load(ruta.read_text(encoding="utf-8"))


def listar_paquetes(directorio: Path = DIR_GENEROS) -> list[dict[str, Any]]:
    salida = []
    for ruta in sorted(directorio.glob("*.yaml")):
        p = cargar_paquete(ruta.stem, directorio)
        salida.append({
            "id": p["id"],
            "descripcion": p.get("descripcion", ""),
            "tipos": [t["id"] for t in p.get("tipos", [])],
            "dominios_ley": p.get("dominios_ley", []),
            "sugerencias_genesis": p.get("sugerencias_genesis", []),
        })
    return salida


def _fusionar_esquemas(base: dict, extra: dict) -> dict:
    """Une dos JSON Schema de objeto: propiedades y `required` de ambos (gana `extra`)."""
    if not base:
        return copy.deepcopy(extra)
    if not extra:
        return copy.deepcopy(base)
    salida = copy.deepcopy(base)
    salida.setdefault("type", "object")
    salida.setdefault("properties", {}).update(copy.deepcopy(extra.get("properties", {})))
    req = list(dict.fromkeys([*base.get("required", []), *extra.get("required", [])]))
    if req:
        salida["required"] = req
    return salida


# ─────────────────────────────────────────────────────────────────────────────
# Ontología
# ─────────────────────────────────────────────────────────────────────────────


class Ontologia:
    def __init__(
        self,
        tipos: dict[str, TipoEntidad],
        predicados: dict[str, Predicado],
        dominios_ley: list[str] | None = None,
    ):
        self.tipos = tipos
        self.predicados = predicados
        self.dominios_ley = dominios_ley or []
        for t in tipos.values():
            if t.padre and t.padre not in tipos:
                raise ErrorOntologia(f"El tipo '{t.id}' hereda de '{t.padre}', que no existe.")
        self._detectar_ciclos()

    # ── construcción ────────────────────────────────────────────────────────
    @classmethod
    def desde_paquetes(cls, generos: list[str], directorio: Path = DIR_GENEROS) -> Ontologia:
        tipos: dict[str, TipoEntidad] = {}
        predicados: dict[str, Predicado] = {}
        dominios: list[str] = []
        for pid in ["base", *[g for g in generos if g != "base"]]:
            p = cargar_paquete(pid, directorio)
            for t in p.get("tipos", []):
                previo = tipos.get(t["id"])
                datos = {"origen": pid, **t}
                if previo:
                    datos["esquema_atributos"] = _fusionar_esquemas(
                        previo.esquema_atributos, t.get("esquema_atributos", {})
                    )
                tipos[t["id"]] = TipoEntidad(**datos)
            for pr in p.get("predicados", []):
                predicados[pr["id"]] = Predicado(**{"origen": pid, **pr})
            dominios += [d for d in p.get("dominios_ley", []) if d not in dominios]
        return cls(tipos, predicados, dominios)

    @classmethod
    def desde_conn(cls, conn: sqlite3.Connection) -> Ontologia:
        tipos = {
            r["id"]: TipoEntidad(
                id=r["id"], padre=r["padre"], descripcion=r["descripcion"],
                esquema_atributos=json.loads(r["esquema_atributos"] or "{}"),
                temporal=bool(r["temporal"]), origen=r["origen"],
            )
            for r in conn.execute("SELECT * FROM tipo_entidad")
        }
        predicados = {
            r["id"]: Predicado(
                id=r["id"], sujeto_tipos=json.loads(r["sujeto_tipos"]),
                objeto_tipos=json.loads(r["objeto_tipos"]) if r["objeto_tipos"] else None,
                cardinalidad=r["cardinalidad"], funcional_en=r["funcional_en"],
                simetrico=bool(r["simetrico"]), inverso=r["inverso"],
                descripcion=r["descripcion"], origen=r["origen"],
            )
            for r in conn.execute("SELECT * FROM predicado")
        }
        fila = conn.execute("SELECT generos FROM mundo LIMIT 1").fetchone()
        dominios: list[str] = []
        if fila:
            for g in ["base", *json.loads(fila["generos"])]:
                try:
                    dominios += [d for d in cargar_paquete(g).get("dominios_ley", []) if d not in dominios]
                except ErrorOntologia:
                    pass
        dominios += [
            r["dominio"] for r in conn.execute("SELECT DISTINCT dominio FROM ley") if r["dominio"] not in dominios
        ]
        return cls(tipos, predicados, dominios)

    def guardar(self, conn: sqlite3.Connection) -> None:
        """Inserta (o reemplaza) tipos y predicados. Los padres van antes que los hijos."""
        for t in self._orden_topologico():
            conn.execute(
                "INSERT OR REPLACE INTO tipo_entidad (id, padre, descripcion, esquema_atributos, temporal, origen)"
                " VALUES (?,?,?,?,?,?)",
                (t.id, t.padre, t.descripcion, json.dumps(t.esquema_atributos, ensure_ascii=False),
                 int(t.temporal), t.origen),
            )
        for p in self.predicados.values():
            conn.execute(
                "INSERT OR REPLACE INTO predicado (id, sujeto_tipos, objeto_tipos, cardinalidad, funcional_en,"
                " simetrico, inverso, descripcion, origen) VALUES (?,?,?,?,?,?,?,?,?)",
                (p.id, json.dumps(p.sujeto_tipos), json.dumps(p.objeto_tipos) if p.objeto_tipos else None,
                 p.cardinalidad, p.funcional_en, int(p.simetrico), p.inverso, p.descripcion, p.origen),
            )

    # ── herencia ────────────────────────────────────────────────────────────
    def ancestros(self, tipo: str) -> list[str]:
        """[tipo, padre, abuelo, …]. Vacío si el tipo no existe."""
        cadena: list[str] = []
        actual: str | None = tipo
        while actual and actual in self.tipos and actual not in cadena:
            cadena.append(actual)
            actual = self.tipos[actual].padre
        return cadena

    def es_a(self, tipo: str, base: str) -> bool:
        return base in self.ancestros(tipo)

    def es_alguno(self, tipo: str, bases: list[str] | None) -> bool:
        return bases is None or any(self.es_a(tipo, b) for b in bases)

    def subtipos(self, base: str) -> list[str]:
        return [t for t in self.tipos if self.es_a(t, base)]

    def raiz(self, tipo: str) -> str:
        cadena = self.ancestros(tipo)
        return cadena[-1] if cadena else tipo

    def esquema_atributos(self, tipo: str) -> dict:
        esquema: dict = {}
        for t in reversed(self.ancestros(tipo)):
            esquema = _fusionar_esquemas(esquema, self.tipos[t].esquema_atributos)
        return esquema or {"type": "object"}

    # ── validación ──────────────────────────────────────────────────────────
    def validar_entidad(self, ent: dict) -> list[Hallazgo]:
        eid = ent.get("id", "?")
        tipo = ent.get("tipo")
        if tipo not in self.tipos:
            return [Hallazgo(
                severidad="error", tipo="ontologia", afecta=[eid],
                descripcion=f"El tipo '{tipo}' no existe en la ontología de este mundo "
                            f"(tipos: {', '.join(sorted(self.tipos))}).",
            )]
        validador = jsonschema.Draft202012Validator(self.esquema_atributos(tipo))
        return [
            Hallazgo(
                severidad="error", tipo="ontologia", afecta=[eid],
                descripcion=f"Atributo inválido en '{eid}' ({tipo}): "
                            f"{'/'.join(map(str, e.absolute_path)) or 'atributos'}: {e.message}",
            )
            for e in validador.iter_errors(ent.get("atributos") or {})
        ]

    def validar_hecho(self, hecho: dict, tipo_de: TipoDe) -> list[Hallazgo]:
        pid = hecho.get("predicado")
        hid = hecho.get("id") or f"{hecho.get('sujeto_id')}—{pid}→{hecho.get('objeto_id') or hecho.get('valor')}"
        afecta = [x for x in (hecho.get("sujeto_id"), hecho.get("objeto_id")) if x]

        def error(texto: str) -> list[Hallazgo]:
            return [Hallazgo(severidad="error", tipo="ontologia", descripcion=texto, afecta=afecta,
                             regla_o_hecho=hecho.get("id"))]

        pred = self.predicados.get(pid or "")
        if pred is None:
            return error(f"El predicado '{pid}' no existe en la ontología de este mundo.")
        hallazgos: list[Hallazgo] = []
        tipo_s = tipo_de(hecho.get("sujeto_id") or "")
        if tipo_s and not self.es_alguno(tipo_s, pred.sujeto_tipos):
            hallazgos += error(f"'{pid}' no admite como sujeto a un {tipo_s} ({hid}); "
                               f"admite: {', '.join(pred.sujeto_tipos)}.")
        if pred.objeto_tipos is None:
            if hecho.get("objeto_id"):
                hallazgos += error(f"'{pid}' lleva un valor literal, no una entidad objeto ({hid}).")
        else:
            oid = hecho.get("objeto_id")
            if not oid:
                hallazgos += error(f"'{pid}' necesita una entidad objeto ({hid}).")
            else:
                tipo_o = tipo_de(oid)
                if tipo_o and not self.es_alguno(tipo_o, pred.objeto_tipos):
                    hallazgos += error(f"'{pid}' no admite como objeto a un {tipo_o} ({hid}); "
                                       f"admite: {', '.join(pred.objeto_tipos)}.")
        return hallazgos

    def validar_estructura(self, cambio: Cambio) -> list[Hallazgo]:
        """Forma de los `datos` según (operación, tipo de objeto). No mira el canon."""
        d = cambio.datos
        objetivo = str(d.get("id") or d.get("sujeto_id") or "?")

        def error(texto: str) -> list[Hallazgo]:
            return [Hallazgo(severidad="error", tipo="ontologia", descripcion=texto, afecta=[objetivo])]

        if cambio.operacion == "crear":
            try:
                MODELO_CREAR[cambio.tipo_objeto].model_validate(d)
            except ValidationError as e:
                detalle = "; ".join(f"{'/'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:4])
                return error(f"Datos inválidos para crear {cambio.tipo_objeto} '{objetivo}': {detalle}")
            if cambio.tipo_objeto == "evento" and not self.es_a(d.get("tipo", "evento"), "evento"):
                return error(f"El evento '{objetivo}' tiene tipo '{d.get('tipo')}', que no es un evento.")
            return []
        if not d.get("id"):
            return error(f"Para {cambio.operacion} un {cambio.tipo_objeto} hace falta su 'id'.")
        return []

    # ── esquema de propuesta para el LLM ───────────────────────────────────
    def esquema_propuesta(self, incluir_leyes: bool = False, incluir_ontologia: bool = False,
                          max_cambios: int | None = None) -> dict:
        """JSON Schema de `{"cambios": [...]}` con los tipos y predicados de ESTE mundo como enum.

        Los ids que se modifican o invalidan llevan su patrón (`H-0041` es un hecho, `nerea` una entidad): con
        gramática el modelo no puede mezclarlos ni inventar `H-0019_motivacion`.
        """
        tipos = sorted(self.tipos)
        tipos_evento = sorted(self.subtipos("evento")) or ["evento"]
        predicados = sorted(self.predicados)
        entero_o_nulo = {"type": ["integer", "null"]}
        texto_o_nulo = {"type": ["string", "null"]}
        id_ent = {"type": "string", "pattern": ID_ENTIDAD}
        # textos acotados: cada token cuesta en un modelo local, y el canon prefiere frases breves
        nombre = {"type": "string", "minLength": 1, "maxLength": 60}
        resumen = {"type": "string", "maxLength": 240}

        def variante(op: str, objeto: str, props: dict, requeridos: list[str]) -> dict:
            return {
                "type": "object",
                "properties": {
                    "operacion": {"const": op},
                    "tipo_objeto": {"const": objeto},
                    "motivo": {"type": "string", "maxLength": 140},
                    "datos": {"type": "object", "properties": props, "required": requeridos,
                              "additionalProperties": False},
                },
                "required": ["operacion", "tipo_objeto", "motivo", "datos"],
                "additionalProperties": False,
            }

        entidad = {
            "id": id_ent, "tipo": {"enum": tipos}, "nombre": nombre,
            "resumen": resumen, "atributos": {"type": "object"},
            "nace_en": entero_o_nulo, "muere_en": entero_o_nulo,
        }
        hecho = {
            "sujeto_id": {"type": "string"}, "predicado": {"enum": predicados},
            "objeto_id": texto_o_nulo, "valor": texto_o_nulo,
            "valido_desde": entero_o_nulo, "valido_hasta": entero_o_nulo,
            "certeza": {"enum": ["canon", "leyenda", "disputado"]},
        }
        accion = {
            "type": "object",
            "properties": {
                "actor": {"type": "string"}, "verbos": {"type": "array", "items": {"type": "string"}},
                "sistema": texto_o_nulo, "costo": {"type": "array", "items": {"type": "string"}},
                "objetivo": texto_o_nulo, "alcance_km": {"type": ["number", "null"]}, "destino": texto_o_nulo,
            },
            "required": ["actor", "verbos", "sistema", "costo", "objetivo"],
            "additionalProperties": False,
        }
        evento = {
            "id": id_ent, "tipo": {"enum": tipos_evento}, "nombre": nombre,
            "resumen": resumen, "anio_inicio": {"type": "integer"}, "anio_fin": entero_o_nulo,
            "lugar_id": texto_o_nulo, "escala": {"enum": ["local", "regional", "mundial", "cosmica"]},
            "participantes": {"type": "array", "items": {
                "type": "object", "properties": {"entidad_id": {"type": "string"}, "rol": {"type": "string"}},
                "required": ["entidad_id", "rol"], "additionalProperties": False}},
            "causas": {"type": "array", "items": {"type": "string"}},
            "acciones": {"type": "array", "items": accion},
        }
        modificar = {
            "id": id_ent, "nombre": nombre, "resumen": resumen,
            "atributos": {"type": "object"}, "nace_en": entero_o_nulo, "muere_en": entero_o_nulo,
        }
        variantes = [
            variante("crear", "entidad", entidad, list(entidad)),
            variante("crear", "hecho", hecho, ["sujeto_id", "predicado", "objeto_id", "valor",
                                               "valido_desde", "valido_hasta"]),
            variante("crear", "evento", evento, ["id", "tipo", "nombre", "resumen", "anio_inicio", "anio_fin",
                                                 "lugar_id", "escala", "participantes", "causas", "acciones"]),
            variante("modificar", "entidad", modificar, ["id"]),
            variante("invalidar", "hecho", {"id": {"type": "string", "pattern": r"^H-[0-9]+$"},
                                            "valido_hasta": entero_o_nulo}, ["id"]),
            variante("invalidar", "entidad", {"id": id_ent}, ["id"]),
        ]
        if incluir_leyes:
            ley = {
                "id": {"type": "string", "pattern": r"^L-[0-9A-Za-z_-]{1,40}$"}, "sistema_id": texto_o_nulo,
                "dominio": {"type": "string"},
                "tipo": {"enum": ["costo", "limite", "prohibicion", "fuente", "requisito", "invariante"]},
                "descripcion": {"type": "string"}, "expresion": {"type": "object"},
                "alcance": {"type": ["object", "null"]},
            }
            variantes.append(variante("crear", "ley", ley, list(ley)))
        if incluir_ontologia:
            tipo_nuevo = {
                "id": id_ent, "padre": {"enum": [*tipos, None]}, "descripcion": {"type": "string"},
                "esquema_atributos": {"type": "object"}, "temporal": {"type": "boolean"},
            }
            pred_nuevo = {
                "id": id_ent, "sujeto_tipos": {"type": "array", "items": {"type": "string"}},
                "objeto_tipos": {"type": ["array", "null"], "items": {"type": "string"}},
                "cardinalidad": {"enum": ["1", "n"]}, "funcional_en": {"enum": ["sujeto", "objeto", "ambos"]},
                "simetrico": {"type": "boolean"}, "descripcion": {"type": "string"},
            }
            variantes += [
                variante("crear", "tipo_entidad", tipo_nuevo, ["id", "padre", "descripcion"]),
                variante("crear", "predicado", pred_nuevo, ["id", "sujeto_tipos", "objeto_tipos", "cardinalidad"]),
            ]
        cambios = {"type": "array", "items": {"anyOf": variantes}}
        if max_cambios:
            cambios["maxItems"] = max_cambios
        return {
            "type": "object",
            "properties": {"cambios": cambios},
            "required": ["cambios"],
            "additionalProperties": False,
        }

    def resumen_para_prompt(self) -> str:
        """Texto compacto de la ontología para inyectar en prompts (sin nombrar géneros)."""
        lineas = ["Tipos de entidad (hijo < padre):"]
        for t in sorted(self.tipos.values(), key=lambda t: (self.raiz(t.id), t.id)):
            props = list(self.esquema_atributos(t.id).get("properties", {}))
            sufijo = f" · atributos: {', '.join(props)}" if props else ""
            lineas.append(f"- {t.id}{' < ' + t.padre if t.padre else ''}: {t.descripcion}{sufijo}")
        lineas.append("Predicados (sujeto → objeto):")
        for p in sorted(self.predicados.values(), key=lambda p: p.id):
            obj = "/".join(p.objeto_tipos) if p.objeto_tipos else "valor literal"
            func = f" · único por {p.funcional_en}" if p.cardinalidad == "1" else ""
            lineas.append(f"- {p.id}: {'/'.join(p.sujeto_tipos)} → {obj}{func}")
        return "\n".join(lineas)

    def a_dict(self) -> dict:
        return {
            "tipos": [t.model_dump() for t in self._orden_topologico()],
            "predicados": [p.model_dump() for p in sorted(self.predicados.values(), key=lambda p: p.id)],
            "dominios_ley": self.dominios_ley,
        }

    # ── internos ────────────────────────────────────────────────────────────
    def _orden_topologico(self) -> list[TipoEntidad]:
        return sorted(self.tipos.values(), key=lambda t: (len(self.ancestros(t.id)), t.id))

    def _detectar_ciclos(self) -> None:
        for t in self.tipos:
            vistos: set[str] = set()
            actual: str | None = t
            while actual:
                if actual in vistos:
                    raise ErrorOntologia(f"Herencia circular en el tipo '{t}'.")
                vistos.add(actual)
                actual = self.tipos[actual].padre if actual in self.tipos else None
