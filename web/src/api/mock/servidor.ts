// SOLO DESARROLLO (VITE_MOCK=1). Un «fetch» falso que responde como la API de docs/api.md,
// incluidos los flujos SSE, para poder construir la interfaz sin backend.
// Nunca se carga si VITE_MOCK no vale 1 (ver api/cliente.ts).
import type { PeticionChat, PeticionResume, ResultadoEval, Snapshot } from '../tipos'
import * as C from './consultas'
import { guionChat, guionResume, type Hilo } from './guiones'
import { crearMarPartido, type EstadoMundo } from './mundo'

interface EntradaSnapshot {
  meta: Snapshot
  estado: EstadoMundo
}

export interface Servidor {
  mundos: Map<string, EstadoMundo>
  snapshots: Map<string, EntradaSnapshot[]>
  hilos: Map<string, Hilo>
}

const clonar = <T>(x: T): T => structuredClone(x)

const srv: Servidor = { mundos: new Map(), snapshots: new Map(), hilos: new Map() }
let nSnap = 0

function sha(m: EstadoMundo): string {
  const s = JSON.stringify([m.entidades, m.hechos, m.eventos, m.leyes])
  let h = 2166136261
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619)
  return (h >>> 0).toString(16).padStart(8, '0').repeat(8)
}

export function tomarSnapshot(m: EstadoMundo, nombre: string, nota: string, automatico: boolean, creado?: string): Snapshot {
  const lista = srv.snapshots.get(m.id) ?? []
  const meta: Snapshot = {
    formato: 'walker/1',
    mundo_id: m.id,
    rama: 'canon',
    snapshot_id: `snap-${String(++nSnap).padStart(3, '0')}`,
    nombre,
    nota,
    automatico,
    creado_en: creado ?? new Date().toISOString(),
    padre: lista.at(-1)?.meta.snapshot_id ?? null,
    conteos: C.conteos(m),
    sha256_canon: sha(m),
  }
  lista.push({ meta, estado: clonar(m) })
  srv.snapshots.set(m.id, lista)
  return meta
}

export function horaCorta(d = new Date()) {
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

;(function sembrar() {
  const m = crearMarPartido()
  srv.mundos.set(m.id, m)
  tomarSnapshot(m, 'génesis', 'Mundo recién aprobado', true, '2026-11-10T18:02:00Z')
  tomarSnapshot(m, 'antes de la guerra', 'Antes de tocar la Guerra de la Sal', false, '2026-11-21T20:40:00Z')
  tomarSnapshot(m, 'auto 19:12', '', true, '2026-12-02T19:12:00Z')
})()

const json = (cuerpo: unknown, estado = 200) =>
  new Response(JSON.stringify(cuerpo), { status: estado, headers: { 'Content-Type': 'application/json' } })
const noEncontrado = (q: string) => json({ detail: `No existe ${q}` }, 404)
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))

function diff<T extends { id: string }>(a: T[], b: T[]) {
  const ma = new Map(a.map((x) => [x.id, x]))
  const mb = new Map(b.map((x) => [x.id, x]))
  return {
    añadidas: [...mb.keys()].filter((k) => !ma.has(k)),
    eliminadas: [...ma.keys()].filter((k) => !mb.has(k)),
    modificadas: [...mb.entries()]
      .filter(([k, v]) => ma.has(k) && JSON.stringify(ma.get(k)) !== JSON.stringify(v))
      .map(([id, despues]) => ({ id, antes: ma.get(id), despues })),
  }
}

// Misma forma que una corrida `run_eval.py --rapido`: solo el guardián, el resto en null.
const TIPOS_CASO = ['anacronismo', 'anacronismo', 'anacronismo', 'anacronismo', 'anacronismo', 'ley', 'ley', 'ley', 'ley', 'ley', 'ley', 'ley', 'ley', 'ontologia', 'ontologia', 'ontologia', 'contradiccion', 'contradiccion', 'referencia_rota', 'duplicado']
const DETALLE_GUARDIAN = [
  ...TIPOS_CASO.map((t, i) => ({
    id: `C${String(i + 1).padStart(2, '0')}`, valido: false, tipo_esperado: t, detecta: i !== 17, bloquea: i !== 17,
    detecta_codigo: i !== 17, avisos_semanticos: 0, tipos: i !== 17 ? [t] : [],
  })),
  ...Array.from({ length: 10 }, (_, i) => ({
    id: `V${String(i + 1).padStart(2, '0')}`, valido: true, tipo_esperado: null, detecta: i === 3, bloquea: i === 3,
    detecta_codigo: i === 3, avisos_semanticos: 0, tipos: i === 3 ? ['ley'] : [],
  })),
]
const EVAL: ResultadoEval = {
  fecha: '2026-12-02T22:10:00Z',
  modelo: 'qwen/qwen3.5-9b',
  guardian: {
    detectadas: 19,
    total: 20,
    sensibilidad: 0.95,
    ic95: [0.764, 0.991],
    falsas_alarmas: 1,
    validos: 10,
    por_tipo: {
      anacronismo: { detectadas: 5, total: 5 },
      ley: { detectadas: 8, total: 8 },
      ontologia: { detectadas: 3, total: 3 },
      contradiccion: { detectadas: 1, total: 2 },
      referencia_rota: { detectadas: 1, total: 1 },
      duplicado: { detectadas: 1, total: 1 },
    },
  },
  ablacion: null,
  consultas: null,
  costo: null,
  detalle_guardian: DETALLE_GUARDIAN,
}

