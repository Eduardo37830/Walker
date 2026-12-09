// Máquina de estados del sigilo de Walker (WALKER.md §14.6), alimentada SOLO por eventos SSE reales
// (más la escritura del usuario para «escuchando» y /salud para «desconectado»).
import { create } from 'zustand'

export type EstadoSigilo =
  | 'reposo'
  | 'escuchando'
  | 'pensando'
  | 'construyendo'
  | 'verificando'
  | 'paralelo'
  | 'esperando'
  | 'entintando'
  | 'alerta'
  | 'desconectado'

export const DESCRIPCION_SIGILO: Record<EstadoSigilo, string> = {
  reposo: 'Walker en reposo',
  escuchando: 'Walker te escucha',
  pensando: 'Walker está pensando',
  construyendo: 'Walker está construyendo',
  verificando: 'Walker está verificando',
  paralelo: 'Walker trabaja en paralelo',
  esperando: 'Walker espera tu decisión',
  entintando: 'Walker está entintando el canon',
  alerta: 'Walker encontró un error',
  desconectado: 'Walker está desconectado',
}

const CONSTRUYEN = new Set(['arquitecto', 'arquitecto_lote', 'genesis', 'ontologo', 'consolidar', 'cronista', 'ramificar'])
const VERIFICAN = new Set(['legislador', 'historiador', 'guardian'])

/** Hacia qué vista mira la aguja según la intención (grados). */
export const ORIENTACION: Record<string, number> = {
  consultar: -35,
  crear: 0,
  modificar: 20,
  genesis: 60,
  snapshot: 110,
  restaurar: 110,
}

interface Sigilo {
  estado: EstadoSigilo
  activos: string[]
  orientacion: number
  tics: number
  desconectado: boolean
  esperando: boolean
  alertaHasta: number

  nodoInicio: (n: string) => void
  nodoFin: (n: string) => void
  intencion: (i: string) => void
  alerta: () => void
  esperar: (on: boolean) => void
  tecla: () => void
  terminar: () => void
  conexion: (ok: boolean) => void
}

function derivar(s: Pick<Sigilo, 'activos' | 'desconectado' | 'esperando' | 'alertaHasta'>): EstadoSigilo {
  if (s.desconectado) return 'desconectado'
  if (s.alertaHasta > Date.now()) return 'alerta'
  if (s.esperando) return 'esperando'
  const a = s.activos.filter((n) => n !== 'aprobar')
  if (a.length > 1) return 'paralelo'
  const n = a[0]
  if (!n) return 'reposo'
  if (n === 'aplicar' || n === 'snapshot_auto') return 'entintando'
  if (CONSTRUYEN.has(n)) return 'construyendo'
  if (VERIFICAN.has(n)) return 'verificando'
  return 'pensando'
}

export const useSigilo = create<Sigilo>((set, get) => ({
  estado: 'reposo',
  activos: [],
  orientacion: 0,
  tics: 0,
  desconectado: false,
  esperando: false,
  alertaHasta: 0,

  nodoInicio: (n) => {
    const activos = [...get().activos.filter((x) => x !== n), n]
    set({ activos, esperando: false, estado: derivar({ ...get(), activos, esperando: false }) })
  },
  nodoFin: (n) => {
    const activos = get().activos.filter((x) => x !== n)
    set({ activos, estado: derivar({ ...get(), activos }) })
  },
  intencion: (i) => set({ orientacion: ORIENTACION[i] ?? 0 }),
  alerta: () => {
    const alertaHasta = Date.now() + 900
    set({ alertaHasta, estado: 'alerta' })
    setTimeout(() => set({ estado: derivar(get()) }), 920)
  },
  esperar: (esperando) => set({ esperando, estado: derivar({ ...get(), esperando }) }),
  tecla: () => {
    const s = get()
    if (s.activos.length || s.esperando || s.desconectado) return
    set({ tics: s.tics + 1, estado: 'escuchando' })
    clearTimeout(temporizador)
    temporizador = setTimeout(() => {
      if (get().estado === 'escuchando') set({ estado: derivar(get()) })
    }, 1600)
  },
  terminar: () => set({ activos: [], estado: derivar({ ...get(), activos: [] }) }),
  conexion: (ok) => set({ desconectado: !ok, estado: derivar({ ...get(), desconectado: !ok }) }),
}))

let temporizador: ReturnType<typeof setTimeout> | undefined
