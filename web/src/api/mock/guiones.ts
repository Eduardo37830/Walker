// SOLO DESARROLLO (VITE_MOCK=1). Guiones SSE de los tres escenarios del video (WALKER.md §19)
// y de Génesis. Reproducen la secuencia de eventos de docs/api.md con pausas creíbles.
import type {
  Cambio,
  Consecuencia,
  DatosInterrupt,
  Efecto,
  Hallazgo,
  PeticionChat,
  PeticionResume,
} from '../tipos'
import { crearMarPartido, TIPOS_BASE, PREDICADOS, type EstadoMundo } from './mundo'
import { horaCorta, tomarSnapshot, type Servidor } from './servidor'

type Emitir = (e: string, d: unknown) => void
type Pausa = (ms: number) => Promise<void>

export interface Hilo {
  id: string
  mundoId: string | null
  escenario: 'suceso' | 'genesis'
  intento: number
  pedido: string
  premisa?: string
  interrupt?: DatosInterrupt
  /** Guion «falla al aplicar»: la aprobación termina en `error` con nodo "aplicar" y sin `aplicado`. */
  fallar?: boolean
}

let nHilo = 0
const ahora = () => new Date().toISOString()
const azar = (a: number, b: number) => Math.round(a + Math.random() * (b - a))

async function nodo(emitir: Emitir, pausa: Pausa, nombre: string, notas: string[], cuerpo?: () => Promise<void> | void, ok = true) {
  const t0 = performance.now()
  emitir('nodo_inicio', { nodo: nombre, ts: ahora() })
  for (const n of notas) {
    await pausa(azar(350, 700))
    emitir('nota', { nodo: nombre, texto: n })
  }
  if (cuerpo) await cuerpo()
  await pausa(azar(200, 450))
  emitir('nodo_fin', { nodo: nombre, ms: Math.round(performance.now() - t0), ok })
}

async function hablar(emitir: Emitir, pausa: Pausa, texto: string, citas: { tipo: 'E' | 'H' | 'L'; id: string }[]) {
  emitir('nodo_inicio', { nodo: 'responder', ts: ahora() })
  const t0 = performance.now()
  // Tokens por palabras (incluidas las marcas de cita, que el cliente convierte en chips al final).
  const trozos = texto.match(/\S+\s*/g) ?? []
  for (const t of trozos) {
    await pausa(azar(25, 70))
    emitir('token', { texto: t })
  }
  emitir('respuesta', { texto, citas })
  emitir('nodo_fin', { nodo: 'responder', ms: Math.round(performance.now() - t0), ok: true })
}

function citasDe(texto: string) {
  return [...texto.matchAll(/\[([EHL]):([^\]]+)\]/g)].map((m) => ({ tipo: m[1] as 'E' | 'H' | 'L', id: m[2] }))
}

// ─────────────────────────── Escenario 1: consulta ───────────────────────────

async function consulta(m: EstadoMundo, emitir: Emitir, pausa: Pausa, pedido: string) {
  await nodo(emitir, pausa, 'walker', ['Es una pregunta sobre el pasado: consulto el canon, no cambio nada.'], async () => {
    emitir('intencion', { intencion: 'consultar', pedido })
  })
  await nodo(emitir, pausa, 'consultar', ['Busco la Caída de la Primera Luna y quién gobernaba Vaelm en esa fecha…'], async () => {
    await pausa(500)
    emitir('contexto', { ids: ['caida_primera_luna', 'vaelm', 'kethrin', 'aldric'], anio: 330 })
    await pausa(450)
    emitir('nota', { nodo: 'consultar', texto: `Reviso ${m.hechos.filter((h) => h.objeto_id === 'vaelm' || h.sujeto_id === 'vaelm').length} hechos de Vaelm: 1 «gobierna» vigente en el 330 TC.` })
  })
  const texto =
    'Cuando cayó la Primera Luna [E:caida_primera_luna], en el 330 TC, Vaelm [E:vaelm] estaba gobernada por la reina Kethrin [E:kethrin], que reinó del 312 al 340 TC [H:H-0012]. ' +
    'Su hijo Aldric [E:aldric] tenía entonces 12 años; no heredó el trono hasta el 341 TC [H:H-0013], tras un año de regencia.'
  await hablar(emitir, pausa, texto, citasDe(texto))
}

