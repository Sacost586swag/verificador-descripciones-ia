# Spec 04: Entrenamiento y evaluación. Diseño

## Arquitectura

```mermaid
flowchart TD
  FC[(features.csv)] --> LD[carga y guardas]
  AF[(anotaciones_finales.csv)] --> LD
  RJ[(reglas.jsonl)] --> LD
  LD --> SP[particion.py: split]
  SP --> SY[(split.yaml congelado)]
  SY --> AU[aumento.py: augment solo familias de entrenamiento]
  AU --> SI[(sinteticos.csv)]
  SY --> TR[entrenamiento.py: GridSearchCV por pliegues precalculados]
  SI -.->|solo filas de entrenamiento de cada pliegue| TR
  TR --> TH[umbral sobre OOF]
  TH --> MD[(models/*.joblib + metadatos.json + mejor_modelo.json)]
  MD --> EV[evaluacion.py: evaluate sobre test]
  SY --> EV
  RJ --> EV
  EV --> MJ[(reports/metrics.json)]
  EV --> MM[(reports/matriz_confusion.md + analisis_errores.csv + tablas/)]
  MJ --> FG[figuras.py: figures]
  FG --> FI[(reports/figures/*.png)]
```

El test solo entra en `evaluate`. `train` recibe únicamente filas de las familias de entrenamiento.

## Módulos (`src/ia5/`)

| Módulo | Responsabilidad |
|---|---|
| `particion.py` | Algoritmo de selección del test, pliegues, validación y congelado |
| `entrenamiento.py` | Carga con guardas, `GridSearchCV` con pliegues precalculados, umbral OOF, persistencia |
| `aumento.py` | Inyección de errores sintéticos y recalculo de features |
| `evaluacion.py` | Líneas base, métricas, matriz, bootstrap, permutación, tasas, análisis de errores, `metrics.json` |
| `figuras.py` | Figuras con matplotlib (backend `Agg`, DPI fijo) |

## Algoritmo de partición

1. Entrada: descripciones con `analisis: true`, número por familia, positivos y negativos por familia (de `anotaciones_finales.csv`).
2. Candidatos: todas las combinaciones de `n_familias_test` familias, excluyendo `familias_no_test` (lista configurable, vacía por defecto; si Vehículos Nuevos debe quedar siempre en entrenamiento es POR DECIDIR en T04-03).
3. Filtro: el peso del candidato está en `proporcion_objetivo ± tolerancia`; test y resto tienen al menos `min_por_clase` ejemplos de cada clase.
4. Orden: los candidatos se ordenan de forma lexicográfica por `familia_id` y se barajan con `numpy.random.default_rng(42)`. Se toma el primero que cumple.
5. Si no hay candidatos: aborta con el mejor candidato y la causa; el grupo decide si ampliar la tolerancia, y se anota en `historial`.
6. Pliegues: `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)` sobre las filas de entrenamiento con `y` = etiqueta y grupo = familia. Se guardan las familias de validación de cada pliegue. Cada validación debe tener al menos `min_por_clase` ejemplos de cada clase.
7. Se escribe `split.yaml` con `congelado: true` solo con la opción `--congelar`; los pasos 1 a 6 sin congelar sirven para ensayar.

La elección usa solo conteos y etiquetas, nunca resultados de modelos.

## Esquemas de archivos

### `configs/split.yaml`

| Campo | Tipo |
|---|---|
| `semilla` | int (42) |
| `congelado` | bool |
| `fecha_utc` | str |
| `criterios` | `{n_familias_test, proporcion_objetivo, tolerancia, min_por_clase, familias_no_test}` |
| `familias_test` | lista de str |
| `familias_train` | lista de str |
| `conteo_por_familia` | mapa `familia_id` a `{n, con_error, sin_error}` |
| `proporcion_test_real` | float |
| `hash_descripciones` | str (SHA-256 de los `id_descripcion` ordenados con `analisis: true`) |
| `pliegues` | lista de `{pliegue, familias_validacion}` |
| `historial` | lista de `{fecha_utc, motivo, usuario}` |

### `configs/entrenamiento.yaml`

`semilla` (int), `scoring` (`f1` con `pos_label=con_error`), `bootstrap` (`{B, nivel, semilla}`), `permutacion` (`{n_repeats, semilla}`), `arbol_decision` (rejilla: `criterion`, `max_depth`, `min_samples_leaf`, `min_samples_split`, `class_weight`, `ccp_alpha`), `random_forest` (rejilla: `n_estimators`, `max_depth`, `min_samples_leaf`, `max_features`, `class_weight`), `aumento` (`{proporciones, tipos, semilla}`). Los valores de las rejillas, `B` y `n_repeats` son POR DECIDIR y se fijan antes de mirar el test (T04-01).

