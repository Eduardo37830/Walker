// Evaluación (/eval/ultimo): sensibilidad del guardián con IC 95 %, ablación, consultas, Génesis y detalle por caso.
// Las partes en null no se corrieron (run_eval.py --rapido): se dicen así, no como error.
import type { ReactNode } from 'react'
import { useEval } from '../api/consultas'
import type { ResultadoEval } from '../api/tipos'
import { humanizar } from '../lib/ontologia'

const pct = (x: number) => `${Math.round(x * 100)} %`

function Barra({ etiqueta, valor, total, ic }: { etiqueta: string; valor: number; total: number; ic?: [number, number] }) {
  const p = total ? valor / total : 0
  return (
    <div className="mb-3">
      <div className="mb-1 flex items-baseline justify-between text-sm">
        <span className="text-tiza">{etiqueta}</span>
        <span className="mono text-tiza">
          {valor}/{total} <span className="text-cian">· {pct(p)}</span>
        </span>
      </div>
      <div className="relative h-3 rounded-full bg-abismo">
        <div className="h-3 rounded-full bg-cian" style={{ width: `${p * 100}%` }} />
        {ic && (
          <div className="absolute top-1/2 h-px -translate-y-1/2 bg-tiza" style={{ left: `${ic[0] * 100}%`, width: `${(ic[1] - ic[0]) * 100}%` }}>
            <span className="absolute -top-1 left-0 h-2.5 w-px bg-tiza" />
            <span className="absolute -top-1 right-0 h-2.5 w-px bg-tiza" />
          </div>
        )}
      </div>
      {ic && (
        <p className="mono mt-0.5 text-2xs text-cian">
          IC 95 %: {pct(ic[0])} – {pct(ic[1])}
        </p>
      )}
    </div>
  )
}

function NoSeCorrio() {
  return <p className="text-xs text-cian">No se corrió en esta evaluación.</p>
}

function Parte({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <div className="mb-5 last:mb-0">
      <h3 className="rotulo mb-3">{titulo}</h3>
      {children}
    </div>
  )
}

type Caso = NonNullable<ResultadoEval['detalle_guardian']>[number]