// ─────────────────────── Escenario 2: suceso con cronista ───────────────────────

function propuestaSuceso(m: EstadoMundo, anio: number): { cambios: Cambio[]; efectos: Efecto[] } {
  const nerea = m.entidades.find((e) => e.id === 'nerea')!
  const batalla = {
    id: 'batalla_tres_soles',
    nombre: 'Batalla de los Tres Soles',
    tipo: 'batalla',
    anio_inicio: anio,
    fecha: `${anio} TC`,
    escala: 'cosmica',
    lugar_id: 'el_mar_partido',
    resumen: 'Aurun alza sus tres soles sobre el Mar Partido y hiere de muerte a Nerea; el mar hierve durante siete días.',
    participantes: [
      { entidad_id: 'nerea', rol: 'caída' },
      { entidad_id: 'aurun', rol: 'vencedor' },
    ],
    causas: ['caida_primera_luna'],
  }
  const nuevoResumen = `${nerea.resumen} Murió en la Batalla de los Tres Soles (${anio} TC).`
  return {
    cambios: [
      { operacion: 'crear', tipo_objeto: 'evento', datos: batalla, motivo: 'El usuario narra la batalla', propuesto_por: 'arquitecto' },
      { operacion: 'modificar', tipo_objeto: 'entidad', datos: { id: 'nerea', muere_en: anio, resumen: nuevoResumen }, motivo: 'Nerea muere en la batalla', propuesto_por: 'arquitecto' },
    ],
    efectos: [
      { operacion: 'crear', tipo_objeto: 'evento', objetivo: 'batalla_tres_soles', antes: null, despues: batalla, motivo: 'El usuario narra la batalla', propuesto_por: 'arquitecto' },
      { operacion: 'modificar', tipo_objeto: 'entidad', objetivo: 'nerea', antes: { muere_en: nerea.muere_en, resumen: nerea.resumen }, despues: { muere_en: anio, resumen: nuevoResumen }, motivo: 'Nerea muere en la batalla', propuesto_por: 'arquitecto' },
    ],
  }
}

function consecuenciasSuceso(anio: number): { afectados: { id: string; profundidad: number }[]; consecuencias: Consecuencia[] } {
  const H = (id: string, hasta: number): Cambio => ({ operacion: 'modificar', tipo_objeto: 'hecho', datos: { id, valido_hasta: hasta }, motivo: 'Nerea ya no existe', propuesto_por: 'cronista' })
  return {
    afectados: [
      { id: 'aurun', profundidad: 1 },
      { id: 'hermandad_del_faro', profundidad: 1 },
      { id: 'vaelmi', profundidad: 1 },
      { id: 'lysa_marenne', profundidad: 1 },
      { id: 'corona_de_espuma', profundidad: 1 },
      { id: 'marea_rota', profundidad: 1 },
      { id: 'tavi', profundidad: 2 },
      { id: 'faro_de_ysmer', profundidad: 2 },
      { id: 'reino_de_vaelm', profundidad: 2 },
      { id: 'leviatan_gris', profundidad: 3 },
      { id: 'estrecho_de_las_voces', profundidad: 3 },
    ],
    consecuencias: [
      { indice: 0, profundidad: 1, afecta: ['hermandad_del_faro', 'vaelmi'], descripcion: `La Hermandad del Faro y los vaelmi pierden a su diosa: su culto a Nerea termina en el ${anio} TC.`, cambios: [H('H-0009', anio), H('H-0010', anio)] },
      { indice: 1, profundidad: 1, afecta: ['lysa_marenne'], descripcion: `Lysa deja de canalizar a Nerea en el ${anio} TC (resuelve la advertencia del guardián).`, cambios: [H('H-0031', anio)] },
      { indice: 2, profundidad: 2, afecta: ['marea_rota', 'tavi', 'lysa_marenne'], descripcion: 'Sin su fuente (L-003), la Marea Rota se encarece: desde entonces cuesta recuerdos y también años de vida.', cambios: [{ operacion: 'modificar', tipo_objeto: 'ley', datos: { id: 'L-001', descripcion: 'Quien usa la Marea Rota paga con recuerdos propios y, desde la muerte de Nerea, también con años de vida.' }, motivo: 'La fuente de la magia ha muerto', propuesto_por: 'cronista' }] },
      { indice: 3, profundidad: 3, afecta: ['leviatan_gris', 'estrecho_de_las_voces'], descripcion: `Sin la voz de Nerea, el Leviatán gris despierta de nuevo en el Estrecho (${anio + 1} TC).`, cambios: [{ operacion: 'crear', tipo_objeto: 'evento', datos: { id: 'segundo_despertar', nombre: 'Segundo despertar del Leviatán', anio_inicio: anio + 1, escala: 'local', lugar_id: 'estrecho_de_las_voces' }, motivo: 'Consecuencia de la muerte de Nerea', propuesto_por: 'cronista' }] },
    ],
  }
}