### `data/features/features.csv` y `sinteticos.csv`

Esquema de `features.csv` en el spec 03. `sinteticos.csv` añade `sintetico = 1`, `familia_origen`, `id_descripcion_origen`, `tipo_inyectado`, `descripcion` y el valor `con_error` en `etiqueta`.

### `models/`

| Archivo | Contenido |
|---|---|
| `arbol_decision.joblib`, `random_forest.joblib` | Pipeline de scikit-learn (preprocesado más estimador) |
| `arbol_decision_aug.joblib`, `random_forest_aug.joblib` | Variantes con aumento |
| `metadatos.json` | Por modelo: `sklearn_version`, `semilla`, `hiperparametros`, `features` (orden), `umbral`, `hash_entrenamiento`, `fecha_utc`, `variante` |
| `mejor_modelo.json` | `nombre`, `criterio` (F1 de `con_error` OOF), `valor_oof` |

### `reports/metrics.json`

| Sección | Contenido |
|---|---|
| `meta` | `version_esquema`, `generado_utc`, `semilla`, `git_commit` (o null), `parcial` (bool), `cobertura_anotacion` |
| `tarea` | `aprendizaje`, `tarea`, `clase_positiva` |
| `datos` | Resumen de ENT-002 |
| `particion` | `familias_test`, `familias_train`, `n_train`, `n_test`, `pliegues` |
| `busqueda` | Por modelo: rejilla, mejores hiperparámetros, F1 medio y desviación por pliegue, umbral, F1 OOF |
| `test` | Por modelo (`mayoritaria`, `reglas`, `arbol_decision`, `random_forest` y variantes `_aug`): `accuracy`, `por_clase` (`precision`, `recall`, `f1`, `soporte`), `macro` (`precision`, `recall`, `f1`), `matriz` (`etiquetas`, `absoluta`, `normalizada`), `ic95` (mismas métricas), `indefinidas` |
| `comparacion` | Diferencias frente a reglas con IC, `ml_supera_reglas`, `ic_excluye_cero` |
| `importancia` | Por modelo: `validacion` y `test` (media y desviación por feature) |
| `tasas_error` | `por_modelo`, `por_tipo`, `por_modelo_y_tipo`, con IC; versión `anotacion` y versión `reglas` |
| `reglas_por_tipo` | Por tipo y por `regla_id`: precisión, recall, soporte |
| `aumento` | Comparación sin y con sintéticos sobre el mismo test |
| `analisis_errores` | Conteos y ruta de `analisis_errores.csv` |

Orden de las matrices: filas = etiqueta real (`sin_error`, `con_error`), columnas = etiqueta predicha. La normalizada divide cada fila por su suma. Una fila de suma 0 se informa como `null`, no 0.

### Figuras (`reports/figures/`)

| Archivo | Contenido |
|---|---|
| `fig01_balance_clases.png` | Clases por familia y por modelo |
| `fig02_matriz_absoluta.png` | Matriz absoluta del mejor modelo |
| `fig03_matriz_normalizada.png` | Matriz normalizada del mejor modelo |
| `fig04_matrices_lineas_base.png` | Matrices de la clase mayoritaria y de las reglas |
| `fig05_f1_comparacion_ic.png` | F1 `con_error` y macro de todos los modelos con IC |
| `fig06_tasa_error_modelo.png` | Tasa de error por modelo generador |
| `fig07_tasa_error_tipo_modelo.png` | Tasa por tipo y modelo |
| `fig08_importancia_permutacion.png` | Importancia por permutación |
| `fig09_busqueda_cv.png` | F1 de validación por hiperparámetros |
| `fig10_aumento_sintetico.png` | Sin y con sintéticos sobre el mismo test |

### `reports/tablas/`

CSV y Markdown generados desde `metrics.json` para el artículo: datos, hiperparámetros finales, métricas por clase y macro, tasas, reglas por tipo. Los escribe `evaluate`; nadie los edita a mano (spec 06).

### Otros archivos que escribe `evaluate`

| Archivo | Contenido |
|---|---|
| `reports/evaluaciones.log` | Una línea JSON por ejecución: fecha UTC, hash de `split.yaml`, hash de `models/metadatos.json`, `repeticion` (bool) |
| `reports/manifiesto.json` | Versiones del entorno y SHA-256 de las entradas (esquema en el spec 06) |
| `reports/matriz_confusion.md` | Matrices, definición y costo cualitativo de FP y FN, relación con las métricas, sección «Mejoras propuestas» vacía |
| `reports/analisis_errores.csv` | FP, FN y errores humanos que las reglas no ven |