const PAQUETES = [
  { id: 'fantasia', descripcion: 'Magia con precio, dioses que intervienen, reinos y criaturas.', tipos: ['deidad', 'criatura', 'reino', 'orden_magica', 'reliquia', 'magia'], dominios_ley: ['magia', 'divino'], sugerencias_genesis: ['¿De dónde sale la magia y qué cuesta?', '¿Los dioses caminan entre mortales?'] },
  { id: 'maritimo_aventura', descripcion: 'Archipiélagos, tripulaciones, rutas peligrosas y poderes con precio.', tipos: ['isla', 'mar', 'barco', 'tripulacion', 'fruto_poder'], dominios_ley: ['poder', 'navegacion', 'clima'], sugerencias_genesis: ['¿Qué divide a los mares?', '¿Quién controla las rutas?'] },
  { id: 'ciencia_ficcion', descripcion: 'Especies, naves, planetas y tecnologías con límites físicos.', tipos: ['especie', 'nave', 'planeta', 'sistema_estelar', 'ia', 'tecnologia'], dominios_ley: ['fisica', 'tecnologia', 'biologia'], sugerencias_genesis: ['¿Cómo se viaja entre estrellas y qué lo impide?'] },
  { id: 'cyberpunk', descripcion: 'Corporaciones, implantes, redes y distritos.', tipos: ['corporacion', 'implante', 'red', 'distrito', 'sindicato'], dominios_ley: ['tecnologia', 'economia', 'legal'], sugerencias_genesis: ['¿Quién es dueño de los cuerpos?'] },
  { id: 'horror_cosmico', descripcion: 'Entidades exteriores, cultos y conocimiento que cuesta la cordura.', tipos: ['entidad_exterior', 'culto', 'grimorio', 'plano'], dominios_ley: ['cordura', 'contacto'], sugerencias_genesis: ['¿Qué hay detrás del velo?'] },
  { id: 'postapocaliptico', descripcion: 'Asentamientos, recursos escasos y ruinas.', tipos: ['asentamiento', 'recurso', 'mutacion', 'ruina'], dominios_ley: ['recursos', 'supervivencia'], sugerencias_genesis: ['¿Qué se acabó primero?'] },
  { id: 'mitologico', descripcion: 'Panteones, héroes, monstruos y profecías.', tipos: ['panteon', 'heroe', 'monstruo', 'profecia'], dominios_ley: ['destino', 'divino'], sugerencias_genesis: ['¿Qué profecía pesa sobre todos?'] },
]

