// SOLO DESARROLLO. Cálculos de lectura del mundo simulado (equivalentes a lo que hará la API real).
import type {
  Entidad,
  Evento,
  FichaEntidad,
  HechoFicha,
  Grafo,
  LineaTiempo,
  MundoDetalle,
  Ontologia,
  TipoEntidad,
  JSONSchema,
} from '../tipos'
import type { EstadoMundo } from './mundo'

export function fecha(m: EstadoMundo, anio: number | null): string {
  if (anio === null) return '—'
  const eras = m.calendario?.eras ?? []
  const era = eras.find((e) => anio >= e.inicio_absoluto && (e.fin_absoluto === null || anio < e.fin_absoluto))
  if (!era) return String(anio)
  return `${anio - era.inicio_absoluto} ${era.abrev}`
}

export function tipos(m: EstadoMundo): TipoEntidad[] {
  const porId = new Map(m.tipos.map((t) => [t.id, t]))
  const raiz = (id: string): string => {
    let t = porId.get(id)
    while (t?.padre) t = porId.get(t.padre)
    return t?.id ?? id
  }
  const esquema = (id: string): JSONSchema => {
    const cadena = []
    let t = porId.get(id)
    while (t) {
      cadena.unshift(t)
      t = t.padre ? porId.get(t.padre) : undefined
    }
    const props: Record<string, JSONSchema> = {}
    for (const c of cadena) Object.assign(props, c.esquema?.properties ?? {})
    return { type: 'object', properties: props }
  }
  return m.tipos.map((t) => ({
    id: t.id,
    padre: t.padre,
    descripcion: t.descripcion,
    esquema_atributos: esquema(t.id),
    temporal: t.temporal ?? true,
    origen: t.origen,
    raiz: raiz(t.id),
    n_entidades: m.entidades.filter((e) => e.tipo === t.id).length,
  }))
}

export function ontologia(m: EstadoMundo): Ontologia {
  return { tipos: tipos(m), predicados: m.predicados, dominios_ley: m.dominios_ley }
}

export function subtipos(m: EstadoMundo, tipo: string): Set<string> {
  const s = new Set([tipo])
  let crecio = true
  while (crecio) {
    crecio = false
    for (const t of m.tipos)
      if (t.padre && s.has(t.padre) && !s.has(t.id)) {
        s.add(t.id)
        crecio = true
      }
  }
  return s
}

export function rango(m: EstadoMundo) {
  if (m.eventos.length === 0) return null
  const anios = m.eventos.flatMap((e) => [e.anio_inicio, e.anio_fin ?? e.anio_inicio])
  return { min: Math.min(...anios), max: Math.max(...anios) }
}

export function conteos(m: EstadoMundo) {
  return { entidades: m.entidades.length, hechos: m.hechos.length, eventos: m.eventos.length, leyes: m.leyes.length }
}

export function detalle(m: EstadoMundo): MundoDetalle {
  return {
    id: m.id,
    nombre: m.nombre,
    premisa: m.premisa,
    generos: m.generos,
    tono: m.tono,
    escala: m.escala,
    conteos: conteos(m),
    calendario: m.calendario,
    ramas: m.ramas,
    rango: rango(m),
  }
}

const vive = (e: Pick<Entidad, 'nace_en' | 'muere_en'>, anio: number) =>
  (e.nace_en === null || e.nace_en <= anio) && (e.muere_en === null || anio <= e.muere_en)
const vigenteEn = (d: number | null, h: number | null, anio: number) =>
  (d === null || d <= anio) && (h === null || anio <= h)

export function grafo(m: EstadoMundo, anio: number | null): Grafo {
  const ts = tipos(m)
  const raizDe = new Map(ts.map((t) => [t.id, t.raiz]))
  // Como la API: todas las entidades, también eventos y eras; la participación va del participante al evento.
  const nodosE = m.entidades
  const ids = new Set(nodosE.map((e) => e.id))
  const participacion = m.eventos.flatMap((ev) =>
    ev.participantes
      .filter((p) => ids.has(p.entidad_id) && ids.has(ev.id))
      .map((p) => ({
        id: `${ev.id}:${p.entidad_id}:${p.rol}`,
        fuente: p.entidad_id,
        destino: ev.id,
        predicado: p.rol,
        valido_desde: ev.anio_inicio,
        valido_hasta: ev.anio_fin ?? ev.anio_inicio,
        vigente: anio === null ? true : vigenteEn(ev.anio_inicio, ev.anio_fin ?? ev.anio_inicio, anio),
      })),
  )
  const aristas = [...m.hechos
    .filter((h) => h.objeto_id && ids.has(h.sujeto_id) && ids.has(h.objeto_id))
    .map((h) => ({
      id: h.id,
      fuente: h.sujeto_id,
      destino: h.objeto_id as string,
      predicado: h.predicado,
      valido_desde: h.valido_desde,
      valido_hasta: h.valido_hasta,
      vigente: anio === null ? true : vigenteEn(h.valido_desde, h.valido_hasta, anio),
    })), ...participacion]
  const grado = new Map<string, number>()
  for (const a of aristas) {
    grado.set(a.fuente, (grado.get(a.fuente) ?? 0) + 1)
    grado.set(a.destino, (grado.get(a.destino) ?? 0) + 1)
  }
  return {
    anio,
    nodos: nodosE.map((e) => ({
      id: e.id,
      nombre: e.nombre,
      tipo: e.tipo,
      raiz: raizDe.get(e.tipo) ?? e.tipo,
      resumen: e.resumen,
      nace_en: e.nace_en,
      muere_en: e.muere_en,
      vivo: anio === null ? true : vive(e, anio),
      grado: grado.get(e.id) ?? 0,
    })),
    aristas,
  }
}

