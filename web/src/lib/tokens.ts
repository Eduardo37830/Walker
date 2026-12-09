// Lectura de los tokens de tokens.css para dibujar en canvas/WebGL (sigma no entiende var()).
const cache = new Map<string, string>()

export function token(nombre: string): string {
  let v = cache.get(nombre)
  if (!v) {
    v = getComputedStyle(document.documentElement).getPropertyValue(nombre).trim() || '#ffffff'
    cache.set(nombre, v)
  }
  return v
}

/** #rrggbb + alfa → rgba() */
export function conAlfa(hex: string, a: number): string {
  const h = hex.replace('#', '')
  const n = h.length === 3 ? h.split('').map((c) => c + c).join('') : h.slice(0, 6)
  const r = parseInt(n.slice(0, 2), 16)
  const g = parseInt(n.slice(2, 4), 16)
  const b = parseInt(n.slice(4, 6), 16)
  return `rgba(${r},${g},${b},${a})`
}
