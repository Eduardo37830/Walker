// Historial: snapshots (lista con árbol por `padre`), crear, comparar dos y restaurar con confirmación.
import { useMutation, useQuery } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { api } from '../api/cliente'
import { queryClient, useSnapshots } from '../api/consultas'
import type { Diff, Snapshot } from '../api/tipos'
import { TablaDiff } from '../componentes/HojaDeCambios'
import { pedirRestaurar } from '../estado/acciones'
import { useAvisos } from '../estado/avisos'
import { useSesion } from '../estado/sesion'

const fechaCorta = (s: string) => new Date(s).toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' })

/** Profundidad de cada snapshot en el árbol (por `padre`); los hijos que no siguen la línea principal se sangran. */
function arbol(lista: Snapshot[]) {
  const porId = new Map(lista.map((s) => [s.snapshot_id, s]))
  const hijos = new Map<string | null, Snapshot[]>()
  for (const s of lista) {
    const p = s.padre && porId.has(s.padre) ? s.padre : null
    hijos.set(p, [...(hijos.get(p) ?? []), s])
  }
  const nivel = new Map<string, number>()
  const visitar = (s: Snapshot, n: number) => {
    nivel.set(s.snapshot_id, n)
    const hs = [...(hijos.get(s.snapshot_id) ?? [])].sort((a, b) => a.creado_en.localeCompare(b.creado_en))
    hs.forEach((h, i) => visitar(h, i === hs.length - 1 ? n : n + 1))
  }
  for (const r of hijos.get(null) ?? []) visitar(r, 0)
  return nivel
}

function PanelDiff({ titulo, d }: { titulo: string; d: Diff }) {
  const vacio = d.añadidas.length + d.eliminadas.length + d.modificadas.length === 0
  return (
    <section className="rounded-plano bg-hondo p-3">
      <h4 className="rotulo mb-2">
        {titulo} · <span className="text-tiza">+{d.añadidas.length}</span> <span className="text-tiza">−{d.eliminadas.length}</span>{' '}
        <span className="text-tiza">~{d.modificadas.length}</span>
      </h4>
      {vacio && <p className="text-xs text-cian">Sin cambios.</p>}
      {d.añadidas.length > 0 && (
        <p className="mb-1 text-xs">
          <span className="text-cian">Añadidas: </span>
          <span className="mono text-tiza">{d.añadidas.join(', ')}</span>
        </p>
      )}
      {d.eliminadas.length > 0 && (
        <p className="mb-1 text-xs">
          <span className="text-cian">Eliminadas: </span>
          <span className="mono text-tiza line-through">{d.eliminadas.join(', ')}</span>
        </p>
      )}
      {d.modificadas.map((m) => (
        <details key={m.id} className="mt-1.5 text-xs" open={d.modificadas.length <= 3}>
          <summary className="mono cursor-pointer text-tiza">{m.id}</summary>
          <div className="mt-1 pl-3">
            <TablaDiff antes={(m.antes ?? null) as Record<string, unknown> | null} despues={(m.despues ?? null) as Record<string, unknown> | null} />
          </div>
        </details>
      ))}
    </section>
  )
}

function Comparacion({ a, b }: { a: string; b: string }) {
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  const { data, isLoading, isError } = useQuery({
    queryKey: ['snapshots', 'comparar', mundoId, rama, a, b],
    queryFn: () => api.comparar(mundoId!, rama, a, b),
    enabled: !!mundoId,
  })
  if (isLoading) return <p className="text-sm text-cian">Comparando…</p>
  if (isError || !data) return <p className="text-sm text-tiza">No pude comparar esos dos puntos.</p>
  return (
    <div className="flex flex-col gap-2">
      <PanelDiff titulo="Entidades" d={data.entidades} />
      <PanelDiff titulo="Hechos" d={data.hechos} />
      <PanelDiff titulo="Leyes" d={data.leyes} />
    </div>
  )
}

