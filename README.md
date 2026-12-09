# IA5: detección de errores en las descripciones generadas por IA

Trabajo de investigación de Inteligencia Artificial (ICC604, Universidad del Azuay).

**Objetivo.** Construir un verificador que detecte cuándo la descripción de una columna que genera una IA contradice los datos, y medir con qué frecuencia ocurre en distintos modelos.

## Artículo y experimento del grupo 1 (IA_IA05_G01)

Repositorio: <https://github.com/Sacost586swag/verificador-descripciones-ia>. Integrantes: Sebastián Acosta, Joaquín Méndez y Juan Pesántez.

Los resultados del artículo (237 descripciones de Claude Haiku, Sonnet y Opus sobre 14 tablas del SRI y del SERCOP, árbol de decisión y random forest, matriz de confusión sobre 4 tablas retenidas) están en la carpeta [`experimento/`](experimento/). Para reproducirlos paso a paso, incluida la matriz de confusión, sigan [`experimento/README_experimento.md`](experimento/README_experimento.md):

```powershell
.\.venv\Scripts\python experimento/02_experimento.py
.\.venv\Scripts\python -m streamlit run experimento/app.py
```

## Estado del proyecto

Este README no repite resultados. Los números salen de `reports/metrics.json`, que solo existe cuando se han generado y anotado las descripciones reales y se ha ejecutado `python -m ia5 evaluate`. Si ese archivo no está, todavía no hay resultados.

| Paso del tema | Qué hay en el repositorio |
|---|---|
| 1. Catalogar tipos de error | Cinco tipos (`RANGO_FECHAS`, `UNIDADES`, `VALOR_INEXISTENTE`, `TIPO_COLUMNA`, `CIFRAS`) en `src/ia5/catalogo.py` y `docs/guia_anotacion.md` |
| 2. Generar descripciones con varios modelos | Generador sobre AutoDDG con prompts en español: `python -m ia5 generate`. Requiere claves (ver «Qué hace una persona») |
| 3. Verificar contra el perfil estadístico | Perfil de verdad del corpus (`data/profiles/`), cinco reglas y un clasificador propio (árbol de decisión y random forest) |
| 4. Anotar a mano una muestra | Hoja de anotación ciega, segundo anotador, kappa de Cohen y la vista **Anotar** de la interfaz |
| 5. Tasa de error por modelo y por tipo | `python -m ia5 evaluate` escribe `reports/metrics.json`, `reports/tablas/` y `reports/matriz_confusion.md` |

El corpus de datos (familias y columnas) está resumido en `data/profiles/resumen_corpus.json`.

## Qué hace una persona (no lo hace ningún agente)

Estos pasos requieren decisiones, claves o anotación humana, y ningún LLM etiqueta ni verifica:

1. Confirmar licencias y unidades en `configs/sources.yaml` y `configs/units.yaml`.
2. Elegir el modelo de OpenRouter y el de Ollama en `configs/models.yaml` y poner las claves en `.env`.
3. Generar el piloto (`generate --piloto`), anotarlo y decidir la condición con o sin perfil.
4. Generar las descripciones completas y anotarlas todas, con un segundo anotador sobre el 20 %.
5. Revisar `configs/entrenamiento.yaml` (estado `revisado`) y congelar la partición con `split --congelar`.
6. Interpretar los resultados, escribir el artículo y la bibliografía, y grabar el video.

El detalle de cada tarea está en `.kiro/specs/*/tasks.md` (las humanas llevan `[HUMANO]`).

## Requisitos

- Python 3.12 (el proyecto se desarrolló con 3.12.10).
- Node 20 o superior para la interfaz (se probó con Node 24).
- Git, para instalar AutoDDG en un commit fijo.

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm --prefix web ci
```

`requirements.txt` fija todas las versiones con `==`. AutoDDG se instala desde GitHub en el commit `f286ac697bdb0a199eac1ce0778401f30341b4bb` (la versión 0.1.2 de PyPI no sirve). Se fijan `openai==1.61.0` y `scikit-learn==1.6.1`.

Copie `.env.example` a `.env` y complete las claves solo si va a generar descripciones. `.env` nunca se versiona.

## Demostración (sin claves ni red)

```powershell
npm --prefix web run build
.\.venv\Scripts\python -m ia5.api
```

Abra `http://127.0.0.1:8000`. Tres vistas:

- **Verificar**: subir un CSV o elegir una tabla del corpus, ingresar o elegir una descripción y ver etiqueta, probabilidad, reglas activadas con el fragmento resaltado y features.
- **Resultados**: matriz de confusión absoluta y normalizada, métricas por clase y macro, líneas base y tasas de error por modelo y por tipo.
- **Anotar**: siguiente ítem y guardar anotación, sin mostrar el modelo ni el veredicto de las reglas.

Con claves ausentes la generación se deshabilita y la interfaz lo explica. En desarrollo: `npm --prefix web run dev` (Vite con proxy a la API).

## Pipeline completo

Todos los comandos son `python -m ia5 <comando>`. «Red» y «claves» indican qué necesita cada uno.

| # | Comando | Red | Claves | Qué hace |
|---|---|---|---|---|
| 1 | `download` | sí | no | Descarga los archivos de `configs/sources.yaml` y registra SHA-256 |
| 2 | `normalize` | no | no | Fechas a ISO, decimales con punto, exclusión de columnas personales |
| 3 | `profile` | no | no | Perfil de verdad sobre el archivo completo y muestra de 20 filas |
| 4 | `generate --piloto` y `generate` | sí o local | sí | Genera descripciones con los tres modelos (`--si` para llamar de verdad) |
| 5 | `annotation-sheet` | no | no | Hoja de anotación ciega por anotador, con clave aparte |
| 6 | (anotación humana) | no | no | Con la guía `docs/guia_anotacion.md` |
| 7 | `merge-annotations` | no | no | Valida, calcula el kappa de Cohen y fusiona las etiquetas finales |
| 8 | `split --congelar` | no | no | Test retenido de unas 4 familias y pliegues por familia |
| 9 | `rules` | no | no | Verificador de reglas (línea base) |
| 10 | `features` | no | no | Features contra el perfil de verdad |
| 11 | `augment` | no | no | Errores sintéticos solo de familias de entrenamiento (experimento secundario) |
| 12 | `train` y `train --con-aumento` | no | no | Árbol y random forest con `GridSearchCV`, umbral por validación |
| 13 | `evaluate` | no | no | Métricas sobre el test, matriz, tasas por modelo y tipo |
| 14 | `figures` | no | no | Las diez figuras de `reports/figures/` |
| 15 | `predict` | no | no | Verifica una descripción desde la terminal |
| 16 | `reproduce` | no | no | Regenera y compara con lo versionado |

Los pasos 1 a 3 necesitan `data/raw/` (fuera de git). Los pasos 4 y 6 producen archivos versionados (`data/descriptions/descriptions.jsonl`, `data/annotations/`). **Del paso 7 en adelante todo parte de archivos versionados.**

## Reproducir los resultados y la matriz de confusión

```powershell
python -m ia5 reproduce          # sin red, sin claves y sin data/raw
python -m ia5 reproduce --retrain  # repite también la búsqueda de hiperparámetros
python -m ia5 reproduce --check    # lista lo que falta para entregar
```

`reproduce` regenera reglas y features desde los perfiles y las descripciones versionados, comprueba que coinciden con lo versionado, recalcula las métricas con los modelos guardados y la partición congelada, regenera las figuras y compara con `reports/metrics.json` (conteos exactos, reales con tolerancia 1e-6). Termina con `OK` o con la lista de diferencias. Solo reescribe `reports/` con `--actualizar`.

La matriz de confusión del mejor modelo, absoluta y normalizada, queda en:

- `reports/figures/fig02_matriz_absoluta.png`
- `reports/figures/fig03_matriz_normalizada.png`
- `reports/matriz_confusion.md` (matrices, significado y costo de falsos positivos y negativos, relación con precision, recall y F1)

y se ve también en la vista **Resultados** de la interfaz. Las tablas del artículo están en `reports/tablas/`.

