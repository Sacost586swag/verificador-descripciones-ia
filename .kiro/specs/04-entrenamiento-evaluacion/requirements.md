# Spec 04: Entrenamiento y evaluación. Requisitos

Trazabilidad a la materia: MAT-01 a MAT-09, TEMA-4, TEMA-5.

## Glosario

- **Test retenido**: descripciones de unas 4 familias completas que no se usan para entrenar ni para elegir nada.
- **Pliegue**: partición de validación cruzada. Cada pliegue deja familias completas fuera del entrenamiento.
- **OOF**: predicciones fuera de pliegue sobre las filas de entrenamiento.
- **Sintético**: descripción creada por inyección de errores en el experimento secundario (`sintetico = 1`).
- **Clase positiva**: `con_error`.

## Historias de usuario

- **U1.** Como investigador, quiero un test que ninguna decisión haya visto, para que las métricas sean honestas.
- **U2.** Como investigador, quiero comparar el clasificador contra la clase mayoritaria y contra las reglas, con intervalos, para saber si aporta algo.
- **U3.** Como investigador, quiero la matriz de confusión absoluta y normalizada con su justificación, para el artículo y la rúbrica.
- **U4.** Como investigador, quiero la tasa de error por modelo generador y por tipo de error, para responder la pregunta del tema.
- **U5.** Como lector del repositorio, quiero poder regenerar todo con un comando, sin red ni claves.

## Criterios de aceptación (EARS)

### Tarea y datos

- **ENT-001.** THE SYSTEM SHALL documentar en `reports/metrics.json` el tipo de aprendizaje (supervisado) y la tarea (clasificación binaria de la descripción de una columna, clase positiva `con_error`).
- **ENT-002.** WHEN se ejecuta `evaluate`, THE SYSTEM SHALL escribir en `reports/metrics.json` la sección `datos` con origen de las fuentes, número de descripciones, columnas, familias y modelos, conteo y balance de clases total y por familia, por modelo y por tipo de error, y las operaciones de limpieza aplicadas.

### Partición sin fuga

- **ENT-003.** WHEN el usuario ejecuta `python -m ia5 split`, THE SYSTEM SHALL elegir con semilla 42 un test retenido de `n_familias_test` familias (por defecto 4) cuyo peso sea la proporción objetivo de las descripciones (por defecto 25 %, con una tolerancia configurable), aplicando el algoritmo determinista del diseño, y SHALL guardar el resultado en `configs/split.yaml`.
- **ENT-004.** WHEN se genera la partición, THE SYSTEM SHALL calcular con `StratifiedGroupKFold` de 5 particiones (grupo = familia, `shuffle=True`, semilla 42) los pliegues sobre las familias de entrenamiento y guardarlos en `split.yaml`.
- **ENT-005.** THE SYSTEM SHALL garantizar que ninguna familia aparece a la vez en entrenamiento y test, ni en entrenamiento y validación de un mismo pliegue, y una prueba SHALL fallar si ocurre.
- **ENT-009.** WHILE `split.yaml` tiene `congelado: true`, THE SYSTEM SHALL rechazar su regeneración sin la opción `--forzar` y SHALL registrar cualquier forzado en el campo `historial`.
- **ENT-022.** IF la partición candidata deja en test o en alguna validación menos de `min_por_clase` ejemplos de una clase, OR IF hay menos de 5 familias de entrenamiento, THEN THE SYSTEM SHALL abortar con el motivo, sin relajar criterios en silencio.

### Líneas base y modelos

- **ENT-006.** THE SYSTEM SHALL evaluar dos líneas base sobre el mismo test: la clase mayoritaria del entrenamiento y el verificador de reglas (spec 03).
- **ENT-007.** WHEN el usuario ejecuta `python -m ia5 train`, THE SYSTEM SHALL entrenar un árbol de decisión y un random forest de scikit-learn con `GridSearchCV`, con los pliegues de `split.yaml`, `scoring` F1 de la clase `con_error` y los espacios de búsqueda de `configs/entrenamiento.yaml`, y SHALL registrar la búsqueda completa y los valores finales.
- **ENT-008.** THE SYSTEM SHALL elegir el umbral de decisión maximizando F1 de `con_error` solo sobre las predicciones OOF del entrenamiento (ante empate, el menor umbral) y fijarlo antes de evaluar el test.
- **ENT-024.** THE SYSTEM SHALL elegir el modelo final entre árbol y random forest por el F1 de `con_error` OOF y SHALL registrar su nombre en `models/mejor_modelo.json`. THE SYSTEM SHALL NOT usar el test para elegir.
- **ENT-019.** WHEN termina `train`, THE SYSTEM SHALL guardar cada modelo con `joblib` en `models/` junto con `models/metadatos.json` (versión de scikit-learn, semilla, hiperparámetros finales, lista ordenada de features, umbral, hash del conjunto de entrenamiento, fecha UTC). IF la versión de scikit-learn instalada difiere de la guardada, THEN THE SYSTEM SHALL abortar la carga con un mensaje claro.
- **ENT-010.** THE SYSTEM SHALL NOT pasar a `train` los índices ni las filas del test.