async function suceso(_srv: Servidor, hilo: Hilo, m: EstadoMundo, emitir: Emitir, pausa: Pausa, nota?: string) {
  const anioPedido = nota?.match(/-?\d{1,4}/)?.[0]
  const anio = anioPedido ? Number(anioPedido) : 336
  hilo.intento += 1
  const { cambios, efectos } = propuestaSuceso(m, anio)
  await nodo(emitir, pausa, 'arquitecto', nota ? [`Ajusto la propuesta: «${nota}».`] : ['Busco a Nerea y dónde pudo librarse una batalla entre dioses…'], async () => {
    await pausa(500)
    emitir('nota', { nodo: 'arquitecto', texto: `Propongo la Batalla de los Tres Soles en el ${anio} TC, sobre el Mar Partido, y la muerte de Nerea.` })
    emitir('propuesta', { cambios, efectos, intento: hilo.intento })
  })
  // Fan-out: legislador e historiador en paralelo.
  const t0 = performance.now()
  emitir('nodo_inicio', { nodo: 'legislador', ts: ahora() })
  await pausa(120)
  emitir('nodo_inicio', { nodo: 'historiador', ts: ahora() })
  await pausa(500)
  emitir('nota', { nodo: 'legislador', texto: `Reviso ${m.leyes.filter((l) => ['magia', 'divino'].includes(l.dominio)).length} leyes de magia y lo divino…` })
  await pausa(450)
  emitir('nota', { nodo: 'historiador', texto: `Compruebo fechas: Nerea y Aurun existen desde el 0 EM; la Caída de la Primera Luna (330 TC) puede ser causa.` })
  await pausa(600)
  emitir('nodo_fin', { nodo: 'historiador', ms: Math.round(performance.now() - t0), ok: true })
  await pausa(300)
  emitir('nota', { nodo: 'legislador', texto: 'L-003: sin Nerea la Marea Rota se agota. No bloquea, pero tendrá consecuencias.' })
  await pausa(300)
  emitir('nodo_fin', { nodo: 'legislador', ms: Math.round(performance.now() - t0), ok: true })

  const adv: Hallazgo = { severidad: 'advertencia', tipo: 'contradiccion', descripcion: `Lysa Marenne canaliza a Nerea desde el 335 TC sin fecha de fin: tras el ${anio} canalizaría a una diosa muerta.`, afecta: ['lysa_marenne', 'nerea'], regla_o_hecho: 'H-0031' }
  await nodo(emitir, pausa, 'guardian', [`Cruzo la propuesta con ${m.hechos.length} hechos y ${m.leyes.length} leyes…`], async () => {
    await pausa(400)
    emitir('hallazgo', adv)
  })
  const cons = consecuenciasSuceso(anio)
  await nodo(emitir, pausa, 'cronista', ['Sigo los hilos que salen de Nerea: culto, magia, reliquias, criaturas…'], async () => {
    await pausa(400)
    emitir('consecuencias', { origen: 'nerea', ...cons })
    await pausa(300)
    emitir('nota', { nodo: 'cronista', texto: `${cons.consecuencias.length} consecuencias en 3 niveles de profundidad.` })
  })
  emitir('nodo_inicio', { nodo: 'aprobar', ts: ahora() })
  await pausa(250)
  const interrupt: DatosInterrupt = {
    tipo: 'aprobacion_canon',
    thread_id: hilo.id,
    rama: 'canon',
    resumen: `Nerea, diosa de las mareas, muere a manos de Aurun en la Batalla de los Tres Soles (${anio} TC).`,
    propuesta: cambios,
    efectos,
    consecuencias: cons.consecuencias,
    hallazgos: [adv],
    pregunta: '¿Escribo esto en el canon?',
  }
  hilo.interrupt = interrupt
  emitir('interrupt', interrupt)
  emitir('fin', { thread_id: hilo.id, estado: 'esperando_aprobacion' })
}

