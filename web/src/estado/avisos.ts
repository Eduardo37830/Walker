// Región aria-live y avisos (toasts) de la interfaz.
import { create } from 'zustand'

export interface Aviso {
  id: number
  texto: string
  tono: 'info' | 'error'
  /** Snapshot a restaurar con «Deshacer» (siempre pide confirmación). */
  deshacer?: { snapshotId: string; nombre: string }
  duracion?: number
}

interface Avisos {
  anuncio: string
  avisos: Aviso[]
  anunciar: (t: string) => void
  avisar: (a: Omit<Aviso, 'id'>) => number
  cerrar: (id: number) => void
}

let n = 0

export const useAvisos = create<Avisos>((set, get) => ({
  anuncio: '',
  avisos: [],
  anunciar: (anuncio) => {
    // Vaciar y volver a escribir para que el lector repita mensajes iguales.
    set({ anuncio: '' })
    queueMicrotask(() => set({ anuncio }))
  },
  avisar: (a) => {
    const id = ++n
    set({ avisos: [...get().avisos.slice(-3), { ...a, id }] })
    get().anunciar(a.texto)
    return id
  },
  cerrar: (id) => set({ avisos: get().avisos.filter((a) => a.id !== id) }),
}))
