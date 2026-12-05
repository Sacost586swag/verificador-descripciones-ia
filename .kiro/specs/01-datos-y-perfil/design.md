# Spec 01: Datos y perfil. Diseño

## Arquitectura

```mermaid
flowchart LR
  S[configs/sources.yaml] --> D[download]
  D --> R[(data/raw/ fuera de git)]
  R --> N[normalize: codificación, alias, exclusión, fechas ISO, decimales]
  S --> N
  N --> P[(data/processed/ fuera de git)]
  N -. --diagnostico .-> G[diagnostico.json]
  P --> F[profile]
  U[configs/units.yaml] --> F
  F --> J[(data/profiles/familia/archivo.json)]
  F --> M[(data/samples/familia/archivo_muestra.csv)]
  F -. --resumen .-> C[resumen_corpus.json]
  D --> K[(manifiesto_fuentes.json)]
```

Principio: el perfil de verdad y la muestra son los únicos artefactos de datos que viajan por git. Todo lo posterior (generación, reglas, features, anotación, entrenamiento, `reproduce`) lee perfiles y muestras, nunca `data/raw/`. Por eso el perfil guarda los valores únicos acotados que necesita la regla VALOR_INEXISTENTE.

## Módulos (`src/ia5/`)

| Módulo | Responsabilidad |
|---|---|
| `config.py` | Carga y valida `sources.yaml`, `units.yaml`; mensajes de error con la ruta de la clave |
| `azar.py` | `SEMILLA = 42` y generadores derivados; única fuente de aleatoriedad |
| `descarga.py` | Descarga con reintentos, manifiesto, rechazo de fuentes excluidas |
| `normalizacion.py` | Lectura con codificación, alias, fechas ISO, decimales, diagnóstico |
| `exclusion.py` | Exclusión por lista, por patrón de nombre y por patrón de contenido |
| `tipos.py` | Asignación de `tipo_logico` y `es_codigo` |
| `perfilado.py` | Perfil de verdad y serialización determinista |
| `muestreo.py` | Muestra de 20 filas con semilla |
| `corpus.py` | Resumen del corpus, similitud entre familias |

## Esquemas de archivos

### `configs/sources.yaml`

Lista `familias`; cada elemento:

| Campo | Tipo | Notas |
|---|---|---|
| `familia_id` | str | `snake_case`, único |
| `nombre` | str | Nombre legible |
| `origen` | enum `sri`, `sercop` | |
| `excluida` | bool | `true` para catastro RUC y empresas fantasmas |
| `motivo_exclusion` | str o null | |
| `licencia` | str | Texto o `POR VERIFICAR` |
| `licencia_url` | str | |
| `fecha_verificacion` | date o null | |
| `url_diccionario` | str o null | XLSX oficial |
| `archivo_principal` | str | `archivo_id` |
| `archivos` | lista | Ver abajo |
| `columna_temporal_principal` | str o null | Para la regla RANGO_FECHAS |
| `columnas_excluidas` | lista de str | |
| `columnas_permitidas` | lista de `{columna, motivo}` | |
| `columnas_codigo` | lista de str | Códigos (cantón, categoría) |
| `tipos_forzados` | mapa str a enum de tipo lógico | |
| `alias_columnas` | mapa str a str | |
| `max_valores_unicos` | int | |

Cada elemento de `archivos`: `archivo_id` (str), `url` (str o null), `descarga` (`auto` o `manual`), `codificacion` (str), `separador` (str), `formato_fecha` por columna (mapa columna a patrón, p. ej. `DD/MM/AAAA`), `columnas_decimales` (mapa columna a `{decimal, miles}`), `tolerancia_fallos_fecha` (int), `tolerancia_fallos_decimal` (float), `sha256_esperado` (str o null), `anio` (int o null).

Parámetros globales: `umbral_identificador` (float), `umbral_familia` (float), `patrones_nombre_sensible` (lista de regex).

### `configs/units.yaml`

Lista `unidades`: `familia_id` (str), `columna` (str, clave canónica), `unidad` (str, p. ej. `USD`), `factor` (float, 1 si no hay escala), `estado` (enum `confirmada`, `no_documentada`, `POR VERIFICAR`), `fuente` ({`archivo`: str, `hoja`: str, `referencia`: str}), `verificado_por` (str o null), `fecha` (date o null).

### `data/profiles/manifiesto_fuentes.json`

Lista de `{familia_id, archivo_id, url, fecha_utc (ISO), bytes (int), sha256 (str), codificacion (str)}`.

### `data/profiles/<familia_id>/<archivo_id>.json`

| Campo | Tipo |
|---|---|
| `familia_id`, `archivo_id` | str |
| `sha256_origen` | str |
| `n_filas`, `n_columnas` | int |
| `codificacion`, `separador` | str |
| `normalizacion` | `{fechas: mapa, decimales: mapa, alias_aplicados: mapa}` |
| `columna_temporal_principal` | str o null |
| `columnas` | lista de objetos de columna |
| `excluidas` | lista de `{nombre_original, motivo}` (sin valores) |