function aplicarSuceso(m: EstadoMundo, it: DatosInterrupt, descartadas: number[]): string[] {
  const tocados = new Set<string>()
  const historia = (id: string, motivo: string, por: string) => {
    tocados.add(id)
    const h = (m.historial[id] ??= [{ id: 1, ts: '2026-11-10T18:02:00', operacion: 'crear', motivo: 'Génesis del mundo', propuesto_por: 'genesis', aprobado_por: 'usuario', snapshot_previo: null }])
    h.push({ id: h.length + 1, ts: ahora(), operacion: 'modificar', motivo, propuesto_por: por, aprobado_por: 'usuario', snapshot_previo: null })
  }
  const cambios = [...it.propuesta, ...it.consecuencias.filter((c) => !descartadas.includes(c.indice)).flatMap((c) => c.cambios)]
  for (const c of cambios) {
    const d = c.datos as Record<string, unknown>
    if (c.tipo_objeto === 'evento' && c.operacion === 'crear') {
      const anio = d.anio_inicio as number
      m.eventos.push({ id: d.id as string, nombre: d.nombre as string, tipo: (d.tipo as string) ?? 'suceso', resumen: (d.resumen as string) ?? '', anio_inicio: anio, anio_fin: null, fecha: '', lugar_id: (d.lugar_id as string) ?? null, escala: d.escala as 'local', participantes: (d.participantes as { entidad_id: string; rol: string }[]) ?? [], causas: (d.causas as string[]) ?? [] })
      m.entidades.push({ id: d.id as string, tipo: 'evento', nombre: d.nombre as string, resumen: (d.resumen as string) ?? '', atributos: {}, nace_en: anio, muere_en: anio, estado: 'canon', version: 1 })
      tocados.add(d.id as string)
    } else if (c.tipo_objeto === 'entidad') {
      const e = m.entidades.find((x) => x.id === d.id)
      if (e) {
        Object.assign(e, d, { version: e.version + 1 })
        historia(e.id, c.motivo, c.propuesto_por)
      }
    } else if (c.tipo_objeto === 'hecho') {
      const h = m.hechos.find((x) => x.id === d.id)
      if (h) {
        Object.assign(h, d)
        tocados.add(h.sujeto_id)
        if (h.objeto_id) tocados.add(h.objeto_id)
      }
    } else if (c.tipo_objeto === 'ley') {
      const l = m.leyes.find((x) => x.id === d.id)
      if (l) Object.assign(l, d)
    }
  }
  m.hallazgos = m.hallazgos.filter((h) => !h.afecta.includes('lysa_marenne'))
  return [...tocados]
}

// ─────────────────────── Escenario 3: violación de ley ───────────────────────

