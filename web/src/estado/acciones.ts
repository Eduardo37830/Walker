// Acciones REST que cambian el canon fuera del chat (siempre con confirmación explícita).
import { create } from 'zustand'
import { api } from '../api/cliente'
import { invalidarCanon } from '../api/consultas'
import { useAvisos } from './avisos'
import { useEfectos } from './efectos'
import { useSesion } from './sesion'

interface Pedido {
  titulo: string
  descripcion: string
  boton: string
  accion: () => Promise<void>
}

interface Confirmar {
  pedido: Pedido | null
  pedir: (p: Pedido) => void
  cerrar: () => void
}

export const useConfirmar = create<Confirmar>((set) => ({
  pedido: null,
  pedir: (pedido) => set({ pedido }),
  cerrar: () => set({ pedido: null }),
}))

export async function restaurar(snapshotId: string, nombre: string) {
  const { mundoId, rama } = useSesion.getState()
  if (!mundoId) return
  try {
    const r = await api.restaurar(mundoId, rama, snapshotId)
    invalidarCanon(mundoId)
    useEfectos.setState({ tocados: [], fantasmas: [], entintados: [] })
    useAvisos.getState().avisar({
      texto: `Canon restaurado a «${nombre}» · respaldo «${r.respaldo.nombre}» guardado`,
      tono: 'info',
      deshacer: { snapshotId: r.respaldo.snapshot_id, nombre: r.respaldo.nombre },
      duracion: 14_000,
    })
  } catch (e) {
    useAvisos.getState().avisar({ texto: (e as Error).message, tono: 'error' })
  }
}

/** Restaurar es una aprobación humana: siempre pasa por el diálogo de confirmación. */
export function pedirRestaurar(snapshotId: string, nombre: string) {
  useConfirmar.getState().pedir({
    titulo: `¿Restaurar «${nombre}»?`,
    descripcion:
      'El canon de esta rama volverá a ese punto. Antes guardo un respaldo del estado actual, así que podrás deshacerlo.',
    boton: 'Restaurar',
    accion: () => restaurar(snapshotId, nombre),
  })
}
