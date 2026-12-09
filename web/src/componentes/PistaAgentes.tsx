// Pista de agentes (§14.7): cada nodo de LangGraph aparece al empezar y se marca al terminar.
import { useConversacion, type Paso } from '../estado/conversacion'
import { TarjetaHallazgo } from './HojaDeCambios'

export const NOMBRE_NODO: Record<string, string> = {
  walker: 'Walker',
  genesis: 'Génesis',
  ontologo: 'Ontólogo',
  consultar: 'Consulta',
  arquitecto: 'Arquitecto',
  arquitecto_lote: 'Arquitecto (lote)',
  consolidar: 'Consolidar',
  legislador: 'Legislador',
  historiador: 'Historiador',
  guardian: 'Guardián',
  cronista: 'Cronista',
  ramificar: 'Ramificar',
  aprobar: 'Tu aprobación',
  snapshot_auto: 'Snapshot',
  aplicar: 'Aplicar',
  gestor_snapshots: 'Snapshots',
  responder: 'Respuesta',
}

function duracion(ms: number | null) {
  if (ms === null) return ''
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`
}

function Marca({ paso, esperando }: { paso: Paso; esperando: boolean }) {
  if (paso.estado === 'ok') return <span className="text-cian" aria-label="terminado">✓</span>
  if (paso.estado === 'error') return <span className="text-carmin" aria-label="falló">✕</span>
  if (esperando) return <span className="text-ocre latido" aria-label="esperándote">◆</span>
  return <span className="latido text-tiza" aria-label="en curso">◐</span>
}

export function PistaAgentes() {
  const pasos = useConversacion((s) => s.pasos)
  const interrupt = useConversacion((s) => s.interrupt)
  const hallazgos = useConversacion((s) => s.hallazgos)
  if (pasos.length === 0) return null
  return (
    <section aria-label="Pista de agentes" className="border-t border-linea px-3 pb-2 pt-2">
      <h2 className="rotulo mb-1.5 flex items-center gap-2">
        <span>Agentes</span>
        <span className="h-px flex-1 bg-linea" />
      </h2>
      <ol className="flex flex-col gap-1">
        {pasos.map((p) => {
          const esperando = p.nodo === 'aprobar' && p.estado === 'activo' && !!interrupt
          return (
            <li key={p.clave} className="aparecer grid grid-cols-[1rem_1fr_auto] items-start gap-x-2 text-xs">
              <span className="mono text-center leading-5">
                <Marca paso={p} esperando={esperando} />
              </span>
              <div className="min-w-0">
                <span className={`leading-5 ${esperando ? 'text-ocre' : p.estado === 'activo' ? 'text-tiza' : 'text-cian'}`}>
                  {NOMBRE_NODO[p.nodo] ?? p.nodo}
                  {esperando && ' · esperándote'}
                </span>
                {p.notas.length > 0 && (
                  <p className="lore text-xs leading-snug text-tiza-tenue" style={{ fontStyle: 'italic' }}>
                    {p.notas.at(-1)}
                  </p>
                )}
              </div>
              <span className="mono text-2xs leading-5 text-cian">{duracion(p.ms)}</span>
            </li>
          )
        })}
      </ol>
      {hallazgos.length > 0 && !interrupt && (
        <ul className="mt-2 flex flex-col gap-1.5" aria-label="Hallazgos de este pedido">
          {hallazgos.map((h, i) => (
            <TarjetaHallazgo key={i} h={h} />
          ))}
        </ul>
      )}
    </section>
  )
}
