# Spec 03: Reglas, features y anotación. Diseño

## Arquitectura

```mermaid
flowchart TD
  DJ[(descriptions.jsonl)] --> AF[afirmaciones.py: extraer afirmaciones]
  PV[(perfil de verdad JSON)] --> RG
  UN[units.yaml] --> RG
  RC[reglas.yaml] --> RG
  AF --> RG[reglas.py: 5 reglas]
  RG --> RJ[(reglas.jsonl + veredicto)]
  AF --> RA[rasgos.py]
  PV --> RA
  RG --> RA
  RA --> FC[(features.csv)]
  DJ --> AN[anotacion.py: annotation-sheet]
  PV --> AN
  AN --> HO[(hojas/anotador.csv)]
  AN --> CL[(clave_anotacion.csv)]
  HO -->|anotación humana| MG[merge-annotations]
  MG --> FI[(anotaciones_finales.csv)]
  MG --> DS[(desacuerdos.csv)]
  MG --> KP[(reporte_acuerdo.json)]
```

Las etiquetas humanas (`anotaciones_finales.csv`) no entran a `reglas.py` ni a `rasgos.py`. Solo las usan `train` y `evaluate`.

## Módulos (`src/ia5/`)

| Módulo | Responsabilidad |
|---|---|
| `catalogo.py` | Tipos de error: código, nombre, definición corta. Única fuente de los códigos |
| `afirmaciones.py` | Extracción de afirmaciones con posición |
| `reglas.py` | Cinco reglas, veredicto, calibración opcional de tolerancias |
| `rasgos.py` | Cálculo de features `x_*` y escritura de `features.csv` |
| `anotacion.py` | Hoja, clave, doble anotación, validación, kappa, desacuerdos, versión final |

## Extracción de afirmaciones (`afirmaciones.py`)

Tipos de afirmación y datos que se guardan:

| Tipo | Contenido |
|---|---|
| `numero` | `texto`, `inicio`, `fin`, `valores` (lista de interpretaciones), `decimales_citados` (int), `escala` (1, mil, millón), `es_porcentaje` (bool), `palabra_clave` (máximo, mínimo, conteo, nulos, media, mediana o ninguna) |
| `fecha` | `texto`, `inicio`, `fin`, `valor_iso`, `granularidad` (dia, mes, anio), `rol` (inicio_periodo, fin_periodo, suelta) |
| `valor_citado` | `texto`, `inicio`, `fin`, `forma_normalizada` |
| `unidad` | `texto`, `inicio`, `fin`, `unidad_canonica`, `factor` |
| `tipo` | `texto`, `inicio`, `fin`, `tipo_declarado` (numerico, categorico, fecha, codigo, texto, booleano) |

Reglas de extracción:

- Número ambiguo: `1.234` produce las interpretaciones 1234 y 1,234; `1,234` produce 1,234 y 1234. La cifra tiene respaldo si cualquiera de las interpretaciones coincide.
- Un número que se interpreta como fecha o año en un contexto temporal no se cuenta como cifra.
- `palabra_clave` se asigna si una de las palabras de `reglas.yaml` aparece dentro de la ventana de contexto (en tokens) antes o después del número.
- Valores citados: texto entre comillas («», “”, "", '') y elementos de enumeraciones tras claves como «como», «por ejemplo», «tales como», «incluye», «valores». Los criterios exactos se afinan con el piloto y se miden contra los fragmentos anotados.
- La normalización de comparación (`plegar`) pasa a minúsculas, quita tildes y espacios repetidos y trata `Ñ` y `N` como equivalentes solo si el diagnóstico (spec 01) confirmó pérdida de la Ñ.

## Reglas (`reglas.py`)

Entradas: afirmaciones, perfil de verdad de la tabla, columna objetivo, unidades, `reglas.yaml`.

### Esquema del resultado de una regla

| Campo | Tipo |
|---|---|
| `tipo` | enum de los 5 códigos |
| `regla_id` | str, por ejemplo `CIFRAS.max`, `CIFRAS.nulos`, `RANGO.extremo` |
| `activada` | bool |
| `evaluable` | bool |
| `fragmentos` | lista de `{texto, inicio, fin}` |
| `valor_citado` | str o null |
| `valor_esperado` | str o null |
| `explicacion` | str, en español |

### Lógica por tipo

