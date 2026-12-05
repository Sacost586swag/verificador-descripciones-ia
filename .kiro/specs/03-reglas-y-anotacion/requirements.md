# Spec 03: Reglas, features y anotación. Requisitos

Trazabilidad a la materia: TEMA-1, TEMA-3, TEMA-4, MAT-01, MAT-04, MAT-08 (línea base de reglas).

## Glosario

- **Afirmación**: fragmento verificable de una descripción (cifra, fecha, valor citado, unidad o tipo) con su posición.
- **Regla**: función determinista que compara las afirmaciones con el perfil de verdad y decide si un tipo de error está activado.
- **Verificador de reglas**: línea base; predice `con_error` si se activa al menos una regla.
- **Feature**: columna numérica `x_*` de `data/features/features.csv`.
- **Hoja de anotación**: CSV que se entrega a cada anotador, sin modelo ni veredicto de reglas.
- **Clave**: archivo que une `id_item` con `id_descripcion` y el modelo. No se entrega a los anotadores.

## Historias de usuario

- **U1.** Como investigador, quiero un catálogo cerrado de cinco tipos de error con definiciones y ejemplos, para que la anotación sea consistente.
- **U2.** Como investigador, quiero un verificador de reglas que indique el fragmento problemático, para tener una línea base y explicar los resultados en la interfaz.
- **U3.** Como investigador, quiero features calculadas contra el perfil de verdad, para entrenar un clasificador propio.
- **U4.** Como anotador, quiero juzgar cada descripción sin saber qué modelo la escribió ni qué dicen las reglas, para no sesgar la etiqueta.
- **U5.** Como investigador, quiero medir el acuerdo entre anotadores con kappa de Cohen y resolver los desacuerdos, para poder confiar en las etiquetas.

## Criterios de aceptación (EARS)

### Catálogo

- **VER-001.** THE SYSTEM SHALL definir en `src/ia5/catalogo.py` exactamente los códigos `RANGO_FECHAS`, `UNIDADES`, `VALOR_INEXISTENTE`, `TIPO_COLUMNA` y `CIFRAS`, y la prueba de consistencia SHALL fallar si difieren de los códigos de `docs/guia_anotacion.md` o de las columnas `err_*` de las hojas de anotación.

### Afirmaciones

- **VER-002.** WHEN se analiza una descripción, THE SYSTEM SHALL extraer afirmaciones con posición de inicio y fin en el texto: números en formato español (`1.234,5`, `1 234`, `31,6 %`, «2,5 millones», «85 mil») con sus interpretaciones alternativas cuando el separador es ambiguo, fechas y períodos (ISO, `DD/MM/AAAA`, «enero de 2023», años, «de 2017 a 2025»), valores citados (entre comillas o en enumeraciones), menciones de unidad y escala, y palabras de tipo de columna.

### Reglas

- **VER-003.** THE SYSTEM SHALL devolver, por descripción y por tipo de error, un resultado con `tipo`, `activada`, `evaluable`, `fragmentos` (texto, inicio, fin), `valor_citado`, `valor_esperado`, `regla_id` y `explicacion`. IF no hay perfil, unidad o lista de valores que permita decidir, THEN THE SYSTEM SHALL marcar `evaluable: false` y `activada: false`.
- **VER-004.** WHEN una descripción cita el período o las fechas de una tabla, IF alguna fecha, año o extremo citado queda fuera del intervalo [mínimo, máximo] de la columna temporal principal de la familia, o el extremo citado difiere del real a la granularidad citada, THEN THE SYSTEM SHALL activar RANGO_FECHAS con el fragmento correspondiente.
- **VER-005.** WHEN una descripción menciona una unidad o escala para la columna objetivo, IF difiere de la unidad `confirmada` en `configs/units.yaml` (otra unidad o otro factor de escala), THEN THE SYSTEM SHALL activar UNIDADES. IF la unidad no está confirmada, THEN THE SYSTEM SHALL marcar la regla como no evaluable.
- **VER-006.** WHEN una descripción cita valores de una columna categórica o de código, IF `valores_unicos_completos` es verdadero y un valor citado no aparece en la columna (comparación sin mayúsculas ni tildes), THEN THE SYSTEM SHALL activar VALOR_INEXISTENTE. IF la lista no está completa, THEN THE SYSTEM SHALL marcar no evaluable y poner `x_valor_no_verificable = 1`.
- **VER-007.** WHEN una descripción declara un tipo para la columna objetivo, IF no es compatible con `tipo_logico` y `es_codigo` del perfil, OR IF la descripción calcula media o desviación de una columna con `es_codigo`, THEN THE SYSTEM SHALL activar TIPO_COLUMNA.
- **VER-008.** WHEN una descripción da una cifra atribuible por contexto a un máximo, un mínimo, un conteo de filas o de valores distintos, un porcentaje de nulos, una media o una mediana, IF la cifra no coincide con el valor del perfil dentro de la tolerancia de redondeo, THEN THE SYSTEM SHALL activar CIFRAS.
- **VER-009.** WHEN se ejecuta `python -m ia5 rules`, THE SYSTEM SHALL escribir `data/features/reglas.jsonl` con los resultados por descripción y un veredicto binario (`con_error` si hay al menos una regla activada, `sin_error` en otro caso). Las reglas SHALL NOT leer etiquetas de anotación para decidir.
- **VER-011.** THE SYSTEM SHALL leer palabras clave, ventanas de contexto y tolerancias de `configs/reglas.yaml`. IF se calibran las tolerancias (`rules --calibrar`), THEN THE SYSTEM SHALL usar solo descripciones de las familias de entrenamiento de `configs/split.yaml` y SHALL abortar si la partición no está congelada.

