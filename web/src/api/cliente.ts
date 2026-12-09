// Cliente REST tipado (docs/api.md).
// Con VITE_MOCK=1 las peticiones se resuelven con la simulación de src/api/mock
// (solo desarrollo). Sin esa variable la app habla SIEMPRE con la API real.
import type {
  Comparacion,
  FichaEntidad,
  Grafo,
  Hallazgo,
  HechoFicha,
  Hueco,
  Ley,
  LineaTiempo,
  Mundo,
  MundoDetalle,
  Ontologia,
  Paquete,
  ResultadoEval,
  Salud,
  Snapshot,
  Entidad,
} from './tipos'

export const MODO_MOCK = import.meta.env.VITE_MOCK === '1'
export const API_BASE: string = (import.meta.env.VITE_API_URL as string | undefined) ?? 'http://127.0.0.1:8765'

type Fetch = (input: string, init?: RequestInit) => Promise<Response>

let fetchMock: Promise<Fetch> | null = null

/** fetch real o, solo en modo simulación, el fetch del mock (carga diferida). */
export async function obtenerFetch(): Promise<Fetch> {
  if (!MODO_MOCK) return (input, init) => fetch(API_BASE + input, init)
  fetchMock ??= import('./mock/servidor').then((m) => m.fetchSimulado)
  return fetchMock
}

/** Error con un mensaje que dice qué hacer. */
export class ErrorApi extends Error {
  readonly estado: number | null
  readonly sinConexion: boolean
  constructor(mensaje: string, estado: number | null, sinConexion = false) {
    super(mensaje)
    this.name = 'ErrorApi'
    this.estado = estado
    this.sinConexion = sinConexion
  }
}

export const MENSAJE_SIN_API = `No hay respuesta de la API en ${API_BASE}. Arráncala con «uvicorn api.main:app --host 127.0.0.1 --port 8765» y pulsa Reintentar.`

export async function pedir<T>(metodo: 'GET' | 'POST', ruta: string, cuerpo?: unknown): Promise<T> {
  const f = await obtenerFetch()
  let r: Response
  try {
    r = await f(ruta, {
      method: metodo,
      headers: cuerpo === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    })
  } catch {
    throw new ErrorApi(MENSAJE_SIN_API, null, true)
  }
  if (!r.ok) {
    let detalle = r.statusText
    try {
      const j = (await r.json()) as { detail?: unknown; mensaje?: string }
      detalle = j.mensaje ?? (typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j))
    } catch {
      /* cuerpo no JSON */
    }
    throw new ErrorApi(`La API respondió ${r.status} en ${ruta}: ${detalle}`, r.status)
  }
  return (await r.json()) as T
}

function qs(params: Record<string, string | number | null | undefined>): string {
  const p = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== null && v !== undefined && v !== '') p.set(k, String(v))
  const s = p.toString()
  return s ? `?${s}` : ''
}

const m = (mundo: string) => `/mundos/${encodeURIComponent(mundo)}`

export const api = {
  salud: () => pedir<Salud>('GET', '/salud'),
  paquetes: () => pedir<Paquete[]>('GET', '/paquetes'),
  mundos: () => pedir<Mundo[]>('GET', '/mundos'),
  mundo: (mundo: string, rama: string) => pedir<MundoDetalle>('GET', `${m(mundo)}${qs({ rama })}`),
  ontologia: (mundo: string, rama: string) => pedir<Ontologia>('GET', `${m(mundo)}/ontologia${qs({ rama })}`),
  grafo: (mundo: string, rama: string, anio: number | null) =>
    pedir<Grafo>('GET', `${m(mundo)}/grafo${qs({ rama, anio })}`),
  entidades: (mundo: string, rama: string, tipo?: string | null, q?: string | null) =>
    pedir<Entidad[]>('GET', `${m(mundo)}/entidades${qs({ rama, tipo, q })}`),
  ficha: (mundo: string, rama: string, id: string, anio: number | null) =>
    pedir<FichaEntidad>('GET', `${m(mundo)}/entidades/${encodeURIComponent(id)}${qs({ rama, anio })}`),
  hecho: (mundo: string, rama: string, id: string, anio: number | null) =>
    pedir<HechoFicha>('GET', `${m(mundo)}/hechos/${encodeURIComponent(id)}${qs({ rama, anio })}`),
  lineaTiempo: (
    mundo: string,
    rama: string,
    f: { desde?: number; hasta?: number; entidad_id?: string; lugar_id?: string } = {},
  ) => pedir<LineaTiempo>('GET', `${m(mundo)}/linea_tiempo${qs({ rama, ...f })}`),
  leyes: (mundo: string, rama: string) => pedir<Ley[]>('GET', `${m(mundo)}/leyes${qs({ rama })}`),
  hallazgos: (mundo: string, rama: string) =>
    pedir<{ hallazgos: Hallazgo[]; huecos: Hueco[] }>('GET', `${m(mundo)}/hallazgos${qs({ rama })}`),
  snapshots: (mundo: string, rama: string) => pedir<Snapshot[]>('GET', `${m(mundo)}/snapshots${qs({ rama })}`),
  crearSnapshot: (mundo: string, rama: string, nombre: string, nota?: string) =>
    pedir<Snapshot>('POST', `${m(mundo)}/snapshots${qs({ rama })}`, { nombre, nota }),
  comparar: (mundo: string, rama: string, a: string, b: string) =>
    pedir<Comparacion>('GET', `${m(mundo)}/snapshots/comparar${qs({ rama, a, b })}`),
  restaurar: (mundo: string, rama: string, id: string) =>
    pedir<{ restaurado: string; respaldo: Snapshot }>(
      'POST',
      `${m(mundo)}/snapshots/${encodeURIComponent(id)}/restaurar${qs({ rama })}`,
      { accion: 'aprobar' },
    ),
  ramas: (mundo: string) => pedir<string[]>('GET', `${m(mundo)}/ramas`),
  crearRama: (mundo: string, nombre: string, desde?: string) =>
    pedir<{ rama: string }>('POST', `${m(mundo)}/ramas`, { nombre, desde }),
  evalUltimo: () => pedir<ResultadoEval | null>('GET', '/eval/ultimo'),
}
