// Ontología del mundo: tipos (con herencia) y predicados. Versión en listas (sin React Flow).
import { useOntologia } from '../api/consultas'
import { Glifo } from '../componentes/Glifo'
import { ordenarTipos } from '../lib/colores'
import { useTipos } from '../lib/ontologia'

export function VistaOntologia() {
  const { data, isLoading, isError, refetch } = useOntologia()
  const { color, porId } = useTipos()
  if (isLoading) return <p className="p-6 text-sm text-cian">Cargando ontología…</p>
  if (isError || !data)
    return (
      <p className="p-6 text-sm text-tiza">
        No pude cargar la ontología.{' '}
        <button type="button" className="boton" onClick={() => refetch()}>
          Reintentar
        </button>
      </p>
    )
  const prof = (id: string) => {
    let d = 0
    let p = porId.get(id)?.padre
    while (p) {
      d++
      p = porId.get(p)?.padre
    }
    return d
  }
  return (
    <div className="grid h-full min-h-0 lg:grid-cols-2">
      <section className="min-h-0 overflow-y-auto border-r border-linea p-4">
        <h3 className="rotulo mb-2">Tipos · {data.tipos.length}</h3>
        <ul className="flex flex-col gap-1">
          {ordenarTipos(data.tipos).map((t) => {
            const props = Object.keys(t.esquema_atributos?.properties ?? {})
            return (
              <li key={t.id} className="rounded-plano bg-hondo px-2 py-1.5" style={{ marginLeft: `${prof(t.id) * 1.2}rem` }}>
                <div className="flex items-center gap-2">
                  <Glifo raiz={t.raiz} color={color(t.id)} tamano={15} />
                  <span className="mono text-sm" style={{ color: color(t.id) }}>
                    {t.id}
                  </span>
                  <span className="mono text-2xs text-cian">{t.n_entidades}</span>
                  {t.origen && <span className="mono ml-auto text-2xs text-cian">{t.origen}</span>}
                </div>
                <p className="mt-0.5 text-xs text-cian">{t.descripcion}</p>
                {props.length > 0 && <p className="mono mt-0.5 text-2xs text-tiza">{props.join(' · ')}</p>}
              </li>
            )
          })}
        </ul>
      </section>
      <section className="min-h-0 overflow-y-auto p-4">
        <h3 className="rotulo mb-2">Predicados · {data.predicados.length}</h3>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left">
              <th className="rotulo py-1 pr-2 font-normal">Predicado</th>
              <th className="rotulo py-1 pr-2 font-normal">Sujeto → objeto</th>
              <th className="rotulo py-1 font-normal">Card.</th>
            </tr>
          </thead>
          <tbody>
            {data.predicados.map((p) => (
              <tr key={p.id} className="border-t border-linea align-top" title={p.descripcion ?? undefined}>
                <td className="mono py-1 pr-2 text-tiza">
                  {p.id}
                  {p.simetrico && <span className="text-cian"> ↔</span>}
                </td>
                <td className="py-1 pr-2 text-cian">
                  {p.sujeto_tipos.join(', ')} → {p.objeto_tipos?.join(', ') ?? 'valor'}
                </td>
                <td className="mono py-1 text-tiza">{p.cardinalidad === '1' ? `1 (${p.funcional_en})` : 'n'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <h3 className="rotulo mb-1 mt-4">Dominios de ley</h3>
        <p className="mono text-xs text-tiza">{data.dominios_ley.join(' · ')}</p>
      </section>
    </div>
  )
}