function TablaCasos({ casos }: { casos: Caso[] }) {
  const acierta = (c: Caso) => (c.valido ? !c.bloquea : c.detecta)
  const fallos = casos.filter((c) => !acierta(c)).length
  return (
    <section className="rounded-plano bg-hondo p-4 lg:col-span-2">
      <h3 className="rotulo mb-1">Guardián · caso por caso</h3>
      <p className="mb-3 text-xs text-cian">
        {casos.length} casos · {fallos === 0 ? 'todos clasificados bien' : `${fallos} mal clasificado${fallos === 1 ? '' : 's'}`}. Un caso con error sembrado está bien si
        Walker lo señala; un cambio válido, si nada lo bloquea (un aviso semántico advierte, no bloquea).
      </p>
      <div className="max-h-[28rem] overflow-y-auto">
        <table className="w-full text-left text-xs">
          <thead className="sticky top-0 bg-hondo">
            <tr className="text-cian">
              <th className="py-1 pr-3 font-normal">Caso</th>
              <th className="py-1 pr-3 font-normal">Tipo de error sembrado</th>
              <th className="py-1 pr-3 font-normal">Lo señala</th>
              <th className="py-1 font-normal">Resultado</th>
            </tr>
          </thead>
          <tbody>
            {casos.map((c) => {
              const bien = acierta(c)
              const resultado = bien ? 'acierto' : c.valido ? 'falsa alarma' : 'no lo detectó'
              const quien = c.bloquea ? 'código (bloquea)' : c.detecta_codigo ? 'código' : c.avisos_semanticos ? 'aviso semántico' : 'nada'
              return (
                <tr key={c.id} className={`border-t border-linea ${bien ? '' : 'bg-realce'}`}>
                  <td className="mono py-1 pr-3 text-tiza">{c.id}</td>
                  <td className="py-1 pr-3 text-tiza">{c.tipo_esperado ? humanizar(c.tipo_esperado) : <span className="text-cian">ninguno (cambio válido)</span>}</td>
                  <td className="py-1 pr-3 text-tiza">{quien}</td>
                  <td className="py-1 text-tiza">
                    <span aria-hidden className="mono mr-1">
                      {bien ? '✓' : '✕'}
                    </span>
                    {resultado}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function VistaEvaluacion() {
  const { data, isLoading, isError, refetch } = useEval()
  if (isLoading) return <p className="p-6 text-sm text-cian">Cargando la última evaluación…</p>
  if (isError)
    return (
      <p className="p-6 text-sm text-tiza">
        No pude cargar la evaluación.{' '}
        <button type="button" className="boton" onClick={() => refetch()}>
          Reintentar
        </button>
      </p>
    )
  if (!data) return <p className="lore p-6 text-cian">Aún no hay evaluaciones. Corre la evaluación del proyecto (carpeta eval/) y vuelve aquí.</p>
  const g = data.guardian
  const { ablacion, consultas, costo, genesis } = data
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto grid max-w-5xl gap-6 p-6 lg:grid-cols-2">
        <header className="lg:col-span-2">
          <p className="rotulo">Evaluación · {new Date(data.fecha).toLocaleString('es', { dateStyle: 'medium', timeStyle: 'short' })}</p>
          <p className="mono text-sm text-tiza">{data.modelo}</p>
        </header>
        <section className="rounded-plano bg-hondo p-4">
          <h3 className="rotulo mb-3">Guardián</h3>
          <Barra etiqueta="Sensibilidad (errores sembrados detectados)" valor={g.detectadas} total={g.total} ic={g.ic95} />
          <p className="mb-3 text-xs text-cian">
            Falsas alarmas (bloqueos de cambios válidos): <span className="mono text-tiza">{g.falsas_alarmas}</span> de{' '}
            <span className="mono text-tiza">{g.validos}</span>
          </p>
          {g.con_revision_semantica && g.avisos_semanticos_en_validos !== undefined && (
            <p className="mb-3 text-xs text-cian">
              Avisos semánticos en cambios válidos: <span className="mono text-tiza">{g.avisos_semanticos_en_validos}</span> de{' '}
              <span className="mono text-tiza">{g.validos}</span> (advierten con cita; no bloquean)
            </p>
          )}
          {Object.entries(g.por_tipo).map(([t, v]) => (
            <Barra key={t} etiqueta={humanizar(t)} valor={v.detectadas} total={v.total} />
          ))}
        </section>
        <section className="rounded-plano bg-hondo p-4">
          <Parte titulo="Ablación: aciertos sobre los 30 casos">
            {ablacion ? (
              <>
                <Barra etiqueta="Walker (código + revisión semántica)" valor={ablacion.con_codigo} total={ablacion.total} />
                {ablacion.solo_codigo !== undefined && <Barra etiqueta="Solo código" valor={ablacion.solo_codigo} total={ablacion.total} />}
                <Barra etiqueta="Solo LLM" valor={ablacion.solo_llm} total={ablacion.total} />
              </>
            ) : (
              <NoSeCorrio />
            )}
          </Parte>
          <Parte titulo="Consultas">
            {consultas ? (
              <>
                <Barra etiqueta="Respuestas correctas" valor={consultas.correctas} total={consultas.total} />
                <Barra etiqueta="Respuestas con todas sus citas existentes" valor={consultas.citas_validas} total={consultas.total} />
              </>
            ) : (
              <NoSeCorrio />
            )}
          </Parte>
          <Parte titulo="Génesis">
            {genesis ? (
              <>
                <Barra etiqueta="Mundos sin errores" valor={genesis.limpias} total={genesis.total} />
                <ul className="flex flex-col gap-0.5 text-xs">
                  {genesis.detalle.map((d) => (
                    <li key={d.id} className="mono flex justify-between gap-3 text-tiza">
                      <span>{d.id}</span>
                      <span className="text-cian">
                        {d.llego_a_aprobacion ? 'llegó a aprobación' : 'no llegó a aprobación'} · {d.cambios} cambios · {d.errores} errores · {d.segundos.toFixed(0)} s
                      </span>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <NoSeCorrio />
            )}
          </Parte>
          <Parte titulo="Costo">
            {costo ? (
              <p className="mono text-sm text-tiza">
                {costo.segundos_promedio.toFixed(1)} s · {costo.pasos_promedio.toFixed(1)} pasos por pedido
              </p>
            ) : (
              <NoSeCorrio />
            )}
          </Parte>
        </section>
        {data.detalle_guardian && data.detalle_guardian.length > 0 && <TablaCasos casos={data.detalle_guardian} />}
      </div>
    </div>
  )
}
