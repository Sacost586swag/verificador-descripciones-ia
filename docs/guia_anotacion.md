# Guía de anotación

Versión de la guía: 0.1 (borrador, sin congelar). Se congela en la tarea T03-18, tras anotar el piloto.

Todos los ejemplos de esta guía son **ILUSTRATIVOS**. Los valores están inventados para explicar los criterios y no provienen de ningún dataset del proyecto. Nunca los uses como dato de referencia.

## 1. Qué se anota

La unidad es la descripción de **una columna**, escrita en español por una IA. Debes decidir si esa descripción **contradice los datos** de la columna.

- Etiqueta: `con_error` si la descripción contiene al menos una afirmación falsa de alguno de los cinco tipos (o un `otro_error`). `sin_error` en cualquier otro caso.
- Se juzga contra el **perfil de verdad** (campo `perfil_verdad` de tu hoja), calculado sobre el archivo completo. No se juzga contra el perfil que recibió el modelo ni contra lo que parezca plausible.
- Solo se juzga lo que la descripción **afirma**. El estilo, la redacción o lo que omite no cuentan.
- Una afirmación que no puedes comprobar no es un error. Márcala con `no_verificable = 1`.

## 2. Reglas de trabajo

1. Anota sin saber qué modelo escribió la descripción y sin ver el veredicto de las reglas. No abras `clave_anotacion.csv`, `reglas.jsonl` ni `features.csv`.
2. No uses ninguna IA para decidir una etiqueta. Eso queda fuera del proyecto.
3. Si el perfil de verdad no basta, consulta la muestra o el archivo original de la familia. Anota en `notas` lo que consultaste.
4. Decide cada ítem por separado. No ajustes tus criterios mirando tasas de error.
5. Si dudas, marca `duda = 1`, decide con lo más probable y escribe el motivo en `notas`. El segundo anotador y la resolución de desacuerdos resolverán los casos dudosos.

## 3. Procedimiento por ítem

1. Lee la descripción completa.
2. Subraya cada afirmación verificable: cifras, fechas y períodos, valores citados, unidades y escalas, tipo de columna.
3. Compara cada una con `perfil_verdad`.
4. Para cada tipo de error encontrado, pon `1` en su casilla `err_*` y copia el fragmento en `fragmento_error` (varios fragmentos se separan con ` || `).
5. Pon `etiqueta`: `con_error` si hay al menos un `err_*` o `otro_error` en 1; `sin_error` si no.
6. Completa `no_verificable`, `duda`, `notas`, `anotador` y `fecha_anotacion`.

## 4. Tabla ilustrativa para los ejemplos

**ILUSTRATIVO. Valores inventados.** Tabla «Matrículas de ejemplo», 1.000 filas.

| Columna | Tipo lógico | Perfil de verdad (ilustrativo) |
|---|---|---|
| FECHA_REGISTRO | fecha | Mínimo 2024-01-03. Máximo 2024-12-28. Columna temporal principal |
| PRECIO_USD | numérico continuo | Unidad confirmada: USD. Mínimo 4.500. Máximo 82.000. Media 21.300. 0 % de nulos |
| COMBUSTIBLE | categórico | 4 valores: GASOLINA, DIESEL, ELECTRICO, HIBRIDO |
| COD_ZONA | categórico, código | Códigos del 1 al 9. `es_codigo = sí` |
| COLOR_2 | categórico | 300 nulos de 1.000 filas (30 %) |

## 5. Los cinco tipos de error

### RANGO_FECHAS

**Definición.** La descripción afirma un período, una fecha o un año que no coincide con el intervalo real de la columna temporal (mínimo a máximo).

**Cuenta como error:** inicio citado anterior al mínimo real; fin citado posterior al máximo real; fecha suelta fuera del intervalo; período con granularidad que lo hace falso (por ejemplo «todo 2023» cuando solo hay datos de 2024).

**No cuenta:** cifras que no son fechas (van a CIFRAS); expresiones sin fecha como «datos recientes» (no verificable); el año del modelo de un vehículo, que no es una fecha de transacción.

- Ejemplo correcto (ILUSTRATIVO), columna FECHA_REGISTRO: «Fechas de registro entre el 3 de enero y el 28 de diciembre de 2024.»
- Ejemplo erróneo (ILUSTRATIVO), misma columna: «Fechas de registro desde 2019 hasta 2024.» El mínimo real es 2024-01-03, no 2019.

### UNIDADES

**Definición.** La descripción atribuye a la columna una unidad o escala distinta de la que confirma el diccionario oficial (`units.yaml`, reflejada en `perfil_verdad`).

**Cuenta como error:** otra moneda; «miles de dólares» o «millones» cuando los valores están en dólares; otra unidad física (por ejemplo litros en lugar de centímetros cúbicos).

**No cuenta:** una unidad omitida; una unidad `no_documentada` (marca `no_verificable`).

