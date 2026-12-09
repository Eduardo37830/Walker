// Hooks de TanStack Query sobre el cliente REST. Las claves empiezan por el nombre del recurso
// para poder invalidar exactamente lo que pide docs/api.md tras `aplicado`.
import { keepPreviousData, QueryClient, useQuery } from '@tanstack/react-query'
import { useSesion } from '../estado/sesion'
import { api, ErrorApi } from './cliente'
import type { Grafo } from './tipos'

export const queryClient = new QueryClient({
  defaultOptions: {
    // Un 4xx no mejora al reintentar (p. ej. 404 de una entidad o un hecho que ya no existe).
    queries: {
      staleTime: 30_000,
      retry: (n, e) => {
        const estado = e instanceof ErrorApi ? e.estado : null
        return n < 1 && !(estado !== null && estado < 500)
      },
      refetchOnWindowFocus: false,
    },
  },
})

/** Invalida lo que docs/api.md manda tras `aplicado` (y tras restaurar). */
export function invalidarCanon(mundoId: string | null) {
  for (const k of ['grafo', 'entidades', 'ficha', 'hecho', 'linea_tiempo', 'hallazgos', 'snapshots', 'leyes', 'ontologia'])
    void queryClient.invalidateQueries({ queryKey: [k] })
  void queryClient.invalidateQueries({ queryKey: ['mundos'] })
  if (mundoId) void queryClient.invalidateQueries({ queryKey: ['mundo', mundoId] })
}

const useMR = () => {
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  return { mundoId, rama }
}

export const useSalud = () =>
  useQuery({ queryKey: ['salud'], queryFn: api.salud, refetchInterval: 15_000, retry: 0, staleTime: 5_000 })

export const usePaquetes = () => useQuery({ queryKey: ['paquetes'], queryFn: api.paquetes, staleTime: Infinity })

export const useMundos = () => useQuery({ queryKey: ['mundos'], queryFn: api.mundos })

export function useMundo() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['mundo', mundoId, rama],
    queryFn: () => api.mundo(mundoId!, rama),
    enabled: !!mundoId,
  })
}

export function useOntologia() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['ontologia', mundoId, rama],
    queryFn: () => api.ontologia(mundoId!, rama),
    enabled: !!mundoId,
  })
}

/**
 * El grafo de la API incluye eventos y eras (docs/api.md, «Grafo»). El lienzo muestra entidades:
 * los eventos viven en el cronoscopio. Se filtra con `select`, así la caché conserva todos los nodos
 * (los chips [E:evento] siguen resolviendo su nombre).
 */
export const RAICES_FUERA_DEL_GRAFO = new Set(['evento', 'era'])
function soloEntidades(g: Grafo): Grafo {
  const fuera = new Set(g.nodos.filter((n) => RAICES_FUERA_DEL_GRAFO.has(n.raiz)).map((n) => n.id))
  if (fuera.size === 0) return g
  return {
    ...g,
    nodos: g.nodos.filter((n) => !fuera.has(n.id)),
    aristas: g.aristas.filter((a) => !fuera.has(a.fuente) && !fuera.has(a.destino)),
  }
}

/** Grafo completo (sin año): fija posiciones estables entre años. */
export function useGrafoCompleto() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['grafo', mundoId, rama, 'todo'],
    queryFn: () => api.grafo(mundoId!, rama, null),
    enabled: !!mundoId,
    select: soloEntidades,
  })
}

/** Grafo en un año: `vivo` y `vigente`. */
export function useGrafoAnio(anio: number | null) {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['grafo', mundoId, rama, anio],
    queryFn: () => api.grafo(mundoId!, rama, anio),
    enabled: !!mundoId && anio !== null,
    select: soloEntidades,
    placeholderData: keepPreviousData,
    staleTime: 60_000,
  })
}

export function useEntidades(tipo?: string | null, q?: string | null) {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['entidades', mundoId, rama, tipo ?? null, q ?? null],
    queryFn: () => api.entidades(mundoId!, rama, tipo, q),
    enabled: !!mundoId,
    placeholderData: keepPreviousData,
  })
}

export function useFicha(id: string | null, anio: number | null) {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['ficha', mundoId, rama, id, anio],
    queryFn: () => api.ficha(mundoId!, rama, id!, anio),
    enabled: !!mundoId && !!id,
    placeholderData: (prev) => (prev?.entidad.id === id ? prev : undefined),
  })
}

export function useLineaTiempo() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['linea_tiempo', mundoId, rama],
    queryFn: () => api.lineaTiempo(mundoId!, rama),
    enabled: !!mundoId,
  })
}

export function useLeyes() {
  const { mundoId, rama } = useMR()
  return useQuery({ queryKey: ['leyes', mundoId, rama], queryFn: () => api.leyes(mundoId!, rama), enabled: !!mundoId })
}

export function useHallazgos() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['hallazgos', mundoId, rama],
    queryFn: () => api.hallazgos(mundoId!, rama),
    enabled: !!mundoId,
  })
}

export function useSnapshots() {
  const { mundoId, rama } = useMR()
  return useQuery({
    queryKey: ['snapshots', mundoId, rama],
    queryFn: () => api.snapshots(mundoId!, rama),
    enabled: !!mundoId,
  })
}

export function useRamas() {
  const { mundoId } = useMR()
  return useQuery({ queryKey: ['ramas', mundoId], queryFn: () => api.ramas(mundoId!), enabled: !!mundoId })
}

export const useEval = () => useQuery({ queryKey: ['eval'], queryFn: api.evalUltimo })
