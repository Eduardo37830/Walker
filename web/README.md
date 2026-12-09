# Walker · interfaz web

Estudio de construcción de mundos (cianotipo, WALKER.md §14). Vite + React 19 + TypeScript, Tailwind v4 limitado a los tokens de `src/tokens.css`, tipografías locales (Recursive y Literata, sin CDN).

Consulta el [contrato de la API](../docs/api.md) para conocer los endpoints REST y los eventos SSE, y la [guía técnica](../docs/guia-tecnica.md) para ubicar cada vista en el flujo del programa.

## Cómo correrlo

```bash
npm ci

# Con la API real (FastAPI en 127.0.0.1:8765)
npm run dev                                  # http://127.0.0.1:5173
VITE_API_URL=http://127.0.0.1:8765 npm run dev # bash

# Con el simulador local (solo desarrollo)
VITE_MOCK=1 npm run dev                      # bash
$env:VITE_MOCK='1'; npm run dev              # PowerShell

npm run build    # tsc -b + vite build → dist/
npm run lint     # oxlint
```

Vite escucha en `127.0.0.1` y usa el puerto 5173 por defecto. En PowerShell establece una URL de API personalizada con `$env:VITE_API_URL='http://127.0.0.1:8765'` antes de iniciar Vite. Si cambias el origen de la web, actualiza la lista de orígenes CORS en [api/main.py](../api/main.py).

La web usa la API real por defecto y muestra un aviso si falla la conexión. `VITE_MOCK=1` activa los datos simulados. Para compilar contra la API real, ejecuta `npm run build` con esa variable desactivada.

### Simulador («El Mar Partido»)

`src/api/mock/` sirve un mundo de unas 30 entidades y 18 eventos (eras EM −1200..0 y TC 0..), con Vaelm, Kethrin, Aldric, Nerea, la Marea Rota, la Hermandad del Faro y la Caída de la Primera Luna (330 TC). Los guiones SSE se eligen según el texto:

| Escribe… | Guion |
|---|---|
| «¿Quién gobernaba Vaelm cuando cayó la Primera Luna?» | Consulta con citas `[E:…]` y `[H:…]` como chips, y el cursor se mueve a 330 |
| «La diosa de las mareas muere en la Batalla de los Tres Soles» | Suceso grande: arquitecto, legislador ∥ historiador, guardián, cronista e interrupt. Luego aprobar, snapshot automático y aplicar, con «Deshacer» |
| «Haz que Tavi use la Marea Rota sin pagar el precio» | Violación de L-001: queda bloqueada y no hay interrupt |
| algo con «error» | Evento `error`, para probar los estados de fallo |
| Génesis (pestaña) | Propuesta de mundo, interrupt y mundo nuevo |

Las respuestas SSE se entregan como `ReadableStream`, así que pasan por el mismo parser que la API real.

## Estructura de `src/`

```
api/         tipos.ts (contrato), cliente.ts (REST), sse.ts (SSE sobre fetch POST),
             consultas.ts (TanStack Query + invalidaciones de api.md), mock/ (simulador)
estado/      Zustand: sesion, conversacion (despacha eventos SSE), sigilo (máquina de estados),
             efectos (fantasmas, entintado, coreografías), avisos (aria-live, toasts), acciones (restaurar)
componentes/ BarraSuperior, Sigilo (GSAP), Conversacion, PistaAgentes, ChipCita, HojaDeCambios,
             Cronoscopio (D3), CapaEfectos, Inspector, Lienzo, Paleta (cmdk), Avisos, Glifo
vistas/      Grafo (Sigma v3), Cronologia, Atlas, Leyes, Ontologia, Historial, Salud, Evaluacion, Genesis
lib/         colores (OKLCH desde la ontología), glifos, calendario, citas, navegar, ontologia, tokens
```

## Hecho

**P0**
- Tokens y layout de tres columnas. Por debajo de xl el inspector pasa a cajón, y por debajo de lg también la conversación.
- Conversación y pista de agentes por SSE, con citas como chips navegables.
- Hoja de cambios con fantasmas, consecuencias que se pueden desmarcar, nota de ajuste y atajos A/E/D/Esc. Deshacer restaura el snapshot automático.
- Cronoscopio D3 con eras, densidad, zoom con la rueda, cursor arrastrable, teclado y reproducción.
- Grafo Sigma con colores y glifos derivados de la ontología, filtro por tipo y vista por año.
- Inspector.
- Sigilo (GSAP) con sus estados.
- Vistas Atlas, Historial (comparar y restaurar) y Génesis.

**P1**
- Salud, Leyes, Ontología (como lista), Evaluación y paleta ⌘K.

**Movimiento**
- Modo sobrio (conmutador en la barra, que respeta `prefers-reduced-motion`). Toda coreografía nace de un evento SSE.

## No hecho / limitaciones

- No hay diagrama de agentes ni editor de ontología con React Flow (no se instaló). CodeMirror tampoco.
- `@react-sigma/core` y `motion` están instalados pero sin uso: Sigma se usa directamente y las animaciones van con GSAP o CSS.
- El simulador ignora la rama: todas las ramas comparten estado.
- No hay vista de Genealogía (P2).
- El lint deja algunos avisos no bloqueantes.