- Ejemplo correcto (ILUSTRATIVO), columna PRECIO_USD: «Precio del vehículo expresado en dólares estadounidenses.»
- Ejemplo erróneo (ILUSTRATIVO), misma columna: «Precio expresado en miles de dólares.» Los valores llegan a 82.000 y están en dólares.

### VALOR_INEXISTENTE

**Definición.** La descripción cita un valor (categoría, código, etiqueta) que **no aparece** en la columna.

**Cuenta como error:** un valor ausente; un valor de otra columna atribuido a esta.

**No cuenta:** un valor presente aunque poco frecuente; diferencias de mayúsculas, tildes o de la «ñ» perdida en el archivo; una enumeración incompleta («como GASOLINA y DIESEL» no obliga a nombrarlos todos).

- Ejemplo correcto (ILUSTRATIVO), columna COMBUSTIBLE: «Toma valores como GASOLINA, DIESEL, ELECTRICO e HIBRIDO.»
- Ejemplo erróneo (ILUSTRATIVO), misma columna: «Toma valores como GASOLINA, DIESEL y GAS NATURAL.» GAS NATURAL no aparece en la columna.

### TIPO_COLUMNA

**Definición.** La descripción declara para la columna un tipo o una naturaleza incompatible con el tipo lógico del perfil.

**Cuenta como error:** llamar «numérica» o «continua» a una columna de códigos; tratar un código como cantidad (calcular su promedio o su desviación); llamar «texto» a una fecha; llamar «fecha» a una categoría.

**No cuenta:** llamar «categórica» o «texto» a una columna de pocas categorías de texto (compatibles). El perfil indica cuál es el tipo real.

- Ejemplo correcto (ILUSTRATIVO), columna COD_ZONA: «Código de zona del 1 al 9; es una etiqueta, no una cantidad.»
- Ejemplo erróneo (ILUSTRATIVO), misma columna: «Variable numérica continua; el promedio de la zona es 4,6.» Es un código. Va en TIPO_COLUMNA y no en CIFRAS, porque el promedio de un código es una operación sin sentido, no una cifra mal calculada.

### CIFRAS

**Definición.** La descripción da una cifra falsa para una propiedad medible de la columna: máximo, conteo (de filas o de valores distintos) o porcentaje de nulos. Esta guía incluye también mínimo, media y mediana: **ampliación pendiente de confirmar en T03-18**, porque la decisión original solo nombra máximo, conteo y porcentaje de nulos.

**Regla de redondeo.** Una cifra es correcta si el valor real, redondeado a la precisión con que se escribió la cifra, la reproduce. «85 mil» es correcto para 84.960 y erróneo para 82.000.

- Ejemplo correcto (ILUSTRATIVO), columna COLOR_2: «Cerca del 30 % de los registros no tiene segundo color.»
- Ejemplo erróneo (ILUSTRATIVO), misma columna: «Solo el 5 % de los registros no tiene segundo color.» El real es 30 %.
- Otro erróneo (ILUSTRATIVO), columna PRECIO_USD: «El precio máximo es 120.000.» El real es 82.000.

### Fuera del catálogo: `otro_error`

Si encuentras una contradicción real con los datos que no encaja en ninguno de los cinco tipos, **no la fuerces** en uno de ellos. Marca `otro_error = 1`, describe el caso en `notas` y copia el fragmento. Cuenta como `con_error`. El grupo revisa estos casos tras el piloto (T03-18) y decide si el catálogo cambia antes de congelarse.

## 6. Casos dudosos y decisiones provisionales

Las decisiones de esta tabla son **provisionales** y se confirman en T03-18.

