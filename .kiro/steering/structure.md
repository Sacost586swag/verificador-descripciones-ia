---
inclusion: always
---

# Estructura del repositorio

```
configs/    sources.yaml  models.yaml  units.yaml  split.yaml  prompts_es.yaml
            [extensión] reglas.yaml  entrenamiento.yaml
data/       raw/ (fuera de git)  [extensión] processed/ (fuera de git)
            samples/  profiles/  descriptions/descriptions.jsonl  annotations/  features/
src/ia5/    módulos del paquete (ver tabla)
tests/      pruebas; tests/fixtures/ con datos rotulados FIXTURE_
models/     modelos entrenados (.joblib) y metadatos
reports/    metrics.json  figures/  [extensión] tablas/
web/        React + Vite + TypeScript + Tailwind
docs/       guia_anotacion.md  declaracion_uso_ia.md  trazabilidad.md  y notas de decisión
.kiro/      steering/ y specs/
```

Las líneas marcadas `[extensión]` no están en el contrato original. Hay que confirmarlas con el grupo (ver «Contradicciones y vacíos» en la entrega de este turno). Si se rechazan, los datos de `processed/` pasan a `data/raw/normalizado/` y los parámetros de reglas y entrenamiento a `configs/models.yaml` y `configs/split.yaml`.

## Módulos de `src/ia5`

| Módulo | Función | Spec |
|---|---|---|
| `cli.py`, `__main__.py` | Subcomandos del contrato | todas |
| `config.py`, `azar.py` | Carga y validación de YAML, semilla global | 01 |
| `descarga.py`, `normalizacion.py`, `exclusion.py` | Descarga, normalización, exclusión de columnas sensibles | 01 |
| `tipos.py`, `perfilado.py`, `muestreo.py`, `corpus.py` | Tipo lógico, perfil de verdad, muestra, resumen del corpus | 01 |
| `prompts_es.py`, `clientes.py`, `generacion.py`, `registro.py`, `piloto.py` | Generación con AutoDDG | 02 |
| `catalogo.py`, `afirmaciones.py`, `reglas.py`, `rasgos.py`, `anotacion.py` | Catálogo, extracción de afirmaciones, reglas, features, anotación | 03 |
| `particion.py`, `entrenamiento.py`, `aumento.py`, `evaluacion.py`, `figuras.py` | Partición, entrenamiento, evaluación | 04 |
| `prediccion.py`, `api/` | Predicción compartida por CLI y API | 05 |
| `reproducir.py` | Comando `reproduce` y verificación de entregables | 06 |

## Qué se versiona

- En git: `configs/`, `data/samples/`, `data/profiles/`, `data/descriptions/`, `data/annotations/`, `data/features/`, `models/`, `reports/`, `docs/`, código, `.env.example`, `requirements.txt`.
- Fuera de git: `data/raw/`, `data/processed/`, `.env`, `web/node_modules/`, `web/dist/`.
- Los datos originales se reemplazan por el enlace oficial, la fecha de descarga y el SHA-256 en `configs/sources.yaml` y `data/profiles/manifiesto_fuentes.json`.

## Specs (orden de dependencia)

1. `01-datos-y-perfil`
2. `02-generacion-autoddg`
3. `03-reglas-y-anotacion`
4. `04-entrenamiento-evaluacion`
5. `05-api-interfaz`
6. `06-reproducibilidad-entregables`

Cada spec tiene `requirements.md`, `design.md` y `tasks.md`. Las tareas con prefijo `[HUMANO]` solo las puede hacer una persona.