Objeto de columna: `clave` (str), `nombre_original` (str), `tipo_logico` (enum), `tipo_origen` (`config` o `heuristica`), `es_codigo` (bool), `unidad` (str o null), `n_nulos` (int), `pct_nulos` (float 0 a 100), `n_unicos` (int), `cardinalidad_rel` (float), `numerico` (objeto o null: `min`, `max`, `media`, `mediana`, `desv`, `cuantiles` {p05, p25, p50, p75, p95}), `fecha` (objeto o null: `min`, `max`, `formato_origen`), `valores_unicos` (lista de `{valor, frecuencia}` o null), `valores_unicos_completos` (bool), `texto` (objeto o null: `long_min`, `long_max`, `long_media`).

Enum de `tipo_logico`: `numerico_continuo`, `numerico_discreto`, `categorico`, `fecha`, `texto_libre`, `booleano`.

### `data/samples/<familia_id>/<archivo_id>_muestra.csv`

Mismas columnas retenidas que el perfil, 20 filas, UTF-8, fechas ISO, decimales con punto. Primera línea: cabecera con `clave`.

### `data/profiles/resumen_corpus.json`

`n_familias`, `n_columnas_descriptibles`, `por_familia` (mapa `familia_id` a conteo), `excluidas_por_motivo` (mapa), `advertencias` (lista de str), `fecha_utc`.

### `data/profiles/<familia_id>/diagnostico.json`

`anios` (lista de `{anio, archivo_id, cabeceras, codificacion, formato_fecha, canton_representacion (codigo o nombre), n_caracteres_corruptos, n_filas}`) y `hipotesis` (lista de `{id, enunciado, estado, evidencia}`).

## Regla de tipo lógico

| Condición (en este orden) | `tipo_logico` |
|---|---|
| Está en `tipos_forzados` | El declarado |
| Está en `columnas_codigo` | `categorico` con `es_codigo = true` |
| Todas las fechas parsean tras normalizar | `fecha` |
| Solo dos valores distintos | `booleano` |
| Numérica con `n_unicos` menor o igual que 20 o solo enteros con baja cardinalidad relativa | `numerico_discreto` |
| Numérica en otro caso | `numerico_continuo` |
| Texto con `n_unicos` menor o igual que `max_valores_unicos` | `categorico` |
| Texto en otro caso | `texto_libre` |

Heurística adicional de código: nombre con `cod`, `codigo`, `canton`, `id` y valores enteros con baja variación relativa. Los umbrales numéricos (20, baja cardinalidad) son POR DECIDIR; se fijan en T01-16 y se revisan en T01-17. Las columnas con `tipo_origen = heuristica` y `es_codigo = true` pasan por revisión humana.

## Manejo de errores

| Situación | Comportamiento |
|---|---|
| Fuente `excluida` | Error `FuenteExcluida`, código de salida 2, sin tocar la red |
| Descarga fallida | Hasta 3 reintentos con espera creciente; luego error y el archivo queda sin manifiesto |
| SHA-256 distinto del esperado | Advertencia con ambos valores; no se sobrescribe el manifiesto sin `--aceptar-cambio` |
| Decodificación fallida o U+FFFD | Aborta e informa archivo y codificación |
| Fecha contradice formato declarado | Aborta con ejemplos; no adivina el formato |
| Columna con patrón de identificador | Aborta con el nombre de la columna; no imprime valores |
| Licencia vacía o POR VERIFICAR | La familia sale del corpus y se informa |
| Tabla con menos de 20 filas | Muestra con todas las filas |
| Columna 100 % nula | Perfil con `n_unicos = 0`, sin estadísticos; no se describe |

## Estrategia de pruebas

Datos de prueba solo en `tests/fixtures/` con prefijo `FIXTURE_` y nunca en `reports/`.

| Archivo | Prueba obligatoria |
|---|---|
| `test_normalizacion_fechas.py` | `01/03/2023` con DD/MM/AAAA da `2023-03-01`; valor `25/01/2023` bajo MM/DD aborta; nulos; años de dos dígitos rechazados; fecha inválida (`31/02/2023`) cuenta como fallo |
| `test_normalizacion_decimales.py` | `1234,50` da `1234.5`; `1.234,50` con miles `.` da `1234.5`; `1,234.50` con configuración inglesa; texto no numérico cuenta como fallo; negativos y vacíos |
| `test_exclusion.py` | Columnas por lista, por patrón (`RUC`, `Cédula`, `Razón social`, `NOMBRE`) y por contenido (10 y 13 dígitos); `columnas_permitidas` readmite con motivo |
| `test_perfilado.py` | Tabla de juguete con estadísticos conocidos; código no es numérico; determinismo byte a byte; valores únicos acotados |
| `test_muestreo.py` | Misma muestra con la misma semilla; 20 filas; tabla corta |
| `test_sources.py` | Familias excluidas presentes; licencia vacía deja fuera; ID único |
| `test_corpus.py` | Resumen y similitud de Jaccard |

Comando general: `python -m pytest tests -q -k "normalizacion or exclusion or perfilado or muestreo or sources or corpus"`.

## Decisiones y supuestos

- El perfil de verdad no usa AutoDDG. AutoDDG solo perfila para armar el prompt del generador (spec 02).
- La normalización es explícita por columna. No se autodetecta formato de fecha: una detección equivocada es la trampa 1.
- El archivo con más de 5 MB no se muestrea para la verdad (trampa 3): se perfila completo con pandas.
- Los nombres de columna del perfil usan `clave` canónica (sin tildes, mayúsculas, espacios a guion bajo) y conservan el original.