| Tipo | Procedimiento |
|---|---|
| CIFRAS | Para cada `numero` con `palabra_clave`, comparar con el estadístico correspondiente de la columna objetivo: máximo, mínimo, `n_filas` o `n_unicos` (conteo), `pct_nulos` o `n_nulos`, media, mediana. Coincide si `|c − v| ≤ max(0,5·10^(−decimales)·escala, tol_rel·|v|)` para alguna interpretación. Activa si ningún estadístico atribuido coincide. Los números sin palabra clave no activan la regla; solo alimentan los features |
| RANGO_FECHAS | Reunir las fechas de `rol` inicio, fin o suelta de la descripción. Comparar con `fecha.min` y `fecha.max` de `columna_temporal_principal` a la granularidad citada. Activa si el inicio citado es anterior al mínimo real, el fin posterior al máximo, o una fecha suelta cae fuera del intervalo |
| UNIDADES | Buscar `unidad` para la columna objetivo. Comparar la unidad canónica y el factor con `units.yaml`. Activa si difieren. No evaluable si la unidad no está `confirmada` |
| VALOR_INEXISTENTE | Plegar cada `valor_citado` y buscarlo en `valores_unicos` plegados. Activa si falta y `valores_unicos_completos` es verdadero. `distancia_max` (por defecto 0) permite tolerar variantes de escritura. No evaluable si la lista no está completa |
| TIPO_COLUMNA | Comparar `tipo_declarado` con la matriz de compatibilidad con `tipo_logico` y `es_codigo`. Activa si hay conflicto, o si `es_codigo` y la descripción cita media o desviación de la columna |

Matriz de compatibilidad (valor declarado frente a `tipo_logico`, con `es_codigo = false`):

| Declarado | Compatible con |
|---|---|
| numerico | numerico_continuo, numerico_discreto |
| categorico | categorico, booleano, numerico_discreto de baja cardinalidad |
| fecha | fecha |
| texto | texto_libre, categorico |
| codigo | cualquier columna con `es_codigo = true` |
| booleano | booleano |

Si `es_codigo = true`, solo `codigo` y `categorico` son compatibles. Si la descripción dice «numérica» de una columna código, hay conflicto (trampa 4).

### `configs/reglas.yaml`

`ventana_contexto` (int, tokens), `palabras_clave` (mapa tipo de estadístico a lista de palabras), `tolerancia_relativa` (float), `distancia_max` (int), `min_cifras_significativas` (int, para evitar coincidencias fortuitas en cifras pequeñas), `unidades_canonicas` (mapa de variantes a canónica y factor), `palabras_tipo` (mapa de tipo a palabras), `calibrado` (`{fecha, familias_train, valores}` o null). Los valores iniciales son POR DECIDIR y se fijan con el piloto antes de la calibración.

## Features (`rasgos.py`)

Metadatos (no son features): `id_descripcion`, `familia_id`, `columna_id` (clave para bootstrap por columna), `modelo_alias` (solo para tasas por modelo), `datos_origen`, `sintetico` (0 o 1).

| Feature | Tipo | Definición |
|---|---|---|
| `x_n_cifras` | int | Cifras extraídas, sin contar fechas |
| `x_n_cifras_sin_respaldo` | int | Cifras con ninguna interpretación que coincida con una estadística de la columna objetivo ni de otra columna de la tabla |
| `x_frac_cifras_sin_respaldo` | float | Anterior dividido por `max(x_n_cifras, 1)` |
| `x_n_cifras_otra_columna` | int | Cifras sin respaldo en la columna objetivo pero con respaldo en otra columna de la tabla |
| `x_frac_cifras_otra_columna` | float | Anterior dividido por `max(x_n_cifras, 1)` |
| `x_hay_extremos_citados` | 0/1 | Hay máximo o mínimo citado |
| `x_desv_rel_rango` | float | Máximo, sobre los extremos citados, de `|citado − real| / max(|max_real − min_real|, ε)`. 0 si no hay extremos. Interpretación del equipo de «desviación relativa del rango»: POR CONFIRMAR en T03-13 |
| `x_n_fechas_citadas` | int | Fechas y años citados |
| `x_n_fechas_fuera_rango` | int | Fechas fuera de [mín, máx] de la columna temporal principal |
| `x_n_valores_citados` | int | Valores citados |
| `x_n_valores_inexistentes` | int | Valores citados ausentes |
| `x_valor_no_verificable` | 0/1 | Hay valores citados y la lista de valores únicos está incompleta |
| `x_unidad_evaluable` | 0/1 | La unidad está confirmada |
| `x_desajuste_unidad` | 0/1 | La unidad citada difiere de la confirmada |
| `x_desajuste_tipo` | 0/1 | Tipo declarado incompatible |
| `x_es_codigo` | 0/1 | Perfil marca la columna como código |
| `x_tipo_columna_<tipo>` | 0/1 ×6 | Una columna por valor de `tipo_logico` |
| `x_longitud_palabras` | int | Palabras de la descripción |
| `x_pct_nulos` | float | Del perfil de verdad |
| `x_cardinalidad` | int | `n_unicos` |
| `x_cardinalidad_rel` | float | `n_unicos / n_filas` |

Todos son deterministas y no usan etiquetas. El orden de columnas es fijo y queda registrado en `models/metadatos.json` en el entrenamiento.

## Anotación

### Hoja (`data/annotations/hojas/<anotador>.csv`)

Columnas del encabezado, en orden (detalle y uso en `docs/guia_anotacion.md`):

