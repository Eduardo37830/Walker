// Leyes del mundo por dominio y alcance: texto natural ↔ JSON Logic.
import { useEffect, useMemo, useRef } from 'react'
import { useLeyes, useMundo } from '../api/consultas'
import type { Ley } from '../api/tipos'
import { ChipCita } from '../componentes/ChipCita'
import { useSesion } from '../estado/sesion'
import { formatearAnio } from '../lib/calendario'
import { humanizar } from '../lib/ontologia'

function TarjetaLey({ l, sel }: { l: Ley; sel: boolean }) {
  const ref = useRef<HTMLLIElement>(null)
  const { data: mundo } = useMundo()
  useEffect(() => {
    if (sel) ref.current?.scrollIntoView({ block: 'nearest' })
  }, [sel])
  const a = l.alcance
  return (
    <li ref={ref} className={`rounded-plano p-3 ${sel ? 'bg-realce ring-1 ring-tiza' : 'bg-hondo'}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="mono text-sm text-tiza">{l.id}</span>
        <span className="mono rounded-plano border border-linea px-1.5 text-2xs text-cian">{l.tipo}</span>
        {l.sistema_id && <ChipCita cita={{ tipo: 'E', id: l.sistema_id }} />}
      </div>
      <p className="lore mt-1.5 text-tiza">{l.descripcion}</p>
      {a && (
        <p className="mt-1 flex flex-wrap items-center gap-1 text-2xs text-cian">
          Alcance:
          {a.regiones?.map((r) => <ChipCita key={r} cita={{ tipo: 'E', id: r }} />)}
          {a.desde !== undefined && <span className="mono">desde {formatearAnio(a.desde, mundo?.calendario)}</span>}
          {a.hasta !== undefined && <span className="mono">hasta {formatearAnio(a.hasta, mundo?.calendario)}</span>}
          {a.tipos_actor?.map((t) => (
            <span key={t} className="mono">
              {t}
            </span>
          ))}
        </p>
      )}
      <details className="mt-2">
        <summary className="cursor-pointer text-2xs text-cian">JSON Logic</summary>
        <pre className="mono mt-1 overflow-x-auto rounded-plano bg-abismo p-2 text-2xs text-tiza">{JSON.stringify(l.expresion, null, 2)}</pre>
      </details>
    </li>
  )
}

export function VistaLeyes() {
  const { data, isLoading, isError, refetch } = useLeyes()
  const leyId = useSesion((s) => s.leyId)
  const grupos = useMemo(() => {
    const g = new Map<string, Ley[]>()
    for (const l of data ?? []) g.set(l.dominio, [...(g.get(l.dominio) ?? []), l])
    return [...g.entries()].sort(([a], [b]) => a.localeCompare(b))
  }, [data])
  if (isLoading) return <p className="p-6 text-sm text-cian">Cargando leyes…</p>
  if (isError)
    return (
      <p className="p-6 text-sm text-tiza">
        No pude cargar las leyes.{' '}
        <button type="button" className="boton" onClick={() => refetch()}>
          Reintentar
        </button>
      </p>
    )
  if (grupos.length === 0) return <p className="lore p-6 text-cian">Este mundo no tiene leyes. Pídele a Walker una: «La magia cuesta…».</p>
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl p-6">
        {grupos.map(([dominio, leyes]) => (
          <section key={dominio} className="mb-6">
            <h3 className="rotulo mb-2">
              {humanizar(dominio)} · {leyes.length}
            </h3>
            <ul className="flex flex-col gap-2">
              {leyes.map((l) => (
                <TarjetaLey key={l.id} l={l} sel={l.id === leyId} />
              ))}
            </ul>
          </section>
        ))}
      </div>
    </div>
  )
}