async function violacion(m: EstadoMundo, emitir: Emitir, pausa: Pausa, pedido: string) {
  await nodo(emitir, pausa, 'walker', ['Me pides una acción nueva de Tavi con magia: la diseño y la paso por las leyes.'], async () => {
    emitir('intencion', { intencion: 'crear', pedido })
  })
  const accion = { actor: 'tavi', verbos: ['calmar', 'desviar'], sistema: 'marea_rota', costo: [], objetivo: 'tormenta de bruma', alcance_km: 12, destino: null }
  const evento = { id: 'tavi_calma_la_tormenta', nombre: 'Tavi calma la tormenta', anio_inicio: 345, escala: 'local', lugar_id: 'estrecho_de_las_voces', accion }
  await nodo(emitir, pausa, 'arquitecto', ['Diseño la escena: Tavi desvía una tormenta de bruma en el Estrecho, 345 TC.'], async () => {
    emitir('propuesta', {
      cambios: [{ operacion: 'crear', tipo_objeto: 'evento', datos: evento, motivo: 'Acción pedida por el usuario', propuesto_por: 'arquitecto' }],
      efectos: [{ operacion: 'crear', tipo_objeto: 'evento', objetivo: evento.id, antes: null, despues: evento, motivo: 'Acción pedida por el usuario', propuesto_por: 'arquitecto' }],
      intento: 1,
    })
  })
  const err: Hallazgo = { severidad: 'error', tipo: 'ley', descripcion: 'Tavi usa la Marea Rota sin pagar ningún recuerdo: la acción tiene costo = [] y la ley exige costo > 0.', afecta: ['tavi', 'marea_rota'], regla_o_hecho: 'L-001' }
  await nodo(emitir, pausa, 'legislador', [`Evalúo ${m.leyes.filter((l) => l.sistema_id === 'marea_rota').length} leyes de la Marea Rota sobre la acción de Tavi…`], async () => {
    await pausa(350)
    emitir('nota', { nodo: 'legislador', texto: 'L-001 falla: costo.recuerdos = 0. Bloqueo la propuesta.' })
    emitir('hallazgo', err)
  })
  await pausa(300)
  const texto =
    'No puedo escribir eso en el canon: viola la ley L-001 [L:L-001], «quien usa la Marea Rota paga con recuerdos propios; no hay excepción». ' +
    'Tavi [E:tavi] sí puede desviar la tormenta si paga un recuerdo concreto (por ejemplo, la cara de su madre). ' +
    'Si lo que quieres es cambiar la regla del mundo, pídeme modificar la ley y lo pasaré por aprobación.'
  await hablar(emitir, pausa, texto, citasDe(texto))
}

// ─────────────────────────────── Génesis ───────────────────────────────

function mundoGenesis(premisa: string): EstadoMundo {
  const base = crearMarPartido()
  const id = `mundo_${Date.now().toString(36)}`
  const nombre = premisa.split(/[.,:;]/)[0].split(/\s+/).slice(0, 4).join(' ').replace(/^./, (c) => c.toUpperCase()) || 'Mundo nuevo'
  const E = (eid: string, tipo: string, n: string, nace: number | null, resumen: string) => ({ id: eid, tipo, nombre: n, resumen, atributos: {}, nace_en: nace, muere_en: null, estado: 'canon' as const, version: 1 })
  return {
    ...base,
    id,
    nombre,
    premisa,
    generos: ['base'],
    tono: 'por definir',
    escala: null,
    ramas: [],
    tipos: TIPOS_BASE,
    predicados: PREDICADOS,
    dominios_ley: ['fisica', 'social', 'politica', 'economia'],
    calendario: { id: 'cal', nombre: 'Cómputo común', eras: [{ nombre: 'Primera Era', abrev: 'PE', inicio_absoluto: 0, fin_absoluto: null }] },
    entidades: [
      E('primer_asentamiento', 'lugar', 'Primer asentamiento', 0, 'El lugar donde empieza todo.'),
      E('la_fundadora', 'personaje', 'La Fundadora', -30, 'Quien reunió a los primeros.'),
      E('el_consejo', 'faccion', 'El Consejo', 12, 'Los que deciden.'),
      E('el_precio', 'sistema', 'El Precio', null, 'La regla que todo lo gobierna.'),
    ],
    hechos: [
      { id: 'H-0001', sujeto_id: 'la_fundadora', predicado: 'lidera', objeto_id: 'el_consejo', valor: null, valido_desde: 12, valido_hasta: null, fuente: 'génesis', certeza: 'canon' },
      { id: 'H-0002', sujeto_id: 'el_consejo', predicado: 'ubicado_en', objeto_id: 'primer_asentamiento', valor: null, valido_desde: 12, valido_hasta: null, fuente: 'génesis', certeza: 'canon' },
    ],
    eventos: [{ id: 'fundacion', nombre: 'Fundación', tipo: 'fundacion', resumen: 'Se funda el primer asentamiento.', anio_inicio: 0, anio_fin: null, fecha: '', lugar_id: 'primer_asentamiento', escala: 'regional', participantes: [{ entidad_id: 'la_fundadora', rol: 'fundadora' }], causas: [] }],
    leyes: [{ id: 'L-001', sistema_id: 'el_precio', dominio: 'social', tipo: 'invariante', descripcion: 'Todo poder tiene un precio.', expresion: { '>': [{ var: 'accion.costo' }, 0] }, alcance: null }],
    hallazgos: [],
    huecos: [{ tipo: 'sin_motivacion', descripcion: 'La Fundadora no tiene motivación declarada.', afecta: ['la_fundadora'] }],
    historial: {},
  }
}