La generación de descripciones no se reproduce: depende de modelos externos no deterministas. Por eso `descriptions.jsonl` se versiona con el prompt, el modelo, su versión, la temperatura y la fecha de cada descripción.

## Decisiones del experimento

- Unidad: la descripción de una columna. Etiqueta binaria `con_error` / `sin_error`, contra el perfil de **verdad** (código propio sobre el archivo completo), no contra el perfil que recibió el generador.
- Tres modelos generadores: Claude (Claude Code), uno de OpenRouter y uno local pequeño de Ollama. El nombre del modelo no es feature.
- Partición por familia completa, test retenido elegido con semilla 42 y congelado en `configs/split.yaml`. Umbrales e hiperparámetros solo con validación.
- Líneas base: clase mayoritaria y verificador de reglas. Modelos propios: árbol de decisión y random forest. Métrica de selección: F1 de `con_error`.
- Intervalos bootstrap del 95 % remuestreando por columna. Si el clasificador no supera a las reglas, se reporta así.
- Semilla 42 en todo lo aleatorio (`src/ia5/azar.py` y `configs/entrenamiento.yaml`).

## Datos

Los datos originales no se versionan: se descargan con `python -m ia5 download` y se comprueban con SHA-256. Fuentes, licencias y huellas: `reports/tablas/fuentes.md` (se regenera con `evaluate`) y `configs/sources.yaml`. Se excluyen el catastro RUC por provincia y el listado de empresas fantasmas, y se eliminan columnas con RUC, cédula, nombres o razón social antes de perfilar y antes de enviar muestras a cualquier modelo.

Fuente principal: Datos Abiertos del SRI (<https://www.sri.gob.ec/datasets>). Complemento: SERCOP en formato OCDS (<https://data.open-contracting.org/en/publication/110>).

## Estructura

```
configs/   fuentes, modelos, prompts, unidades, reglas, entrenamiento y partición
data/      samples/ profiles/ descriptions/ annotations/ features/ (raw/ y processed/ fuera de git)
src/ia5/   código del paquete y API (src/ia5/api)
tests/     pruebas sin red ni claves (datos de prueba rotulados FIXTURE_)
models/    modelos entrenados y metadatos
reports/   metrics.json, tablas/, figures/, matriz_confusion.md
web/       interfaz React + Vite + TypeScript + Tailwind
docs/      guía de anotación, declaración de uso de IA, trazabilidad, medidas
.kiro/     steering y specs (requisitos, diseño y tareas)
```

## Pruebas

```powershell
.\.venv\Scripts\python -m pytest -q
npm --prefix web test
```

En equipos lentos, si vitest agota el tiempo al arrancar los workers, use `npm --prefix web test -- --no-file-parallelism`.

Ninguna prueba usa red ni claves, y ninguna escribe en `reports/`, `models/`, `data/annotations/` ni `configs/split.yaml` reales.

## Limitaciones

- La anotación no es totalmente ciega: el estilo de redacción puede delatar al modelo.
- La etiqueta depende de que el perfil de verdad sea correcto; por eso existe la verificación independiente del perfil (`T01-23`).
- Con pocos errores el kappa de Cohen puede salir bajo aunque el acuerdo observado sea alto.
- El test retenido tiene pocas descripciones y los intervalos serán anchos. El bootstrap por columna ignora la correlación por familia.
- Los features comparten lógica con las reglas: el clasificador puede no aportar sobre ellas.
- Los errores sintéticos imitan patrones que las reglas también conocen.

## Atribución y uso de IA

- El generador es AutoDDG (VIDA-NYU, Apache-2.0), DOI 10.1145/3786626; nuestro aporte es el verificador. Si se cita, compruebe el DOI en su fuente.
- El uso de IA como asistente de desarrollo se declara en `docs/declaracion_uso_ia.md`. Ninguna IA actúa como juez ni como verificador de las descripciones.
- Trazabilidad de requisitos: `docs/trazabilidad.md`.

## Licencia

Pendiente: la elige el grupo (`T06-07`). Hasta entonces el código no tiene licencia declarada.
