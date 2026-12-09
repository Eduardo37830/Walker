import { useMemo } from 'react'
import { useOntologia } from '../api/consultas'
import type { TipoEntidad } from '../api/tipos'
import { paletaDeTipos } from './colores'

/** Paleta de tipos + mapa tipo→TipoEntidad del mundo actual. */
export function useTipos() {
  const { data } = useOntologia()
  return useMemo(() => {
    const porId = new Map<string, TipoEntidad>((data?.tipos ?? []).map((t) => [t.id, t]))
    const paleta = paletaDeTipos(data?.tipos)
    return {
      tipos: data?.tipos ?? [],
      porId,
      raizDe: (tipo: string) => porId.get(tipo)?.raiz ?? tipo,
      color: paleta.color,
      cargada: !!data,
    }
  }, [data])
}

export function humanizar(clave: string): string {
  const s = clave.replace(/_/g, ' ')
  return s.charAt(0).toUpperCase() + s.slice(1)
}
