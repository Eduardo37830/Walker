// Atlas: todas las entidades en una tabla filtrable por tipo. Con un tipo elegido, las columnas
// salen de su esquema_atributos.
import { useMemo, useState } from 'react'
import { useEntidades, useMundo } from '../api/consultas'
import type { Entidad, TipoEntidad } from '../api/tipos'
import { Glifo } from '../componentes/Glifo'
import { useSesion } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'
import { ordenarTipos } from '../lib/colores'
import { irAEntidad } from '../lib/navegar'
import { humanizar, useTipos } from '../lib/ontologia'
import { useDebounce } from '../lib/useDebounce'

function profundidad(t: TipoEntidad, porId: Map<string, TipoEntidad>) {
  let d = 0
  let p = t.padre ? porId.get(t.padre) : undefined
  while (p) {
    d++
    p = p.padre ? porId.get(p.padre) : undefined
  }
  return d
}

const corto = (v: unknown) => (v === null || v === undefined ? '—' : Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? JSON.stringify(v) : String(v))

export function VistaAtlas() {
  const { tipos, porId, color, raizDe } = useTipos()
  const [tipo, setTipo] = useState<string | null>(null)
  const [q, setQ] = useState('')
  const qd = useDebounce(q, 200)
  const { data, isLoading, isError, refetch } = useEntidades(tipo, qd || null)
  const { data: mundo } = useMundo()
  const anio = useSesion((s) => s.anio)
  const sel = useSesion((s) => s.entidadId)
  const cal = mundo?.calendario
  const columnas = useMemo(() => (tipo ? Object.keys(porId.get(tipo)?.esquema_atributos?.properties ?? {}) : []), [tipo, porId])
  const vive = (e: Entidad) => anio === null || ((e.nace_en === null || e.nace_en <= anio) && (e.muere_en === null || anio <= e.muere_en))

  return (
    <div className="flex h-full min-h-0">
      <nav aria-label="Tipos" className="w-56 shrink-0 overflow-y-auto border-r border-linea p-2">
        <button
          type="button"
          onClick={() => setTipo(null)}
          aria-pressed={tipo === null}
          className={`mb-1 flex w-full items-center justify-between rounded-plano px-2 py-1 text-left text-sm ${tipo === null ? 'bg-realce text-tiza' : 'text-cian hover:bg-realce'}`}
        >
          Todos <span className="mono text-2xs">{tipos.reduce((s, t) => s + t.n_entidades, 0)}</span>
        </button>
        {ordenarTipos(tipos).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTipo(t.id)}
            aria-pressed={tipo === t.id}
            className={`flex w-full items-center gap-1.5 rounded-plano py-1 pr-2 text-left text-sm ${tipo === t.id ? 'bg-realce text-tiza' : 'text-tiza hover:bg-realce'}`}
            style={{ paddingLeft: `${0.5 + profundidad(t, porId) * 0.9}rem` }}
            title={t.descripcion}
          >
            <Glifo raiz={t.raiz} color={color(t.id)} tamano={13} />
            <span className="flex-1 truncate">{t.id.replace(/_/g, ' ')}</span>
            <span className="mono text-2xs text-cian">{t.n_entidades}</span>
          </button>
        ))}
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-3 border-b border-linea p-3">
          <label className="solo-lector" htmlFor="buscar-atlas">
            Buscar en nombre y resumen
          </label>
          <input id="buscar-atlas" className="campo max-w-sm" placeholder="Buscar en nombre o resumen…" value={q} onChange={(e) => setQ(e.target.value)} />
          <span className="mono text-xs text-cian">
            {data?.length ?? 0} entidades{tipo && ` · ${tipo} y subtipos`}
          </span>
        </div>
        <div className="min-h-0 flex-1 overflow-auto">
          {isError && (
            <p className="p-4 text-sm text-tiza">
              No pude cargar las entidades.{' '}
              <button type="button" className="boton" onClick={() => refetch()}>
                Reintentar
              </button>
            </p>
          )}
          {isLoading && <p className="p-4 text-sm text-cian">Cargando…</p>}
          {data && data.length === 0 && <p className="lore p-6 text-cian">Nada coincide. Prueba otro tipo o pídele a Walker que lo cree.</p>}
          {data && data.length > 0 && (
            <table className="w-full border-collapse text-sm">
              <thead className="sticky top-0 bg-prusia">
                <tr className="text-left">
                  <th className="rotulo px-3 py-2 font-normal">Nombre</th>
                  <th className="rotulo px-3 py-2 font-normal">Tipo</th>
                  <th className="rotulo px-3 py-2 font-normal">Vida</th>
                  {columnas.map((c) => (
                    <th key={c} className="rotulo px-3 py-2 font-normal">
                      {humanizar(c)}
                    </th>
                  ))}
                  {columnas.length === 0 && <th className="rotulo px-3 py-2 font-normal">Resumen</th>}
                </tr>
              </thead>
              <tbody>
                {data.map((e) => (
                  <tr key={e.id} className={`border-t border-linea ${sel === e.id ? 'bg-realce' : 'hover:bg-hondo'} ${vive(e) ? '' : 'opacity-60'}`}>
                    <td className="px-3 py-1.5">
                      <button type="button" className="flex items-center gap-2 text-left text-tiza hover:underline" onClick={() => irAEntidad(e.id)}>
                        <Glifo raiz={raizDe(e.tipo)} color={color(e.tipo)} tamano={14} />
                        {e.nombre}
                      </button>
                    </td>
                    <td className="mono px-3 py-1.5 text-xs" style={{ color: color(e.tipo) }}>
                      {e.tipo}
                    </td>
                    <td className="mono whitespace-nowrap px-3 py-1.5 text-xs text-cian">
                      {e.nace_en === null ? '…' : formatearAnio(e.nace_en, cal)} – {e.muere_en === null ? '…' : formatearAnio(e.muere_en, cal)}
                    </td>
                    {columnas.map((c) => (
                      <td key={c} className="px-3 py-1.5 text-xs text-tiza">
                        {corto(e.atributos[c])}
                      </td>
                    ))}
                    {columnas.length === 0 && <td className="max-w-md truncate px-3 py-1.5 text-xs text-cian">{e.resumen}</td>}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}
