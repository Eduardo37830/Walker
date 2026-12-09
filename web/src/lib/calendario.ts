import type { Calendario, Era } from '../api/tipos'

/** Era que contiene un año absoluto (inicio inclusivo, fin exclusivo). */
export function eraDe(anio: number, cal: Calendario | null | undefined): Era | null {
  if (!cal) return null
  return cal.eras.find((e) => anio >= e.inicio_absoluto && (e.fin_absoluto === null || anio < e.fin_absoluto)) ?? null
}

/**
 * Notación del calendario para el cursor («312 TC»). Cuando la API trae `fecha` se usa esa;
 * esto es solo para años arbitrarios del cursor. Convención: años contados desde el inicio de la era.
 */
export function formatearAnio(anio: number | null, cal: Calendario | null | undefined): string {
  if (anio === null) return '—'
  const era = eraDe(anio, cal)
  if (!era) return String(anio)
  return `${anio - era.inicio_absoluto} ${era.abrev}`
}
