// Estado global mínimo de la interfaz: mundo, rama, vista, año del cursor, selección y movimiento.
import { create } from 'zustand'

export type Vista =
  | 'grafo'
  | 'cronologia'
  | 'atlas'
  | 'historial'
  | 'genesis'
  | 'salud'
  | 'leyes'
  | 'ontologia'
  | 'evaluacion'

export type Movimiento = 'pleno' | 'sobrio'

interface Sesion {
  mundoId: string | null
  rama: string
  vista: Vista
  /** Año del cursor del cronoscopio: gobierna grafo e inspector. */
  anio: number | null
  reproduciendo: boolean
  velocidad: number // años por segundo
  entidadId: string | null
  leyId: string | null
  /** Entidades iluminadas por el último `contexto` (consultar). */
  iluminadas: string[]
  movimiento: Movimiento
  cajon: 'conversacion' | 'inspector' | null
  paletaAbierta: boolean
  borradorChat: string

  elegirMundo: (id: string | null) => void
  elegirRama: (r: string) => void
  verVista: (v: Vista) => void
  fijarAnio: (a: number | null) => void
  reproducir: (on: boolean) => void
  fijarVelocidad: (v: number) => void
  seleccionar: (id: string | null) => void
  seleccionarLey: (id: string | null) => void
  iluminar: (ids: string[]) => void
  fijarMovimiento: (m: Movimiento) => void
  abrirCajon: (c: Sesion['cajon']) => void
  abrirPaleta: (on: boolean) => void
  fijarBorrador: (t: string) => void
}

const reducido =
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
const guardado = typeof localStorage !== 'undefined' ? localStorage.getItem('walker.movimiento') : null

export const useSesion = create<Sesion>((set) => ({
  mundoId: typeof localStorage !== 'undefined' ? localStorage.getItem('walker.mundo') : null,
  rama: 'canon',
  vista: 'grafo',
  anio: null,
  reproduciendo: false,
  velocidad: 12,
  entidadId: null,
  leyId: null,
  iluminadas: [],
  movimiento: guardado === 'pleno' || guardado === 'sobrio' ? guardado : reducido ? 'sobrio' : 'pleno',
  cajon: null,
  paletaAbierta: false,
  borradorChat: '',

  elegirMundo: (id) => {
    if (id) localStorage.setItem('walker.mundo', id)
    else localStorage.removeItem('walker.mundo')
    set({ mundoId: id, rama: 'canon', anio: null, entidadId: null, leyId: null, iluminadas: [] })
  },
  elegirRama: (rama) => set({ rama }),
  verVista: (vista) => set({ vista }),
  fijarAnio: (anio) => set({ anio: anio === null ? null : Math.round(anio) }),
  reproducir: (reproduciendo) => set({ reproduciendo }),
  fijarVelocidad: (velocidad) => set({ velocidad }),
  seleccionar: (entidadId) => set({ entidadId }),
  seleccionarLey: (leyId) => set({ leyId }),
  iluminar: (iluminadas) => set({ iluminadas }),
  fijarMovimiento: (movimiento) => {
    localStorage.setItem('walker.movimiento', movimiento)
    set({ movimiento })
  },
  abrirCajon: (cajon) => set({ cajon }),
  abrirPaleta: (paletaAbierta) => set({ paletaAbierta }),
  fijarBorrador: (borradorChat) => set({ borradorChat }),
}))

export const esSobrio = () => useSesion.getState().movimiento === 'sobrio'
