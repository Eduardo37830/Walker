import type { Cita } from '../api/tipos'

export const RE_CITA = /\[([EHL]):([^\]\s]+)\]/g

/** Convierte [E:id] en enlaces markdown «cita:E:id» que ChipCita renderiza como chip. */
export function citasAMarkdown(texto: string): string {
  return texto.replace(RE_CITA, (_, t: string, id: string) => `[${t}:${id}](cita:${t}:${encodeURIComponent(id)})`)
}

export function leerHrefCita(href: string | undefined): Cita | null {
  if (!href?.startsWith('cita:')) return null
  const [, tipo, ...resto] = href.split(':')
  if (tipo !== 'E' && tipo !== 'H' && tipo !== 'L') return null
  return { tipo, id: decodeURIComponent(resto.join(':')) }
}

/** Mientras llegan tokens, una cita puede venir a medias («[E:kethr»): no la mostramos cruda. */
export function ocultarCitaIncompleta(texto: string): string {
  return texto.replace(/\[[EHL]?(:[^\]\s]*)?$/, '')
}
