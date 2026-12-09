# Walker · instrucciones para asistentes de código

- Lee `WALKER.md` antes de cambiar la arquitectura. No agregues dependencias fuera del §4 sin justificarlo.
- **Invariante principal:** solo el nodo `aplicar` escribe en `canon.sqlite`, y solo cuando `decision_humana == "aprobar"`. Cualquier cambio que rompa esto es un error.
- Nunca escribas lógica atada a un género (`if genero == ...`): el género vive en `generos/*.yaml` y en la ontología del mundo.
- Las validaciones de tiempo, ontología, leyes y conflictos son **código determinista** con pruebas. No las reemplaces por llamadas al LLM.
- Todo acceso a modelos pasa por `walker.llm.llm` (adapter multi-proveedor). Los modelos corren en **LM Studio** (`localhost:1234`); no uses Ollama.
- Todo nuevo tool lleva schema Pydantic con `extra="forbid"` y una prueba.
- No generes imágenes ni mapas (fuera de alcance v1).
- Interfaz: usa solo los tokens de `web/src/tokens.css`; el ocre es exclusivo de acciones pendientes y el carmín de errores. Ningún color de tipo de entidad va fijo en código: se deriva de la ontología.
- Toda animación nace de un evento SSE real; nunca simules actividad. Anima solo `transform`/`opacity`, haz las coreografías interrumpibles y respeta el modo de movimiento sobrio.
- El contrato REST + SSE entre `api/` y `web/` está en `docs/api.md`; cámbialo ahí primero.
- Ejecuta `.venv\Scripts\python -m pytest -q` y `.venv\Scripts\ruff check .` antes de dar una tarea por terminada.