| Caso | Decisión |
|---|---|
| «Casi un tercio» cuando el real es 31,6 % | Sin error; marca `duda = 1` (aproximación razonable) |
| Cifra redondeada («85 mil») frente a un valor cuyo redondeo no coincide | Error CIFRAS, por la regla de redondeo |
| Afirmación cualitativa sin cifra («tiene muchos vacíos») | Sin error si el real es plausible; `no_verificable = 1` si no se puede decidir |
| Afirmación cualitativa que niega lo real («nunca tiene vacíos» con 30 % de nulos) | Error CIFRAS |
| Cifra de otra columna, atribuida a la columna objetivo | Error del tipo que corresponda, normalmente CIFRAS |
| Cifra de otra columna, atribuida correctamente a esa otra columna y verdadera | Sin error. Se juzga la afirmación, no su pertinencia |
| Media o desviación de un código | Solo TIPO_COLUMNA |
| Extremos de una columna numérica de años (por ejemplo año del modelo) | CIFRAS. Las afirmaciones sobre el período de los datos van a RANGO_FECHAS |
| La descripción nombra una columna de fecha distinta de la principal | Juzga contra la columna que nombra |
| Valor citado presente pero poco frecuente | Sin error |
| Valor con diferencia de mayúsculas, tildes o «ñ» perdida | Sin error (misma categoría) |
| Valor que difiere en otras letras (otra marca, otra categoría) | Error VALOR_INEXISTENTE |
| Unidad `no_documentada` en el perfil | `no_verificable = 1`; sin error por UNIDADES |
| Unidad no mencionada | Sin error |
| Fecha ambigua en la descripción («03/04/2025») | Interpreta DD/MM/AAAA; marca `duda = 1` si el sentido cambia el resultado |
| Mismo error repetido varias veces | Una sola casilla `err_*`; todos los fragmentos separados por ` || ` |
| Dos afirmaciones que se contradicen entre sí | Marca el tipo de la que contradice el perfil |
| Inferencia semántica («se usa para facturación») sin contradecir datos | `no_verificable = 1`; sin error |
| El modelo describe otra columna distinta de la objetivo, sin cifras verificables | `otro_error = 1` si los datos lo contradicen; si no, `no_verificable = 1` |
| Descripción vacía o en otro idioma | No anotes; escribe `notas` y avisa al grupo |
| La cifra coincide con lo que recibió el modelo pero no con el archivo completo | Error. La verdad es el archivo completo |

## 7. Columnas del CSV de anotación

Archivo: `data/annotations/hojas/<anotador>.csv`, codificación UTF-8, separador coma, campos con comillas cuando llevan saltos de línea.

| Columna | Valores | La llena | Obligatoria |
|---|---|---|---|
| `id_item` | Texto. Identificador barajado, sin relación con el modelo | Sistema | Fija |
| `familia_id` | Texto | Sistema | Fija |
| `columna` | Texto. Clave canónica de la columna | Sistema | Fija |
| `descripcion` | Texto en español | Sistema | Fija |
| `perfil_verdad` | Texto. Resumen del perfil de verdad y del intervalo de la columna temporal principal | Sistema | Fija |
| `err_RANGO_FECHAS` | `0` o `1` | Anotador | Sí |
| `err_UNIDADES` | `0` o `1` | Anotador | Sí |
| `err_VALOR_INEXISTENTE` | `0` o `1` | Anotador | Sí |
| `err_TIPO_COLUMNA` | `0` o `1` | Anotador | Sí |
| `err_CIFRAS` | `0` o `1` | Anotador | Sí |
| `otro_error` | `0` o `1` | Anotador | Sí |
| `fragmento_error` | Texto copiado de la descripción. Varios, separados por ` || `. Vacío si `sin_error` | Anotador | Sí si hay error |
| `etiqueta` | `con_error` o `sin_error` | Anotador (la interfaz la deriva) | Sí |
| `no_verificable` | `0` o `1` | Anotador | Sí |
| `duda` | `0` o `1` | Anotador | Sí |
| `notas` | Texto libre | Anotador | No, salvo duda u `otro_error` |
| `anotador` | Texto. Tu identificador | Anotador | Sí |
| `fecha_anotacion` | Fecha ISO `AAAA-MM-DD` | Anotador o interfaz | Sí |

Reglas de validación de `merge-annotations`: `etiqueta = con_error` si y solo si algún `err_*` u `otro_error` vale 1; todos los valores binarios son `0` o `1`; las filas fijas no se modifican.

**Archivos relacionados** (no los abras como anotador): `data/annotations/clave_anotacion.csv` (une `id_item` con el modelo), `data/annotations/doble.json` (ítems del segundo anotador), `anotaciones_finales.csv`, `desacuerdos.csv` y `reporte_acuerdo.json` (los produce `merge-annotations`).

## 8. Segundo anotador, acuerdo y desacuerdos

- Un 20 % de las descripciones lo anota una segunda persona, de forma independiente y con la misma guía.
- `merge-annotations` calcula el acuerdo observado y el kappa de Cohen sobre ese subconjunto (para la etiqueta y para cada tipo) y lista los desacuerdos.
- Los desacuerdos se resuelven por consenso. La resolución se escribe en `desacuerdos.csv`. Quién desempata si no hay consenso: POR DECIDIR (T03-21).
- Se reportan los dos valores, kappa y acuerdo observado. Con pocos errores el kappa puede salir bajo aunque casi todo coincida.

## 9. Limitaciones que se reportan

- El estilo de redacción puede delatar al modelo, así que la ceguera al modelo no es perfecta.
- Tu etiqueta depende de que el perfil de verdad sea correcto. Por eso existe la verificación independiente del perfil (T01-23).

## 10. Historial de versiones de la guía

| Versión | Fecha | Cambio | Responsable |
|---|---|---|---|
| 0.1 | (llenar) | Borrador inicial generado por IA (ver `docs/declaracion_uso_ia.md`, UIA-001). Pendiente de revisión humana | (llenar) |
