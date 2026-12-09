// «Todo es enlazable» (§14.4): una cita, un nodo, un evento o un hallazgo seleccionan la entidad
// en todas las vistas y mueven el cursor al año relevante.
import { api } from '../api/cliente'
import { queryClient } from '../api/consultas'
import type { Entidad, Grafo, HechoFicha } from '../api/tipos'
import { useAvisos } from '../estado/avisos'
import { useSesion } from '../estado/sesion'

function buscarEntidad(id: string): Pick<Entidad, 'nace_en' | 'muere_en'> | null {
  for (const [, data] of queryClient.getQueriesData<Grafo>({ queryKey: ['grafo'] })) {
    const n = data?.nodos.find((x) => x.id === id)
    if (n) return n
  }
  for (const [, data] of queryClient.getQueriesData<Entidad[]>({ queryKey: ['entidades'] })) {
    const e = data?.find((x) => x.id === id)
    if (e) return e
  }
  return null
}

function abrirInspectorSiAngosto() {
  if (window.matchMedia('(max-width: 1279px)').matches) useSesion.getState().abrirCajon('inspector')
}

export function irAEntidad(id: string, anio?: number | null) {
  const s = useSesion.getState()
  s.seleccionar(id)
  if (anio !== undefined && anio !== null) s.fijarAnio(anio)
  else {
    const e = buscarEntidad(id)
    const a = s.anio
    if (e && a !== null) {
      if (e.nace_en !== null && a < e.nace_en) s.fijarAnio(e.nace_en)
      else if (e.muere_en !== null && a > e.muere_en) s.fijarAnio(e.muere_en)
    }
  }
  abrirInspectorSiAngosto()
}

export function irALey(id: string) {
  const s = useSesion.getState()
  s.seleccionarLey(id)
  s.verVista('leyes')
}

/** Resuelve una cita [H:id] con GET /hechos/{id} y lleva al sujeto en el año en que empieza a valer. */
export async function irAHecho(id: string) {
  const { mundoId, rama } = useSesion.getState()
  if (!mundoId) return
  let h: HechoFicha
  try {
    h = await queryClient.fetchQuery({
      queryKey: ['hecho', mundoId, rama, id],
      queryFn: () => api.hecho(mundoId, rama, id, null),
      staleTime: 30_000,
    })
  } catch (e) {
    const estado = (e as { estado?: number | null }).estado
    useAvisos.getState().avisar({
      texto: estado === 404 ? `El hecho ${id} ya no existe en este canon.` : `No pude abrir el hecho ${id}: ${(e as Error).message}`,
      tono: 'error',
    })
    return
  }
  irAEntidad(h.sujeto_id, h.valido_desde ?? undefined)
}