async function genesis(hilo: Hilo, emitir: Emitir, pausa: Pausa, premisa: string) {
  await nodo(emitir, pausa, 'walker', ['No hay mundo todavía: es una premisa. Llamo a Génesis.'], async () => {
    emitir('intencion', { intencion: 'genesis', pedido: premisa })
  })
  const propuesto = mundoGenesis(premisa)
  await nodo(emitir, pausa, 'genesis', ['Leo la premisa y elijo géneros, tono y escala…', 'Propongo un calendario de una era y 4 entidades semilla.'])
  await nodo(emitir, pausa, 'ontologo', [`Combino base con los paquetes pedidos: ${propuesto.tipos.length} tipos y ${propuesto.predicados.length} predicados.`])
  const efectos: Efecto[] = [
    ...propuesto.entidades.map((e) => ({ operacion: 'crear', tipo_objeto: 'entidad', objetivo: e.id, antes: null, despues: { nombre: e.nombre, tipo: e.tipo, resumen: e.resumen, nace_en: e.nace_en }, motivo: 'Entidad semilla', propuesto_por: 'genesis' })),
    ...propuesto.leyes.map((l) => ({ operacion: 'crear', tipo_objeto: 'ley', objetivo: l.id, antes: null, despues: { descripcion: l.descripcion, dominio: l.dominio, tipo: l.tipo }, motivo: 'Ley base', propuesto_por: 'ontologo' })),
  ]
  const cambios: Cambio[] = efectos.map((e) => ({ operacion: 'crear', tipo_objeto: e.tipo_objeto as Cambio['tipo_objeto'], datos: { id: e.objetivo, ...e.despues }, motivo: e.motivo, propuesto_por: e.propuesto_por }))
  emitir('propuesta', { cambios, efectos, intento: 1 })
  await nodo(emitir, pausa, 'guardian', ['Valido la ontología y las fechas de las semillas: sin errores.'])
  emitir('nodo_inicio', { nodo: 'aprobar', ts: ahora() })
  await pausa(200)
  hilo.premisa = premisa
  const it: DatosInterrupt = {
    tipo: 'aprobacion_canon',
    thread_id: hilo.id,
    rama: 'canon',
    resumen: `Nuevo mundo «${propuesto.nombre}»: ${propuesto.entidades.length} entidades semilla, ${propuesto.leyes.length} ley base y un calendario.`,
    propuesta: cambios,
    efectos,
    consecuencias: [],
    hallazgos: [],
    pregunta: '¿Creo este mundo?',
    mundo_nuevo: {
      mundo: { id: propuesto.id, nombre: propuesto.nombre, premisa, generos: propuesto.generos, tono: propuesto.tono, escala: propuesto.escala },
      calendario: propuesto.calendario ? { nombre: propuesto.calendario.nombre, eras: propuesto.calendario.eras } : null,
    },
  }
  hilo.interrupt = it
  emitir('interrupt', it)
  emitir('fin', { thread_id: hilo.id, estado: 'esperando_aprobacion' })
}

