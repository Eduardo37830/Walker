// Cliente SSE sobre fetch: /chat/stream y /chat/resume son POST, así que EventSource no sirve.
import { ErrorApi, MENSAJE_SIN_API, obtenerFetch } from './cliente'
import type { EventoSSE, PeticionChat, PeticionResume } from './tipos'

/** Parte un flujo text/event-stream en mensajes { event, data } (spec WHATWG, sin id/retry). */
export async function* leerSSE(cuerpo: ReadableStream<Uint8Array>, signal?: AbortSignal) {
  const lector = cuerpo.getReader()
  const decodificador = new TextDecoder()
  let resto = ''
  const cancelar = () => void lector.cancel().catch(() => {})
  signal?.addEventListener('abort', cancelar, { once: true })
  try {
    while (true) {
      const { value, done } = await lector.read()
      if (done) break
      resto += decodificador.decode(value, { stream: true })
      // Los mensajes se separan con una línea en blanco (\n\n, \r\n\r\n o \r\r).
      const partes = resto.split(/\r\n\r\n|\n\n|\r\r/)
      resto = partes.pop() ?? ''
      for (const bloque of partes) {
        const msg = parsearBloque(bloque)
        if (msg) yield msg
      }
    }
    const ultimo = parsearBloque(resto)
    if (ultimo) yield ultimo
  } finally {
    signal?.removeEventListener('abort', cancelar)
    lector.releaseLock()
  }
}

function parsearBloque(bloque: string): { event: string; data: string } | null {
  let event = 'message'
  const datos: string[] = []
  for (const linea of bloque.split(/\r\n|\n|\r/)) {
    if (!linea || linea.startsWith(':')) continue
    const i = linea.indexOf(':')
    const campo = i === -1 ? linea : linea.slice(0, i)
    let valor = i === -1 ? '' : linea.slice(i + 1)
    if (valor.startsWith(' ')) valor = valor.slice(1)
    if (campo === 'event') event = valor
    else if (campo === 'data') datos.push(valor)
  }
  if (datos.length === 0) return null
  return { event, data: datos.join('\n') }
}

async function abrir(
  ruta: '/chat/stream' | '/chat/resume',
  cuerpo: PeticionChat | PeticionResume,
  alEvento: (e: EventoSSE) => void,
  signal?: AbortSignal,
): Promise<void> {
  const f = await obtenerFetch()
  let r: Response
  try {
    r = await f(ruta, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(cuerpo),
      signal,
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') return
    throw new ErrorApi(MENSAJE_SIN_API, null, true)
  }
  if (!r.ok || !r.body) {
    let detalle = r.statusText
    try {
      detalle = JSON.stringify(await r.json())
    } catch {
      /* sin cuerpo JSON */
    }
    throw new ErrorApi(`La API respondió ${r.status} en ${ruta}: ${detalle}`, r.status)
  }
  for await (const { event, data } of leerSSE(r.body, signal)) {
    let datos: unknown
    try {
      datos = JSON.parse(data)
    } catch {
      console.warn('[sse] data no es JSON', event, data)
      continue
    }
    alEvento({ event, data: datos } as EventoSSE)
  }
}

export const chat = {
  stream: (p: PeticionChat, alEvento: (e: EventoSSE) => void, signal?: AbortSignal) =>
    abrir('/chat/stream', p, alEvento, signal),
  resume: (p: PeticionResume, alEvento: (e: EventoSSE) => void, signal?: AbortSignal) =>
    abrir('/chat/resume', p, alEvento, signal),
}