export function VistaHistorial() {
  const { data: snaps, isLoading, isError, refetch } = useSnapshots()
  const mundoId = useSesion((s) => s.mundoId)
  const rama = useSesion((s) => s.rama)
  const [nombre, setNombre] = useState('')
  const [nota, setNota] = useState('')
  const [elegidos, setElegidos] = useState<string[]>([])
  const nivel = useMemo(() => arbol(snaps ?? []), [snaps])
  const crear = useMutation({
    mutationFn: () => api.crearSnapshot(mundoId!, rama, nombre.trim(), nota.trim() || undefined),
    onSuccess: (s) => {
      void queryClient.invalidateQueries({ queryKey: ['snapshots'] })
      setNombre('')
      setNota('')
      useAvisos.getState().avisar({ texto: `Snapshot «${s.nombre}» creado.`, tono: 'info' })
    },
    onError: (e) => useAvisos.getState().avisar({ texto: (e as Error).message, tono: 'error' }),
  })
  const alternar = (id: string) => setElegidos((e) => (e.includes(id) ? e.filter((x) => x !== id) : [...e.slice(-1), id]))
  // A = el más antiguo de los dos; con uno solo, se compara contra el canon actual.
  const par = useMemo(() => {
    if (!snaps || elegidos.length === 0) return null
    const orden = [...elegidos].sort((x, y) => snaps.findIndex((s) => s.snapshot_id === y) - snaps.findIndex((s) => s.snapshot_id === x))
    return { a: orden[0], b: orden[1] ?? 'actual' }
  }, [elegidos, snaps])
  const nombreDe = (id: string) => (id === 'actual' ? 'canon actual' : (snaps?.find((s) => s.snapshot_id === id)?.nombre ?? id))

  return (
    <div className="grid h-full min-h-0 grid-cols-1 gap-0 lg:grid-cols-[minmax(20rem,26rem)_1fr]">
      <div className="flex min-h-0 flex-col border-r border-linea">
        <form
          className="flex flex-col gap-2 border-b border-linea p-3"
          onSubmit={(e) => {
            e.preventDefault()
            if (nombre.trim()) crear.mutate()
          }}
        >
          <h3 className="rotulo">Nuevo snapshot de «{rama}»</h3>
          <input className="campo" placeholder="Nombre (p. ej. antes de matar a Nerea)" value={nombre} onChange={(e) => setNombre(e.target.value)} aria-label="Nombre del snapshot" />
          <input className="campo" placeholder="Nota (opcional)" value={nota} onChange={(e) => setNota(e.target.value)} aria-label="Nota del snapshot" />
          <button type="submit" className="boton self-start" disabled={!nombre.trim() || crear.isPending}>
            Guardar snapshot
          </button>
        </form>
        <div className="min-h-0 flex-1 overflow-y-auto p-3">
          <p className="mb-2 text-2xs text-cian">Marca uno para compararlo con el canon actual, o dos para compararlos entre sí.</p>
          {isLoading && <p className="text-sm text-cian">Cargando…</p>}
          {isError && (
            <button type="button" className="boton" onClick={() => refetch()}>
              Reintentar
            </button>
          )}
          {snaps && snaps.length === 0 && <p className="lore text-cian">Aún no hay snapshots. Guarda uno antes de un cambio grande.</p>}
          <ol className="flex flex-col">
            {(snaps ?? []).map((s, i) => {
              const marcado = elegidos.includes(s.snapshot_id)
              const n = nivel.get(s.snapshot_id) ?? 0
              return (
                <li key={s.snapshot_id} className="relative flex gap-3 pb-3" style={{ paddingLeft: `${n * 1.1}rem` }}>
                  <span className="relative flex w-3 flex-col items-center self-stretch" aria-hidden>
                    <span className={`mt-1.5 size-2.5 rounded-full border ${s.automatico ? 'border-cian' : 'border-tiza bg-tiza'}`} />
                    {i < (snaps?.length ?? 0) - 1 && <span className="-mb-3 mt-1 w-px flex-1 bg-linea" />}
                  </span>
                  <div className={`min-w-0 flex-1 rounded-plano p-2 ${marcado ? 'bg-realce' : ''}`}>
                    <div className="flex items-start gap-2">
                      <input type="checkbox" className="mt-1 accent-[var(--tiza)]" checked={marcado} onChange={() => alternar(s.snapshot_id)} aria-label={`Comparar «${s.nombre}»`} />
                      <div className="min-w-0 flex-1">
                        <p className="text-sm text-tiza">
                          {s.nombre} {s.automatico && <span className="mono text-2xs text-cian">auto</span>}
                        </p>
                        <p className="mono text-2xs text-cian">
                          {fechaCorta(s.creado_en)} · {s.conteos.entidades} ent · {s.conteos.hechos} hechos · {s.sha256_canon.slice(0, 8)}
                        </p>
                        {s.nota && <p className="mt-0.5 text-xs text-tiza-tenue">{s.nota}</p>}
                      </div>
                      <button type="button" className="boton !px-2 !py-0.5 text-2xs" onClick={() => pedirRestaurar(s.snapshot_id, s.nombre)}>
                        Restaurar
                      </button>
                    </div>
                  </div>
                </li>
              )
            })}
          </ol>
        </div>
      </div>
      <div className="min-h-0 overflow-y-auto p-4">
        {par ? (
          <>
            <h3 className="mb-3 text-base text-tiza">
              «{nombreDe(par.a)}» <span className="text-cian">→</span> «{nombreDe(par.b)}»
            </h3>
            <Comparacion a={par.a} b={par.b} />
          </>
        ) : (
          <p className="lore text-cian">Elige snapshots a la izquierda para ver qué cambió entre ellos.</p>
        )}
      </div>
    </div>
  )
}