## Entrenamiento

- Preprocesado en un `Pipeline` de scikit-learn: `ColumnTransformer` solo para pasar columnas `x_*` en el orden registrado. Los árboles no necesitan escalado.
- `GridSearchCV(cv=<pliegues precalculados>, scoring=F1 con_error, refit=True, n_jobs=1 o fijo, random_state=42 en los estimadores)`.
- Pliegues precalculados: lista de pares (índices de entrenamiento, índices de validación) construida desde `split.yaml`. En la variante con aumento, los índices de entrenamiento incluyen los sintéticos cuya `familia_origen` está en las familias de entrenamiento del pliegue. Los índices de validación solo contienen filas reales.
- Umbral: se calcula con `predict_proba` OOF del mejor estimador por pliegue; se barre el conjunto de probabilidades únicas.
- Reajuste final: con las mejores hiperparámetros sobre todas las filas de entrenamiento (más sintéticos en la variante).

## Evaluación

- Predicción del test con el umbral congelado.
- Métricas con `sklearn.metrics` y `zero_division` explícito; una métrica indefinida se guarda como `null` y se lista en `indefinidas`.
- Bootstrap: B réplicas; en cada una se remuestrean con reemplazo los `columna_id` del test y se usan todas sus descripciones; las métricas de todos los modelos se calculan sobre la misma réplica. Las réplicas sin una clase se descartan y se cuentan.
- Permutación: `sklearn.inspection.permutation_importance` con `scoring` F1 de `con_error`, sobre las predicciones OOF y sobre el test.
- Tasas: proporción de `con_error` y de cada `err_*` con las etiquetas finales.
- Reglas por tipo: matriz 2x2 por tipo entre `activada` y `err_<tipo>`, descartando las no evaluables (se informan aparte).

## Manejo de errores

| Situación | Comportamiento |
|---|---|
| Fila con `datos_origen` distinto de `real` | Aborta, no escribe `reports/` |
| Descripciones sin etiqueta final | Aborta con el conteo; con `--parcial` continúa y marca `parcial: true` |
| Test o validación sin una clase | `split` aborta con el motivo |
| Menos de 5 familias de entrenamiento | `split` aborta |
| `split.yaml` congelado | `split` rechaza sin `--forzar` |
| Versión de scikit-learn distinta | La carga del modelo aborta |
| Métrica indefinida | `null` más entrada en `indefinidas` |
| Réplica de bootstrap sin una clase | Se descarta y se cuenta en `replicas_invalidas` |
| Dos familias con el mismo `familia_id` | La carga aborta |

## Estrategia de pruebas

| Archivo | Prueba obligatoria |
|---|---|
| `test_particion.py` | **Ausencia de familias compartidas entre entrenamiento y test**; ninguna familia compartida entre entrenamiento y validación en cada pliegue; determinismo con semilla 42; peso del test dentro de la tolerancia; rechazo con `congelado: true`; aborto por clases insuficientes |
| `test_entrenamiento.py` | `train` no recibe filas de test; pliegues precalculados; los sintéticos solo aparecen en entrenamiento de los pliegues; el umbral usa OOF; semillas fijas dan el mismo modelo |
| `test_metricas.py` | Matriz y métricas sobre un caso hecho a mano; filas normalizadas suman 1; división por cero marcada como indefinida |
| `test_bootstrap.py` | La unidad remuestreada es `columna_id`; reproducible; réplicas pareadas |
| `test_guardas.py` | `fixture` aborta sin escribir en `reports/`; `--parcial` marca `parcial: true`; datos degenerados |
| `test_aumento.py` | Solo parte de `sin_error` y de familias de entrenamiento; rótulo `sintetico`; features recalculadas |
| `test_figuras.py` | Cada figura se crea; ejes con etiquetas «Etiqueta real (anotación manual)» y «Etiqueta predicha» |

## Decisiones y supuestos

- La clase positiva es `con_error`; la métrica de selección es F1 de esa clase porque el falso negativo es el error más caro.
- El umbral nace del OOF y no del test. Las reglas no llevan umbral aprendible; su tolerancia, si se calibra, usa solo familias de entrenamiento (spec 03).
- Un resultado desfavorable para el clasificador se reporta tal cual.
- La inyección sintética imita patrones que las reglas también conocen. Se advierte esta limitación en el informe del experimento.
