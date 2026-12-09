// Sigilo de Walker: compás y escuadra en trazo de tiza (§14.6). Cada estado tiene su movimiento;
// todos se disparan desde la máquina de estados (estado/sigilo.ts), que solo alimentan eventos reales.
import { useGSAP } from '@gsap/react'
import gsap from 'gsap'
import { useEffect, useRef, useState } from 'react'
import { useSesion } from '../estado/sesion'
import { DESCRIPCION_SIGILO, useSigilo, type EstadoSigilo } from '../estado/sigilo'

gsap.registerPlugin(useGSAP)

const PIVOTE = '26 7'

function Trazos({ estado }: { estado: EstadoSigilo }) {
  return (
    <>
      <g className="escuadra">
        <path d="M6.5 41.5H33L6.5 15z" />
        <path d="M11.5 36.5h10.4l-10.4-10.4z" strokeWidth="1.4" opacity="0.7" />
      </g>
      <path className="arco" d="M15 41a22 22 0 0 0 22-8" opacity="0" strokeDasharray="2.5 2.5" />
      <g className="compas">
        <path className="pierna-izq" d="M24.8 9.4 18.5 39" />
        <path className="pierna-der" d="M27.2 9.4 34.6 35.5l-.8 3.6" />
        <circle cx="26" cy="7" r="2.6" fill={estado === 'esperando' ? 'var(--ocre)' : 'var(--azul-hondo)'} />
      </g>
    </>
  )
}

export function Sigilo({ tamano = 30 }: { tamano?: number }) {
  const estado = useSigilo((s) => s.estado)
  const orientacion = useSigilo((s) => s.orientacion)
  const tics = useSigilo((s) => s.tics)
  const activos = useSigilo((s) => s.activos)
  const sobrio = useSesion((s) => s.movimiento === 'sobrio')
  const raiz = useRef<SVGSVGElement>(null)
  const [anuncio, setAnuncio] = useState('')

  useEffect(() => {
    if (estado !== 'escuchando') setAnuncio(DESCRIPCION_SIGILO[estado])
  }, [estado])

  // Coreografía por estado. revertOnUpdate: cada cambio de estado interrumpe la anterior.
  useGSAP(
    () => {
      if (sobrio || !raiz.current) return
      const q = gsap.utils.selector(raiz)
      const cuerpo = q('.cuerpo')
      const compas = q('.compas')
      gsap.set(compas, { svgOrigin: PIVOTE })
      gsap.set(q('.pierna-der'), { svgOrigin: PIVOTE })
      gsap.set(cuerpo, { svgOrigin: '24 24' })
      switch (estado) {
        case 'reposo':
          gsap.to(cuerpo, { scale: 1.03, duration: 2, ease: 'sine.inOut', yoyo: true, repeat: -1 })
          break
        case 'pensando':
          gsap.fromTo(compas, { rotation: 0 }, { rotation: 360 + orientacion, duration: 0.9, ease: 'power2.inOut' })
          gsap.to(compas, { rotation: `+=4`, duration: 0.8, ease: 'sine.inOut', yoyo: true, repeat: -1, delay: 0.9 })
          break
        case 'construyendo': {
          const tl = gsap.timeline({ repeat: -1 })
          tl.to(q('.pierna-der'), { rotation: -16, duration: 0.45, ease: 'power1.inOut' })
            .to(q('.arco'), { opacity: 0.9, duration: 0.3 }, '<0.15')
            .to(q('.pierna-der'), { rotation: 0, duration: 0.45, ease: 'power1.inOut' })
            .to(q('.arco'), { opacity: 0, duration: 0.3 }, '<0.1')
          break
        }
        case 'verificando':
          gsap.fromTo(q('.escuadra'), { x: -3 }, { x: 4, duration: 0.55, ease: 'sine.inOut', yoyo: true, repeat: -1 })
          break
        case 'esperando':
          gsap.to(cuerpo, { scale: 1.06, duration: 1.4, ease: 'sine.inOut', yoyo: true, repeat: -1 })
          break
        case 'entintando':
          gsap.fromTo(cuerpo, { scale: 1.1 }, { scale: 1, duration: 0.35, ease: 'power3.out' })
          gsap.fromTo(q('.destello'), { opacity: 0.55 }, { opacity: 0, duration: 0.5, ease: 'power2.out' })
          break
        case 'alerta':
          gsap.fromTo(cuerpo, { x: -2 }, { x: 2, duration: 0.0375, repeat: 3, yoyo: true, ease: 'none', onComplete: () => void gsap.set(cuerpo, { x: 0 }) })
          break
        default:
          break
      }
    },
    { scope: raiz, dependencies: [estado, sobrio, orientacion], revertOnUpdate: true },
  )

  // Escuchando: la aguja marca un tic por tecla.
  useGSAP(
    () => {
      if (sobrio || tics === 0 || !raiz.current) return
      const compas = gsap.utils.selector(raiz)('.compas')
      gsap.fromTo(compas, { rotation: 7 }, { rotation: 0, duration: 0.16, ease: 'power2.out', svgOrigin: PIVOTE })
    },
    { scope: raiz, dependencies: [tics] },
  )

  const color =
    estado === 'esperando' ? 'var(--ocre)' : estado === 'alerta' ? 'var(--carmin)' : estado === 'desconectado' ? 'var(--cian-palido)' : 'var(--tiza)'
  const nParalelo = estado === 'paralelo' ? activos.filter((a) => a !== 'aprobar').length : 0

  return (
    <span className="relative inline-flex items-center gap-0.5" data-estado={estado}>
      {nParalelo > 1 ? (
        <span className="inline-flex items-end gap-0.5" role="img" aria-label={`${DESCRIPCION_SIGILO.paralelo}: ${nParalelo} agentes`}>
          {Array.from({ length: Math.min(nParalelo, 4) }, (_, i) => (
            <svg
              key={i}
              width={tamano * 0.62}
              height={tamano * 0.62}
              viewBox="0 0 48 48"
              fill="none"
              stroke="var(--tiza)"
              strokeWidth={3}
              strokeLinecap="round"
              strokeLinejoin="round"
              className={sobrio ? '' : 'latido'}
              style={{ animationDelay: `${i * 180}ms` }}
              aria-hidden
            >
              <Trazos estado="paralelo" />
            </svg>
          ))}
        </span>
      ) : (
        <svg
          ref={raiz}
          width={tamano}
          height={tamano}
          viewBox="0 0 48 48"
          fill="none"
          stroke={color}
          strokeWidth={2.4}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={estado === 'desconectado' ? '2 3.2' : undefined}
          role="img"
          aria-label={DESCRIPCION_SIGILO[estado]}
          style={{ overflow: 'visible', opacity: estado === 'desconectado' ? 0.75 : 1 }}
        >
          <g className="cuerpo">
            <circle className="destello" cx="24" cy="24" r="23" fill="var(--tiza)" stroke="none" opacity="0" />
            <Trazos estado={estado} />
          </g>
        </svg>
      )}
      <span className="solo-lector" aria-live="polite">
        {anuncio}
      </span>
    </span>
  )
}
