// Génesis: premisa libre + paquetes de género → /chat/stream con mundo_id: null.
// Walker propone géneros, tono, ontología, leyes y semillas; nada existe hasta que lo apruebas.
import { useState } from 'react'
import { usePaquetes } from '../api/consultas'
import { enviar, useConversacion } from '../estado/conversacion'
import { humanizar } from '../lib/ontologia'

export function VistaGenesis() {
  const { data: paquetes, isLoading, isError, refetch } = usePaquetes()
  const transmitiendo = useConversacion((s) => s.transmitiendo)
  const pendiente = useConversacion((s) => !!s.interrupt)
  const [premisa, setPremisa] = useState('')
  const [elegidos, setElegidos] = useState<string[]>([])
  const sugerencias = (paquetes ?? []).filter((p) => elegidos.includes(p.id)).flatMap((p) => p.sugerencias_genesis)

  const empezar = () => {
    const t = premisa.trim()
    if (!t) return
    // El contrato no tiene campo para paquetes: van como pista dentro del mensaje.
    const texto = elegidos.length ? `${t}\n\nGéneros sugeridos: ${elegidos.join(', ')}.` : t
    enviar(texto, { genesis: true })
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex max-w-3xl flex-col gap-6 px-6 py-8">
        <header>
          <p className="rotulo">Génesis</p>
          <h2 className="mt-1 text-2xl text-tiza">¿Qué mundo quieres construir?</h2>
          <p className="lore mt-2 text-cian">
            Escribe la premisa con tus palabras. Walker propondrá géneros, tono, escala, ontología, leyes base, calendario y entidades semilla como
            borrador: no se escribe nada hasta que apruebes la hoja de cambios.
          </p>
        </header>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            empezar()
          }}
          className="flex flex-col gap-3"
        >
          <label htmlFor="premisa" className="rotulo">
            Premisa
          </label>
          <textarea
            id="premisa"
            rows={5}
            className="campo lore !text-base"
            placeholder="Un archipiélago partido en dos por la caída del cielo, donde la única magia cuesta recuerdos…"
            value={premisa}
            onChange={(e) => setPremisa(e.target.value)}
          />
          <fieldset>
            <legend className="rotulo mb-2">Paquetes de género (opcional, se combinan)</legend>
            {isLoading && <p className="text-sm text-cian">Cargando paquetes…</p>}
            {isError && (
              <p className="text-sm text-tiza">
                No pude cargar los paquetes.{' '}
                <button type="button" className="boton" onClick={() => refetch()}>
                  Reintentar
                </button>
              </p>
            )}
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {(paquetes ?? []).map((p) => {
                const on = elegidos.includes(p.id)
                return (
                  <button
                    key={p.id}
                    type="button"
                    aria-pressed={on}
                    onClick={() => setElegidos((e) => (on ? e.filter((x) => x !== p.id) : [...e, p.id]))}
                    className={`rounded-plano p-3 text-left transition-colors duration-150 ${on ? 'bg-realce ring-1 ring-tiza' : 'bg-hondo hover:bg-realce'}`}
                  >
                    <span className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-tiza">{humanizar(p.id)}</span>
                      <span className="text-cian" aria-hidden>
                        {on ? '✓' : '+'}
                      </span>
                    </span>
                    <span className="mt-1 block text-xs text-cian">{p.descripcion}</span>
                    <span className="mono mt-1.5 block text-2xs text-tiza-tenue">{p.tipos.join(' · ')}</span>
                  </button>
                )
              })}
            </div>
          </fieldset>
          {sugerencias.length > 0 && (
            <div>
              <p className="rotulo mb-1">Preguntas para afinar la premisa</p>
              <ul className="flex flex-wrap gap-1.5">
                {sugerencias.map((s) => (
                  <li key={s}>
                    <button type="button" className="boton text-xs" onClick={() => setPremisa((p) => (p ? `${p}\n${s} ` : `${s} `))}>
                      {s}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div>
            <button type="submit" className="boton !px-4 !py-2 text-sm" disabled={!premisa.trim() || transmitiendo || pendiente}>
              {transmitiendo ? 'Walker está trabajando…' : 'Proponer el mundo'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
