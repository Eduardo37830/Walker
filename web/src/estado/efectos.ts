// Coreografías visibles en grafo y cronoscopio. Cada una nace de un evento SSE real.
import { create } from 'zustand'
import type { Efecto } from '../api/tipos'

export type Coreografia =
  | { clave: number; tipo: 'onda'; origen: string; afectados: { id: string; profundidad: number }[] }
  | { clave: number; tipo: 'temblor'; ids: string[] }
  | { clave: number; tipo: 'entintar'; ids: string[] }
  | { clave: number; tipo: 'contexto'; ids: string[] }

export interface Fantasma {
  /** id del objetivo (entidad, evento o hecho) */
  id: string
  tipo_objeto: string
  operacion: string
  /** entidades existentes con las que se conecta (para ubicarlo en el grafo) */
  vecinos: string[]
  nombre: string
  anio: number | null
  escala: string | null
}

interface Efectos {
  fantasmas: Fantasma[]
  /** Fantasmas recién aprobados: se dibujan entintados un instante antes de desaparecer. */
  entintados: Fantasma[]
  coreos: Coreografia[]
  /** ids tocados por el último cambio aplicado (resaltado en el grafo) */
  tocados: string[]
  proponer: (efectos: Efecto[]) => void
  limpiarFantasmas: () => void
  disparar: (c: Omit<Coreografia, 'clave'> & Record<string, unknown>) => void
  terminar: (clave: number) => void
  aplicar: (ids: string[]) => void
}

let clave = 0

const str = (x: unknown) => (typeof x === 'string' ? x : null)

export function fantasmasDe(efectos: Efecto[]): Fantasma[] {
  return efectos.map((e) => {
    const d = (e.despues ?? e.antes ?? {}) as Record<string, unknown>
    const vecinos = new Set<string>()
    for (const k of ['lugar_id', 'sujeto_id', 'objeto_id']) {
      const v = str(d[k])
      if (v) vecinos.add(v)
    }
    if (Array.isArray(d.participantes))
      for (const p of d.participantes as { entidad_id?: string }[]) if (p.entidad_id) vecinos.add(p.entidad_id)
    const anio = typeof d.anio_inicio === 'number' ? d.anio_inicio : typeof d.valido_desde === 'number' ? d.valido_desde : typeof d.muere_en === 'number' ? d.muere_en : null
    return {
      id: e.objetivo,
      tipo_objeto: e.tipo_objeto,
      operacion: e.operacion,
      vecinos: [...vecinos],
      nombre: str(d.nombre) ?? e.objetivo,
      anio,
      escala: str(d.escala),
    }
  })
}

export const useEfectos = create<Efectos>((set, get) => ({
  fantasmas: [],
  entintados: [],
  coreos: [],
  tocados: [],
  proponer: (efectos) => set({ fantasmas: fantasmasDe(efectos), entintados: [] }),
  limpiarFantasmas: () => set({ fantasmas: [] }),
  disparar: (c) => set({ coreos: [...get().coreos, { ...c, clave: ++clave } as Coreografia] }),
  terminar: (k) => set({ coreos: get().coreos.filter((c) => c.clave !== k) }),
  aplicar: (ids) => {
    const entintados = get().fantasmas
    set({ entintados, fantasmas: [], tocados: ids })
    get().disparar({ tipo: 'entintar', ids })
    setTimeout(() => set({ entintados: [] }), 1400)
  },
}))
