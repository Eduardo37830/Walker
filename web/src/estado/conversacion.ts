// Conversación, pista de agentes e interrupt pendiente. El despachador traduce cada evento SSE
// a cambios de estado y coreografías; nada se mueve sin un evento real.
import { create } from 'zustand'
import { api, ErrorApi } from '../api/cliente'
import { invalidarCanon, queryClient } from '../api/consultas'
import { chat } from '../api/sse'
import type { AccionResume, Cita, DatosAplicado, DatosInterrupt, EventoSSE, Hallazgo } from '../api/tipos'
import { useAvisos } from './avisos'
import { useEfectos } from './efectos'
import { useSesion } from './sesion'
import { useSigilo } from './sigilo'

export interface Mensaje {
  id: number
  rol: 'usuario' | 'walker'
  texto: string
  citas: Cita[]
  enCurso: boolean
  error?: string
  genesis?: boolean
}

export interface Paso {
  clave: number
  nodo: string
  estado: 'activo' | 'ok' | 'error'
  ms: number | null
  notas: string[]
}

interface Conversacion {
  mensajes: Mensaje[]
  pasos: Paso[]
  hallazgos: Hallazgo[]
  intencion: string | null
  threadId: string | null
  transmitiendo: boolean
  interrupt: DatosInterrupt | null
  hojaAbierta: boolean
  abrirHoja: (on: boolean) => void
  vaciar: () => void
}

export const useConversacion = create<Conversacion>((set) => ({
  mensajes: [],
  pasos: [],
  hallazgos: [],
  intencion: null,
  threadId: null,
  transmitiendo: false,
  interrupt: null,
  hojaAbierta: false,
  abrirHoja: (hojaAbierta) => set({ hojaAbierta }),
  vaciar: () => {
    hiloDe = null
    set({ mensajes: [], pasos: [], hallazgos: [], threadId: null, interrupt: null, intencion: null })
  },
}))

let nMsg = 0
let nPaso = 0
let mensajeWalker: number | null = null
let controlador: AbortController | null = null
let esGenesis = false
/** Mundo y rama del hilo actual: un hilo nuevo al cambiar cualquiera de los dos (docs/api.md, «Hilos»). */
let hiloDe: string | null = null

const C = () => useConversacion.getState()
const setC = (p: Partial<Conversacion>) => useConversacion.setState(p)

function actualizarMensaje(id: number, f: (m: Mensaje) => Partial<Mensaje>) {
  setC({ mensajes: C().mensajes.map((m) => (m.id === id ? { ...m, ...f(m) } : m)) })
}

function asegurarMensajeWalker(): number {
  if (mensajeWalker === null) {
    mensajeWalker = ++nMsg
    setC({ mensajes: [...C().mensajes, { id: mensajeWalker, rol: 'walker', texto: '', citas: [], enCurso: true, genesis: esGenesis }] })
  }
  return mensajeWalker
}

function pasoDe(nodo: string): Paso | undefined {
  return [...C().pasos].reverse().find((p) => p.nodo === nodo)
}

async function alAplicar(d: DatosAplicado) {
  const sesion = useSesion.getState()
  useEfectos.getState().aplicar(d.ids_tocados)
  if (esGenesis || d.mundo_id !== sesion.mundoId) {
    // Génesis: el mundo creado llega en aplicado.mundo_id. El hilo de Génesis no sirve para el mundo nuevo.
    const mundos = await queryClient.fetchQuery({ queryKey: ['mundos'], queryFn: api.mundos, staleTime: 0 })
    const nuevo = mundos.find((m) => m.id === d.mundo_id)
    sesion.elegirMundo(d.mundo_id)
    sesion.verVista('grafo')
    setC({ threadId: null })
    hiloDe = null
    useAvisos.getState().avisar({ texto: `Mundo «${nuevo?.nombre ?? d.mundo_id}» creado.`, tono: 'info' })
    invalidarCanon(d.mundo_id)
    return
  }
  invalidarCanon(sesion.mundoId)
  if (!d.snapshot_id) {
    useAvisos.getState().avisar({ texto: 'Cambios aplicados.', tono: 'info' })
    return
  }
  const nombre = d.snapshot_nombre ?? d.snapshot_id
  useAvisos.getState().avisar({
    texto: `Cambios aplicados · snapshot «${nombre}» creado`,
    tono: 'info',
    deshacer: { snapshotId: d.snapshot_id, nombre },
    duracion: 14_000,
  })
}

