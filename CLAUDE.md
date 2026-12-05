# IA5 verificador de descripciones

Fuente de verdad: `.kiro/steering/` y `.kiro/specs/`. Planes: `docs/superpowers/plans/`.

@.kiro/steering/product.md
@.kiro/steering/alcance.md
@.kiro/steering/integridad-academica.md
@.kiro/steering/structure.md
@.kiro/steering/tech.md
@.kiro/steering/datos.md
@.kiro/steering/experimento-ml.md
@.kiro/steering/frontend.md

## Reglas de trabajo
- Python 3.12 en `.venv`. Ejecutar: `.venv/Scripts/python -m ia5 ...`, pruebas `.venv/Scripts/python -m pytest -q`.
- Nunca inventar anotaciones, métricas, resultados ni referencias. Ningún LLM etiqueta ni verifica.
- Nunca escribir en `data/annotations/` desde código o agentes salvo `annotation-sheet`/`merge-annotations`/API de anotación.
- Pruebas sin red ni claves; fixtures `tests/fixtures/FIXTURE_*`.
- Tareas `[HUMANO]` no las hace un agente. Al terminar una tarea, marcar su casilla en `.kiro/specs/*/tasks.md`.
- Dependencia nueva fuera de `tech.md`: preguntar antes.