// ─────────────────────────────── Entradas ───────────────────────────────

const normal = (s: string) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '')

export async function guionChat(srv: Servidor, pc: PeticionChat, emitir: Emitir, pausa: Pausa) {
  const id = pc.thread_id ?? `hilo-${++nHilo}-${Date.now().toString(36)}`
  const hilo: Hilo = { id, mundoId: pc.mundo_id, escenario: 'suceso', intento: 0, pedido: pc.mensaje }
  srv.hilos.set(id, hilo)
  emitir('inicio', { thread_id: id, mundo_id: pc.mundo_id, rama: pc.rama ?? 'canon' })
  await pausa(200)
  const t = normal(pc.mensaje)

  hilo.fallar = t.includes('falla al aplicar')
  if (t.includes('error') || (t.includes('falla') && !hilo.fallar)) {
    emitir('nodo_inicio', { nodo: 'walker', ts: ahora() })
    await pausa(900)
    emitir('error', { mensaje: 'LM Studio no responde en localhost:1234. Inicia el servidor y reintenta.', nodo: 'walker' })
    emitir('nodo_fin', { nodo: 'walker', ms: 900, ok: false })
    emitir('fin', { thread_id: id, estado: 'completo' })
    return
  }
  if (pc.mundo_id === null) {
    hilo.escenario = 'genesis'
    await genesis(hilo, emitir, pausa, pc.mensaje)
    return
  }
  const m = srv.mundos.get(pc.mundo_id)
  if (!m) {
    emitir('error', { mensaje: `No encuentro el mundo «${pc.mundo_id}». Elige otro en la barra superior.` })
    emitir('fin', { thread_id: id, estado: 'completo' })
    return
  }
  if (/sin pagar|gratis|sin (el )?precio|sin costo/.test(t)) {
    await violacion(m, emitir, pausa, pc.mensaje)
  } else if (/muere|muerte|batalla|mata|nace|funda/.test(t)) {
    await nodo(emitir, pausa, 'walker', ['Es un suceso nuevo que cambia el canon: lo diseño, lo verifico y te lo muestro antes de escribir nada.'], async () => {
      emitir('intencion', { intencion: 'crear', pedido: pc.mensaje })
    })
    await suceso(srv, hilo, m, emitir, pausa)
    return
  } else if (/quien|cuando|que |donde|gobern/.test(t)) {
    await consulta(m, emitir, pausa, pc.mensaje)
  } else {
    await nodo(emitir, pausa, 'walker', ['No reconozco el pedido en el guion simulado.'], async () => {
      emitir('intencion', { intencion: 'consultar', pedido: pc.mensaje })
    })
    const texto =
      'Estoy en modo de simulación (VITE_MOCK=1) y solo conozco tres guiones: pregunta «¿Quién gobernaba Vaelm cuando cayó la Primera Luna?», ' +
      'narra «La diosa de las mareas muere en la Batalla de los Tres Soles» o pide «Haz que Tavi use la Marea Rota sin pagar el precio».'
    await hablar(emitir, pausa, texto, [])
  }
  emitir('fin', { thread_id: id, estado: 'completo' })
}