### Evaluación

- **ENT-011.** WHEN el usuario ejecuta `python -m ia5 evaluate`, THE SYSTEM SHALL calcular sobre el test, para la clase mayoritaria, las reglas, el árbol y el random forest: accuracy, precision, recall y F1 por clase y macro, y la matriz de confusión absoluta y normalizada por fila, con las etiquetas `sin_error` y `con_error` y el soporte de cada clase.
- **ENT-012.** THE SYSTEM SHALL calcular intervalos de confianza del 95 % por bootstrap de percentiles remuestreando por columna (`columna_id`), con semilla 42 y `B` de `entrenamiento.yaml`, y la diferencia de F1 de `con_error` y de F1 macro entre cada modelo y las reglas, en réplicas pareadas.
- **ENT-013.** THE SYSTEM SHALL calcular la importancia por permutación de cada feature con el F1 de `con_error` como métrica, con `n_repeats` y semilla fijos, sobre las predicciones OOF de validación y sobre el test, y reportar ambas por separado.
- **ENT-018.** THE SYSTEM SHALL escribir `ml_supera_reglas` (booleano) y `ic_excluye_cero` (booleano) en `comparacion`, calculados de la diferencia de F1 de `con_error` y su intervalo, sin texto interpretativo. IF el modelo no supera a las reglas, THEN THE SYSTEM SHALL conservar ese resultado.
- **ENT-021.** IF alguna fila usada tiene `datos_origen` distinto de `real`, THEN THE SYSTEM SHALL abortar `evaluate` y `figures` sin escribir en `reports/`.
- **ENT-023.** WHEN termina `evaluate`, THE SYSTEM SHALL generar `reports/matriz_confusion.md` con las matrices, la definición de falso positivo y falso negativo en este problema, su costo cualitativo, la relación con precision, recall y F1 con los números del test, y una sección «Mejoras propuestas» vacía para una persona.

- **ENT-025.** WHEN se ejecuta `evaluate`, THE SYSTEM SHALL añadir una línea a `reports/evaluaciones.log` con fecha UTC, hash de `split.yaml`, hash de `models/metadatos.json` y un indicador de si es una repetición sobre el mismo modelo congelado, para auditar que nada se ajustó tras ver el test, y SHALL escribir `reports/manifiesto.json` con versiones del entorno y huellas de las entradas (esquema en el spec 06).

### Resultados del tema

- **ENT-014.** THE SYSTEM SHALL calcular la tasa de error (`con_error`) por modelo generador y por tipo de error, y por modelo y tipo, con las etiquetas finales de la anotación manual de todas las descripciones con `analisis: true`, con intervalos bootstrap por columna. THE SYSTEM SHALL calcular además las tasas que estiman las reglas.
- **ENT-015.** THE SYSTEM SHALL calcular la precisión y el recall del verificador de reglas por tipo de error contra las marcas `err_*` finales, y por regla (`regla_id`).
- **ENT-016.** THE SYSTEM SHALL escribir `reports/analisis_errores.csv` con las descripciones del test mal clasificadas (FP y FN) y las que tienen error humano pero ninguna regla activada, con el tipo, el fragmento anotado y la salida de las reglas.

### Experimento secundario

- **ENT-017.** WHEN el usuario ejecuta `python -m ia5 augment`, THE SYSTEM SHALL generar errores sintéticos solo a partir de descripciones `sin_error` de familias de entrenamiento, rotuladas `sintetico = 1` con familia, tipo de error inyectado y descripción de origen, y `train --con-aumento` SHALL incluirlos únicamente en los pliegues de entrenamiento, nunca en validación ni en test, y SHALL comparar sobre el mismo test real.

### Figuras

- **ENT-020.** WHEN el usuario ejecuta `python -m ia5 figures`, THE SYSTEM SHALL generar desde `reports/metrics.json` las figuras del diseño en `reports/figures/`, con ejes rotulados, título y fuente, y las matrices con valores numéricos en cada celda.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea |
|---|---|
| El test tendrá pocas descripciones (unas 25 % de 450) y quizá pocos positivos; los intervalos serán anchos | T04-02, T04-20 |
| Con unas 11 familias de entrenamiento y 5 pliegues, cada pliegue valida con unas 2 o 3 familias y puede quedar sin positivos | T04-02 |
| «Unas 4 familias» y «cerca del 25 %» no siempre se cumplen a la vez; el algoritmo define la prioridad | T04-02, T04-03 |
| Si Vehículos Nuevos (insignia, usada en la demo) cae en el test, el entrenamiento la pierde. Decisión: POR DECIDIR en T04-03 | T04-03 |
| El bootstrap por columna ignora la correlación por familia; el intervalo puede ser optimista | T04-10 |
| Los features comparten lógica con las reglas; puede que el clasificador no aporte | T04-13, T04-14 |
| Rejillas de hiperparámetros: los valores se fijan antes de mirar el test | T04-01 |
| Costo relativo de FN y FP: POR DECIDIR por el grupo; no se pone número sin justificación | T04-21 |