function sse(guion: (emitir: (e: string, d: unknown) => void, pausa: (ms: number) => Promise<void>) => Promise<void>, signal?: AbortSignal | null) {
  const enc = new TextEncoder()
  let cancelado = false
  const cuerpo = new ReadableStream<Uint8Array>({
    async start(ctrl) {
      const emitir = (e: string, d: unknown) => {
        if (!cancelado) ctrl.enqueue(enc.encode(`event: ${e}\ndata: ${JSON.stringify(d)}\n\n`))
      }
      const pausa = async (ms: number) => {
        await espera(ms)
        if (cancelado) throw new DOMException('cancelado', 'AbortError')
      }
      try {
        await guion(emitir, pausa)
      } catch (e) {
        if ((e as Error).name !== 'AbortError') emitir('error', { mensaje: `Simulación: ${(e as Error).message}` })
      }
      if (!cancelado) ctrl.close()
    },
    cancel() {
      cancelado = true
    },
  })
  signal?.addEventListener('abort', () => (cancelado = true))
  return new Response(cuerpo, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
}

export async function fetchSimulado(ruta: string, init?: RequestInit): Promise<Response> {
  const metodo = (init?.method ?? 'GET').toUpperCase()
  const url = new URL(ruta, 'http://simulado')
  const p = url.pathname.split('/').filter(Boolean).map(decodeURIComponent)
  const q = url.searchParams
  const cuerpo = init?.body ? JSON.parse(String(init.body)) : undefined
  const anio = q.has('anio') ? Number(q.get('anio')) : null

  // Latencia creíble.
  if (!(p[0] === 'chat')) await espera(60 + Math.random() * 120)

  if (p[0] === 'salud') return json({ ok: true, llm: { ok: true, modelos: { principal: 'qwen3.5-9b (simulado)', auxiliar: 'qwen3.5-4b (simulado)', embeddings: 'bge-m3 (simulado)' } }, mundos: srv.mundos.size })
  if (p[0] === 'paquetes') return json(PAQUETES)
  if (p[0] === 'eval') return json(EVAL)
  if (p[0] === 'chat' && p[1] === 'stream') {
    const pc = cuerpo as PeticionChat
    return sse((emitir, pausa) => guionChat(srv, pc, emitir, pausa), init?.signal)
  }
  if (p[0] === 'chat' && p[1] === 'resume') {
    const pr = cuerpo as PeticionResume
    return sse((emitir, pausa) => guionResume(srv, pr, emitir, pausa), init?.signal)
  }
  if (p[0] !== 'mundos') return noEncontrado(ruta)
  if (p.length === 1) return json([...srv.mundos.values()].map((m) => { const { calendario: _c, ramas: _r, rango: _g, ...rest } = C.detalle(m); return rest }))

  const m = srv.mundos.get(p[1])
  if (!m) return noEncontrado(`el mundo ${p[1]}`)
  const sub = p[2]
  if (!sub) return json(C.detalle(m))
  switch (sub) {
    case 'ontologia':
      return json(C.ontologia(m))
    case 'grafo':
      return json(C.grafo(m, anio))
    case 'entidades': {
      if (p[3]) {
        const f = C.ficha(m, p[3], anio)
        return f ? json(f) : noEncontrado(`la entidad ${p[3]}`)
      }
      return json(C.entidades(m, q.get('tipo'), q.get('q')))
    }
    case 'hechos': {
      const h = p[3] ? C.hecho(m, p[3], anio) : null
      return h ? json(h) : noEncontrado(`el hecho ${p[3]}`)
    }
    case 'linea_tiempo': {
      const n = (k: string) => (q.has(k) ? Number(q.get(k)) : undefined)
      return json(C.lineaTiempo(m, n('desde'), n('hasta'), q.get('entidad_id') ?? undefined))
    }
    case 'leyes':
      return json(m.leyes)
    case 'hallazgos':
      return json({ hallazgos: m.hallazgos, huecos: m.huecos })
    case 'ramas':
      if (metodo === 'POST') {
        const nombre = String(cuerpo?.nombre ?? '').trim()
        if (!nombre) return json({ detail: 'Falta el nombre de la rama' }, 422)
        if (!m.ramas.includes(nombre)) m.ramas.push(nombre)
        return json({ rama: nombre })
      }
      return json(m.ramas)
    case 'snapshots': {
      const lista = srv.snapshots.get(m.id) ?? []
      if (p[3] === 'comparar') {
        const a = lista.find((s) => s.meta.snapshot_id === q.get('a'))
        const bId = q.get('b')
        const b = bId === 'actual' ? { estado: m } : lista.find((s) => s.meta.snapshot_id === bId)
        if (!a || !b) return noEncontrado('alguno de los snapshots')
        return json({
          a: q.get('a'),
          b: bId,
          entidades: diff(a.estado.entidades, b.estado.entidades),
          hechos: diff(a.estado.hechos, b.estado.hechos),
          leyes: diff(a.estado.leyes, b.estado.leyes),
          conteos: { a: C.conteos(a.estado), b: C.conteos(b.estado) },
        })
      }
      if (p[3] && p[4] === 'restaurar' && metodo === 'POST') {
        const s = lista.find((x) => x.meta.snapshot_id === p[3])
        if (!s) return noEncontrado(`el snapshot ${p[3]}`)
        if (cuerpo?.accion !== 'aprobar') return json({ detail: 'Restaurar exige accion: "aprobar" (confirmación humana)' }, 422)
        const respaldo = tomarSnapshot(m, `respaldo ${horaCorta()}`, `Antes de restaurar «${s.meta.nombre}»`, true)
        srv.mundos.set(m.id, { ...clonar(s.estado), ramas: m.ramas })
        return json({ restaurado: s.meta.snapshot_id, respaldo })
      }
      if (metodo === 'POST') {
        const nombre = String(cuerpo?.nombre ?? '').trim()
        if (!nombre) return json({ detail: 'Falta el nombre del snapshot' }, 422)
        return json(tomarSnapshot(m, nombre, String(cuerpo?.nota ?? ''), false))
      }
      return json([...lista].reverse().map((s) => s.meta))
    }
  }
  return noEncontrado(ruta)
}
