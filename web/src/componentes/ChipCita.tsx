import { useQueryClient } from '@tanstack/react-query'
import type { Cita, Entidad, Grafo } from '../api/tipos'
import { useSesion } from '../estado/sesion'
import { irAEntidad, irAHecho, irALey } from '../lib/navegar'
import { useTipos } from '../lib/ontologia'
import { Glifo } from './Glifo'

function useNombre(id: string): { nombre: string; tipo: string | null } {
  const qc = useQueryClient()
  for (const [, g] of qc.getQueriesData<Grafo>({ queryKey: ['grafo'] })) {
    const n = g?.nodos.find((x) => x.id === id)
    if (n) return { nombre: n.nombre, tipo: n.tipo }
  }
  for (const [, l] of qc.getQueriesData<Entidad[]>({ queryKey: ['entidades'] })) {
    const e = l?.find((x) => x.id === id)
    if (e) return { nombre: e.nombre, tipo: e.tipo }
  }
  return { nombre: id, tipo: null }
}

/** Chip clicable para [E:id], [H:id] y [L:id]: selecciona en todas las vistas. */
export function ChipCita({ cita }: { cita: Cita }) {
  const { nombre, tipo } = useNombre(cita.id)
  const { color, raizDe } = useTipos()
  const seleccionada = useSesion((s) => (cita.tipo === 'E' ? s.entidadId === cita.id : cita.tipo === 'L' ? s.leyId === cita.id : false))
  const alPulsar = () => {
    if (cita.tipo === 'E') irAEntidad(cita.id)
    else if (cita.tipo === 'L') irALey(cita.id)
    else void irAHecho(cita.id)
  }
  const etiqueta = cita.tipo === 'E' ? nombre : cita.id
  const c = cita.tipo === 'E' && tipo ? color(tipo) : undefined
  return (
    <button
      type="button"
      onClick={alPulsar}
      aria-pressed={seleccionada}
      title={cita.tipo === 'E' ? `Entidad ${cita.id}` : cita.tipo === 'H' ? `Hecho ${cita.id}` : `Ley ${cita.id}`}
      className={`mx-0.5 inline-flex translate-y-[-1px] items-center gap-1 rounded-plano px-1.5 py-[1px] align-baseline font-ui text-xs leading-tight transition-colors duration-150 ${
        seleccionada ? 'bg-tiza text-hondo' : 'bg-realce text-tiza hover:bg-cian hover:text-hondo'
      }`}
      style={c && !seleccionada ? { boxShadow: `inset 2px 0 0 ${c}` } : undefined}
    >
      {cita.tipo === 'E' && tipo ? (
        <Glifo raiz={raizDe(tipo)} color={seleccionada ? 'currentColor' : c} tamano={11} />
      ) : (
        <span className="mono text-2xs opacity-80">{cita.tipo}</span>
      )}
      <span className={cita.tipo === 'E' ? '' : 'mono'}>{etiqueta}</span>
    </button>
  )
}