export async function guionResume(srv: Servidor, pr: PeticionResume, emitir: Emitir, pausa: Pausa) {
  const hilo = srv.hilos.get(pr.thread_id)
  if (!hilo?.interrupt) {
    emitir('error', { mensaje: `El hilo ${pr.thread_id} no tiene nada pendiente de aprobación.` })
    emitir('fin', { thread_id: pr.thread_id, estado: 'completo' })
    return
  }
  const it = hilo.interrupt
  hilo.interrupt = undefined
  emitir('inicio', { thread_id: hilo.id, mundo_id: hilo.mundoId, rama: 'canon' })
  await pausa(150)
  emitir('nota', { nodo: 'aprobar', texto: pr.accion === 'aprobar' ? 'Aprobado por ti.' : pr.accion === 'editar' ? `Me pides ajustes: «${pr.nota ?? ''}».` : 'Lo descartas.' })
  emitir('nodo_fin', { nodo: 'aprobar', ms: 0, ok: true })

  if (pr.accion === 'rechazar') {
    await hablar(emitir, pausa, 'Descarto la propuesta. El canon queda exactamente como estaba.', [])
    emitir('fin', { thread_id: hilo.id, estado: 'completo' })
    return
  }
  if (pr.accion === 'editar') {
    if (hilo.escenario === 'suceso' && hilo.mundoId) {
      await suceso(srv, hilo, srv.mundos.get(hilo.mundoId)!, emitir, pausa, pr.nota)
    } else {
      await genesis(hilo, emitir, pausa, `${hilo.premisa ?? ''} ${pr.nota ?? ''}`.trim())
    }
    return
  }

  // aprobar
  if (hilo.escenario === 'genesis') {
    const nuevo = mundoGenesis(hilo.premisa ?? 'Mundo nuevo')
    srv.mundos.set(nuevo.id, nuevo)
    // Como el backend: Génesis no pasa por snapshot_auto, así que no hay snapshot previo que deshacer.
    await nodo(emitir, pausa, 'aplicar', [`Creo «${nuevo.nombre}» y escribo ${nuevo.entidades.length} entidades.`], async () => {
      emitir('aplicado', { snapshot_id: null, snapshot_nombre: null, ids_tocados: nuevo.entidades.map((e) => e.id), mundo_id: nuevo.id })
    })
    await hablar(emitir, pausa, `Listo: «${nuevo.nombre}» existe. Empieza por darle un conflicto a La Fundadora [E:la_fundadora].`, [{ tipo: 'E', id: 'la_fundadora' }])
    emitir('fin', { thread_id: hilo.id, estado: 'completo' })
    return
  }
  const m = srv.mundos.get(hilo.mundoId!)!
  let snap = { id: '', nombre: '' }
  await nodo(emitir, pausa, 'snapshot_auto', [`Guardo «auto ${horaCorta()}» antes de tocar el canon.`], async () => {
    const s = tomarSnapshot(m, `auto ${horaCorta()}`, `Antes de: ${it.resumen}`, true)
    snap = { id: s.snapshot_id, nombre: s.nombre }
  })
  if (hilo.fallar) {
    const t0 = performance.now()
    emitir('nodo_inicio', { nodo: 'aplicar', ts: ahora() })
    await pausa(700)
    emitir('error', { nodo: 'aplicar', mensaje: 'No pude aplicar la propuesta; el canon no cambió. El hecho H-0031 cambió desde la simulación (versión 2 ≠ 1).' })
    emitir('nodo_fin', { nodo: 'aplicar', ms: Math.round(performance.now() - t0), ok: false })
    emitir('fin', { thread_id: hilo.id, estado: 'completo' })
    return
  }
  const descartadas = pr.consecuencias_descartadas ?? []
  const n = it.propuesta.length + it.consecuencias.filter((c) => !descartadas.includes(c.indice)).reduce((s, c) => s + c.cambios.length, 0)
  await nodo(emitir, pausa, 'aplicar', [`Escribo ${n} cambios en el canon…`], async () => {
    const tocados = aplicarSuceso(m, it, descartadas)
    await pausa(300)
    emitir('aplicado', { snapshot_id: snap.id, snapshot_nombre: snap.nombre, ids_tocados: tocados, mundo_id: m.id })
  })
  const texto = `Hecho: Nerea [E:nerea] muere en la Batalla de los Tres Soles [E:batalla_tres_soles]. ${descartadas.length ? `Dejé fuera ${descartadas.length} consecuencia(s) que descartaste. ` : ''}Si te arrepientes, «Deshacer» restaura el snapshot previo.`
  await hablar(emitir, pausa, texto, citasDe(texto))
  emitir('fin', { thread_id: hilo.id, estado: 'completo' })
}