export function despachar(ev: EventoSSE) {
  const sig = useSigilo.getState()
  const fx = useEfectos.getState()
  const sesion = useSesion.getState()
  switch (ev.event) {
    case 'inicio':
      if (!esGenesis) {
        setC({ threadId: ev.data.thread_id })
        hiloDe = `${ev.data.mundo_id}|${ev.data.rama}`
      }
      break
    case 'nodo_inicio':
      setC({ pasos: [...C().pasos, { clave: ++nPaso, nodo: ev.data.nodo, estado: 'activo', ms: null, notas: [] }] })
      sig.nodoInicio(ev.data.nodo)
      break
    case 'nodo_fin': {
      const p = pasoDe(ev.data.nodo)
      if (p)
        setC({
          pasos: C().pasos.map((x) =>
            x.clave === p.clave ? { ...x, estado: ev.data.ok ? 'ok' : 'error', ms: ev.data.ms } : x,
          ),
        })
      sig.nodoFin(ev.data.nodo)
      break
    }
    case 'nota': {
      const p = pasoDe(ev.data.nodo)
      if (p) setC({ pasos: C().pasos.map((x) => (x.clave === p.clave ? { ...x, notas: [...x.notas, ev.data.texto] } : x)) })
      else setC({ pasos: [...C().pasos, { clave: ++nPaso, nodo: ev.data.nodo, estado: 'ok', ms: null, notas: [ev.data.texto] }] })
      break
    }
    case 'intencion':
      setC({ intencion: ev.data.intencion })
      sig.intencion(ev.data.intencion)
      break
    case 'contexto':
      sesion.iluminar(ev.data.ids)
      if (ev.data.anio !== null) sesion.fijarAnio(ev.data.anio)
      fx.disparar({ tipo: 'contexto', ids: ev.data.ids })
      break
    case 'propuesta':
      fx.proponer(ev.data.efectos)
      break
    case 'hallazgo':
      setC({ hallazgos: [...C().hallazgos, ev.data] })
      fx.disparar({ tipo: 'temblor', ids: ev.data.afecta })
      if (ev.data.severidad === 'error') sig.alerta()
      break
    case 'consecuencias':
      fx.disparar({ tipo: 'onda', origen: ev.data.origen, afectados: ev.data.afectados })
      break
    case 'interrupt':
      setC({ interrupt: ev.data, hojaAbierta: true })
      sig.esperar(true)
      useAvisos.getState().anunciar(`Propuesta pendiente: ${ev.data.resumen}. Revisa la hoja de cambios.`)
      break
    case 'aplicado':
      void alAplicar(ev.data)
      break
    case 'token': {
      const id = asegurarMensajeWalker()
      actualizarMensaje(id, (m) => ({ texto: m.texto + ev.data.texto }))
      break
    }
    case 'respuesta': {
      const id = asegurarMensajeWalker()
      actualizarMensaje(id, () => ({ texto: ev.data.texto, citas: ev.data.citas, enCurso: false }))
      useAvisos.getState().anunciar('Walker respondió.')
      break
    }
    case 'error': {
      // Fallo al aplicar: el canon no cambió, así que los fantasmas se retiran sin entintarse.
      if (ev.data.nodo === 'aplicar') fx.limpiarFantasmas()
      const id = asegurarMensajeWalker()
      actualizarMensaje(id, () => ({ error: ev.data.mensaje, enCurso: false }))
      sig.alerta()
      useAvisos.getState().anunciar(`Error: ${ev.data.mensaje}`)
      break
    }
    case 'fin':
      if (ev.data.estado === 'completo') {
        sig.terminar()
        sig.esperar(false)
        // Una propuesta que no llegó a aprobación (p. ej. bloqueada por una ley) se desvanece.
        if (!C().interrupt) setTimeout(() => useEfectos.getState().limpiarFantasmas(), 900)
      }
      break
  }
}

async function correr(f: (signal: AbortSignal) => Promise<void>) {
  controlador?.abort()
  controlador = new AbortController()
  setC({ transmitiendo: true })
  try {
    await f(controlador.signal)
    useSigilo.getState().conexion(true)
  } catch (e) {
    const err = e as ErrorApi
    const id = asegurarMensajeWalker()
    actualizarMensaje(id, () => ({ error: err.message, enCurso: false }))
    if (err instanceof ErrorApi && err.sinConexion) useSigilo.getState().conexion(false)
    else useSigilo.getState().alerta()
    useAvisos.getState().avisar({ texto: err.message, tono: 'error' })
  } finally {
    if (mensajeWalker !== null) actualizarMensaje(mensajeWalker, () => ({ enCurso: false }))
    mensajeWalker = null
    controlador = null
    setC({ transmitiendo: false })
    const sig = useSigilo.getState()
    if (sig.activos.length) sig.terminar()
  }
}

export function enviar(texto: string, opciones: { genesis?: boolean } = {}) {
  const t = texto.trim()
  if (!t || C().transmitiendo) return
  const sesion = useSesion.getState()
  esGenesis = !!opciones.genesis || !sesion.mundoId
  setC({
    mensajes: [...C().mensajes, { id: ++nMsg, rol: 'usuario', texto: t, citas: [], enCurso: false, genesis: esGenesis }],
    pasos: [],
    hallazgos: [],
    intencion: null,
  })
  useEfectos.getState().limpiarFantasmas()
  sesion.iluminar([])
  mensajeWalker = null
  const mismoHilo = !esGenesis && hiloDe === `${sesion.mundoId}|${sesion.rama}`
  const threadId = mismoHilo ? (C().threadId ?? undefined) : undefined
  void correr((signal) =>
    chat.stream(
      { mundo_id: esGenesis ? null : sesion.mundoId, rama: sesion.rama, thread_id: threadId, mensaje: t },
      despachar,
      signal,
    ),
  )
}

export function resolver(accion: AccionResume, nota?: string, descartadas: number[] = []) {
  const it = C().interrupt
  if (!it || C().transmitiendo) return
  setC({ interrupt: null, hojaAbierta: false, pasos: C().pasos, hallazgos: accion === 'editar' ? [] : C().hallazgos })
  useSigilo.getState().esperar(false)
  if (accion === 'rechazar') useEfectos.getState().limpiarFantasmas()
  mensajeWalker = null
  void correr((signal) =>
    chat.resume(
      {
        thread_id: it.thread_id,
        accion,
        nota: nota?.trim() || undefined,
        consecuencias_descartadas: descartadas.length ? descartadas : undefined,
      },
      despachar,
      signal,
    ),
  )
}

export function detener() {
  controlador?.abort()
}
