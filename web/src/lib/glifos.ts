// Un glifo por tipo raíz (WALKER.md §14.3). Trazos de tiza en una caja de 24×24.
// Las raíces que no conocemos (paquetes nuevos o tipos inventados) reciben un polígono estable.
const GLIFOS: Record<string, string> = {
  personaje: '<circle cx="12" cy="8" r="3.6"/><path d="M5 20.5c.8-4.2 3.6-6.5 7-6.5s6.2 2.3 7 6.5"/>',
  lugar: '<path d="M12 21.5s-6.5-6.2-6.5-11.5a6.5 6.5 0 0 1 13 0c0 5.3-6.5 11.5-6.5 11.5z"/><circle cx="12" cy="10" r="2.2"/>',
  faccion: '<path d="M6 21.5V3.5"/><path d="M6 4.5h12l-2.6 4 2.6 4H6"/>',
  cultura: '<path d="M3 20.5 12 4.5l9 16z"/><path d="M9.5 20.5 12 15.5l2.5 5"/>',
  evento: '<path d="M12 2.5l2.2 7.3 7.3 2.2-7.3 2.2-2.2 7.3-2.2-7.3L2.5 12l7.3-2.2z"/>',
  era: '<path d="M6.5 3h11M6.5 21h11"/><path d="M8 3c0 5 8 6 8 9s-8 4-8 9M16 3c0 5-8 6-8 9s8 4 8 9"/>',
  idioma: '<path d="M4 4.5h16v11H10l-6 4.5z"/><path d="M8 9h8M8 12h5"/>',
  artefacto: '<path d="M7 4h10l3.5 5L12 20.5 3.5 9z"/><path d="M3.5 9h17M9.5 4 12 9l2.5-5M12 9v11.5"/>',
  sistema: '<circle cx="12" cy="12" r="8.5"/><path d="M12 6.5l5 9H7z"/>',
  criatura: '<path d="M2.5 15c3-6 6.3-6 9.5 0s6.5 6 9.5 0"/><path d="M8 10.5 10 5l3 4"/>',
}

function poligono(raiz: string): string {
  let h = 0
  for (const ch of raiz) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  const lados = 3 + (h % 5)
  const pts = Array.from({ length: lados }, (_, i) => {
    const a = (i / lados) * Math.PI * 2 - Math.PI / 2
    return `${(12 + 8.5 * Math.cos(a)).toFixed(2)},${(12 + 8.5 * Math.sin(a)).toFixed(2)}`
  })
  return `<polygon points="${pts.join(' ')}"/><circle cx="12" cy="12" r="1.6"/>`
}

export function trazosGlifo(raiz: string): string {
  return GLIFOS[raiz] ?? poligono(raiz)
}

const cacheUri = new Map<string, string>()

/** SVG blanco sobre transparente (sigma lo tiñe con el color del pictograma). */
export function glifoDataUri(raiz: string): string {
  let u = cacheUri.get(raiz)
  if (!u) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">${trazosGlifo(raiz)}</svg>`
    u = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
    cacheUri.set(raiz, u)
  }
  return u
}