export function hecho(m: EstadoMundo, id: string, anio: number | null): HechoFicha | null {
  const h = m.hechos.find((x) => x.id === id)
  if (!h) return null
  const nombre = (eid: string | null) => (eid ? (m.entidades.find((e) => e.id === eid)?.nombre ?? eid) : null)
  return { ...h, sujeto_nombre: nombre(h.sujeto_id) as string, objeto_nombre: nombre(h.objeto_id), vigente: anio === null ? true : vigenteEn(h.valido_desde, h.valido_hasta, anio) }
}

export function entidades(m: EstadoMundo, tipo: string | null, q: string | null): Entidad[] {
  let r = m.entidades
  if (tipo) {
    const s = subtipos(m, tipo)
    r = r.filter((e) => s.has(e.tipo))
  }
  if (q) {
    const n = q.toLowerCase()
    r = r.filter((e) => e.nombre.toLowerCase().includes(n) || e.resumen.toLowerCase().includes(n))
  }
  return r
}

export function ficha(m: EstadoMundo, id: string, anio: number | null): FichaEntidad | null {
  const entidad = m.entidades.find((e) => e.id === id)
  if (!entidad) return null
  const tipo = tipos(m).find((t) => t.id === entidad.tipo)!
  const nombre = (x: string | null) => (x ? (m.entidades.find((e) => e.id === x)?.nombre ?? x) : null)
  const hechos = m.hechos
    .filter((h) => h.sujeto_id === id || h.objeto_id === id)
    .map((h) => ({
      ...h,
      sujeto_nombre: nombre(h.sujeto_id) ?? h.sujeto_id,
      objeto_nombre: nombre(h.objeto_id),
      vigente: anio === null ? true : vigenteEn(h.valido_desde, h.valido_hasta, anio),
    }))
  const eventos = m.eventos
    .filter((e) => e.participantes.some((p) => p.entidad_id === id) || e.lugar_id === id || e.id === id)
    .map((e) => ({
      evento_id: e.id,
      nombre: e.nombre,
      anio: e.anio_inicio,
      fecha: fecha(m, e.anio_inicio),
      roles: e.participantes.filter((p) => p.entidad_id === id).map((p) => p.rol),
    }))
    .sort((a, b) => a.anio - b.anio)
  const existe = anio === null ? true : vive(entidad, anio)
  const edad =
    anio !== null && entidad.nace_en !== null && existe && tipo.raiz === 'personaje' ? anio - entidad.nace_en : null
  return {
    entidad,
    tipo,
    anio,
    fecha: anio === null ? null : fecha(m, anio),
    existe,
    edad,
    hechos,
    eventos,
    historial: m.historial[id] ?? [
      { id: 1, ts: '2026-11-10T18:02:00', operacion: 'crear', motivo: 'Génesis del mundo', propuesto_por: 'genesis', aprobado_por: 'usuario', snapshot_previo: null },
    ],
  }
}

export function lineaTiempo(m: EstadoMundo, desde?: number, hasta?: number, entidad_id?: string): LineaTiempo {
  let ev: Evento[] = m.eventos.map((e) => ({ ...e, fecha: fecha(m, e.anio_inicio) }))
  if (desde !== undefined) ev = ev.filter((e) => (e.anio_fin ?? e.anio_inicio) >= desde)
  if (hasta !== undefined) ev = ev.filter((e) => e.anio_inicio <= hasta)
  if (entidad_id) ev = ev.filter((e) => e.participantes.some((p) => p.entidad_id === entidad_id) || e.lugar_id === entidad_id)
  ev.sort((a, b) => a.anio_inicio - b.anio_inicio)
  // Densidad por año exacto (docs/api.md): eventos + hechos + nacimientos que empiezan ese año.
  const cubetas = new Map<number, number>()
  const sumar = (a: number | null) => {
    if (a === null) return
    cubetas.set(a, (cubetas.get(a) ?? 0) + 1)
  }
  ev.forEach((e) => sumar(e.anio_inicio))
  m.hechos.forEach((h) => sumar(h.valido_desde))
  m.entidades.forEach((e) => sumar(e.nace_en))
  const densidad = [...cubetas.entries()].map(([anio, n]) => ({ anio, n })).sort((a, b) => a.anio - b.anio)
  return { eras: m.calendario?.eras ?? [], eventos: ev, rango: rango(m), densidad }
}