### Features

- **VER-010.** WHEN se ejecuta `python -m ia5 features`, THE SYSTEM SHALL escribir `data/features/features.csv` con una fila por descripción y columnas `x_*` calculadas contra el perfil de verdad: cifras sin respaldo en el perfil, cifras que pertenecen a otra columna, desviación relativa del rango, fechas fuera de rango, valores citados inexistentes, desajuste de unidad, desajuste de tipo, `es_codigo`, tipo de columna, longitud, porcentaje de nulos y cardinalidad. THE SYSTEM SHALL NOT incluir el nombre del modelo generador, la condición de generación ni la fecha entre las columnas `x_*`, y una prueba SHALL comprobarlo.

### Hoja y anotación ciega

- **VER-012.** WHEN el usuario ejecuta `python -m ia5 annotation-sheet`, THE SYSTEM SHALL escribir una hoja con las descripciones en orden barajado con semilla 42, con las columnas del diseño y sin `modelo_alias`, `modelo_id`, `condicion`, resultados de reglas ni features. THE SYSTEM SHALL escribir la clave en un archivo aparte.
- **VER-013.** THE SYSTEM SHALL incluir en cada ítem un resumen del perfil de verdad de la columna objetivo y el intervalo de la columna temporal principal, y SHALL NOT incluir el texto del perfil de AutoDDG.
- **VER-014.** WHEN se genera la hoja del segundo anotador, THE SYSTEM SHALL seleccionar con semilla 42 el 20 % de las descripciones (con `analisis: true`), repartidas entre familias y modelos en lo posible, y guardar la lista en `data/annotations/doble.json`.
- **VER-015.** WHEN el usuario ejecuta `python -m ia5 merge-annotations`, THE SYSTEM SHALL validar las hojas (ids conocidos, valores permitidos, coherencia `etiqueta` frente a `err_*` y `otro_error`), calcular acuerdo observado y kappa de Cohen (etiqueta y cada tipo) sobre el subconjunto doble, listar los desacuerdos en `data/annotations/desacuerdos.csv` y escribir `data/annotations/anotaciones_finales.csv` con la etiqueta final.
- **VER-016.** WHEN se ejecuta `python -m ia5 merge-annotations --piloto`, THE SYSTEM SHALL imprimir y guardar la tasa de `con_error` del piloto, global y por modelo, con el conteo de ítems pendientes.
- **VER-017.** THE SYSTEM SHALL NOT crear, completar ni modificar ninguna etiqueta por inferencia. IF un ítem carece de anotación humana, THEN THE SYSTEM SHALL dejarlo sin etiqueta final e informarlo.
- **VER-018.** WHEN `train` o `evaluate` se ejecutan, IF alguna descripción con `analisis: true` carece de etiqueta final, THEN THE SYSTEM SHALL abortar con el conteo faltante, salvo con la opción `--parcial`, que SHALL registrar `parcial: true` y la cobertura en `reports/metrics.json`.

## Criterio de calidad del acuerdo

Se reportan kappa y acuerdo observado. Con prevalencia baja de errores el kappa puede ser bajo aunque el acuerdo observado sea alto (paradoja de prevalencia). Si kappa no está definido (todos los ítems en una sola clase), se informa `indefinido`, no 0 ni 1.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea |
|---|---|
| Número de anotadores disponibles y quién resuelve los desacuerdos sin consenso | T03-20, T03-21 |
| Tolerancia de redondeo por defecto (por ejemplo «casi un tercio» frente a 31,6 %) | T03-06, T03-18 |
| Errores que no encajan en los cinco tipos: se marcan con `otro_error` y cuentan como `con_error`; el grupo confirma esta regla | T03-18 |
| Cobertura de las reglas sobre redacciones reales: se mide, no se supone | T04-13 |
| Los features coinciden en parte con las entradas de las reglas; el clasificador puede reproducirlas | T04-14 |
| La anotación no es del todo ciega: el estilo delata a algunos modelos | T03-19 |
| Carga de anotación (450 más 20 % de doble, más el piloto); se estima con el tiempo medido en el piloto | T02-16 |
| Calibración opcional de tolerancias requiere partición congelada (spec 04) | T03-06, T04-03 |