| Columna | Tipo | La llena |
|---|---|---|
| `id_item` | str | Sistema (barajado, sin relación con el modelo) |
| `familia_id` | str | Sistema |
| `columna` | str | Sistema |
| `descripcion` | str | Sistema |
| `perfil_verdad` | str | Sistema (resumen legible de la columna y de la tabla) |
| `err_RANGO_FECHAS`, `err_UNIDADES`, `err_VALOR_INEXISTENTE`, `err_TIPO_COLUMNA`, `err_CIFRAS` | 0/1 | Anotador |
| `otro_error` | 0/1 | Anotador |
| `fragmento_error` | str | Anotador (varios separados por ` || `) |
| `etiqueta` | `con_error` o `sin_error` | Anotador |
| `no_verificable` | 0/1 | Anotador |
| `duda` | 0/1 | Anotador |
| `notas` | str | Anotador |
| `anotador` | str | Anotador |
| `fecha_anotacion` | fecha ISO | Anotador o interfaz |

Regla de coherencia: `etiqueta = con_error` si y solo si algún `err_*` o `otro_error` vale 1.

### Archivos

| Archivo | Contenido |
|---|---|
| `data/annotations/clave_anotacion.csv` | `id_item`, `id_descripcion`, `modelo_alias`, `condicion`, `piloto`. No se entrega a los anotadores |
| `data/annotations/doble.json` | Semilla, fecha y lista de `id_item` del 20 % doble |
| `data/annotations/anotaciones_finales.csv` | `id_descripcion`, cinco `err_*`, `otro_error`, `etiqueta_final`, `n_anotadores`, `doble` (0/1), `fuente_etiqueta` (`unico`, `acuerdo`, `resolucion`), `fragmento_error_final`, `notas_resolucion` |
| `data/annotations/desacuerdos.csv` | `id_item`, `id_descripcion`, valores de cada anotador, `resolucion` (la escribe una persona) |
| `data/annotations/reporte_acuerdo.json` | `n_doble`, `acuerdo_observado`, `kappa_etiqueta`, `kappa_por_tipo`, matriz 2x2 entre anotadores, fecha |

### Ciego

Quien arme la hoja debería ser alguien que no anote (POR DECIDIR). La hoja nunca incluye `modelo_*`, `condicion`, reglas ni features. La API de anotación (spec 05) aplica el mismo esquema. El estilo de un modelo puede revelarlo; es una limitación que se reporta.

## Manejo de errores

| Situación | Comportamiento |
|---|---|
| Perfil de verdad ausente | La regla no se evalúa; error claro con la ruta esperada |
| Sin columna temporal principal | RANGO_FECHAS no evaluable |
| Hoja con id desconocido o valor fuera de dominio | `merge-annotations` aborta e informa fila y columna |
| `etiqueta` incoherente con `err_*` | Aborta e informa el `id_item` |
| Ítem sin anotar | Queda pendiente; `train` y `evaluate` abortan salvo `--parcial` |
| Dos anotadores sin ítems en común | Kappa `indefinido` |
| Desacuerdo sin resolución | Se conserva en `desacuerdos.csv`; la etiqueta final queda vacía hasta que se resuelva |

## Estrategia de pruebas

| Archivo | Prueba obligatoria |
|---|---|
| `test_catalogo.py` | Códigos de `catalogo.py` iguales a los de la guía y a las columnas `err_*` |
| `test_afirmaciones.py` | `1.234,5`, `1 234`, `31,6 %`, «2,5 millones», «85 mil»; ambigüedad `1.234`; años y períodos; valores entre comillas y en enumeraciones; posiciones exactas |
| `test_reglas.py` | Por cada tipo: un caso activado, un caso no activado y un caso no evaluable, con perfil de juguete; fragmento y offsets; trampa 4 (código descrito como numérico); unidad no confirmada; lista de valores incompleta |
| `test_rasgos.py` | Valores esperados de cada feature sobre descripciones de juguete; orden de columnas; ausencia de `modelo`, `condicion` y fecha; determinismo |
| `test_anotacion.py` | La hoja no contiene columnas ciegas; barajado reproducible; 20 % doble; coherencia etiqueta frente a tipos; kappa conocido (por ejemplo dos anotadores con acuerdo total y con acuerdo al azar); kappa indefinido |
| `test_calibracion.py` | `rules --calibrar` aborta sin partición congelada y no lee familias de test |

Los datos son `FIXTURE_*` y nunca se escriben en `reports/`.

## Decisiones y supuestos

- Las reglas solo juzgan afirmaciones atribuibles. Una cifra sin palabra clave no activa CIFRAS, pero cuenta como «sin respaldo» en los features. Así las reglas son conservadoras y el clasificador puede aprender de lo que ellas no ven.
- El perfil de verdad es la referencia, no el perfil de AutoDDG.
- RANGO_FECHAS aplica a afirmaciones sobre fechas. Los extremos de una columna numérica de año (por ejemplo año del modelo) son CIFRAS. Esta frontera se confirma en el piloto.
- `otro_error` existe para no forzar una contradicción real dentro de uno de los cinco tipos. Cuenta como `con_error`. Las reglas no pueden detectarlo y se reporta aparte.
- Los umbrales de las reglas nacen con el piloto. Si se calibran, solo con familias de entrenamiento.
