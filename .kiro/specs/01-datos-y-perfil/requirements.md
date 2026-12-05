# Spec 01: Datos y perfil. Requisitos

Trazabilidad a la materia: MAT-03, MAT-11, TEMA-2, TEMA-3 (ver `docs/trazabilidad.md`).

## Glosario

- **Familia**: un esquema. Varios años de un mismo dataset, o archivos con cabeceras casi iguales, son UNA familia. Se identifica con `familia_id`.
- **Archivo principal**: el archivo de la familia que se normaliza, perfila y describe (Vehículos Nuevos: año 2025). Los demás años solo sirven para el diagnóstico de esquema.
- **Perfil de verdad**: JSON calculado con código propio sobre el archivo normalizado completo, sin muestreo. Es la referencia para reglas, features y anotación.
- **Columna descriptible**: columna que sobrevive a las exclusiones y tiene tipo lógico soportado.
- **Corpus**: conjunto de columnas descriptibles de todas las familias admitidas.

## Historias de usuario

- **U1.** Como investigador, quiero descargar los archivos con fuente, fecha, huella y licencia registradas, para que el corpus sea trazable y reproducible.
- **U2.** Como investigador, quiero normalizar fechas y decimales y excluir columnas identificadoras, para que ni AutoDDG ni un modelo externo lean datos mal interpretados o personales.
- **U3.** Como investigador, quiero un perfil de verdad calculado sobre el archivo completo, para verificar descripciones contra datos y no contra una muestra.
- **U4.** Como investigador, quiero muestras de 20 filas con semilla fija, para que los tres modelos reciban las mismas filas.
- **U5.** Como investigador, quiero comprobar las hipótesis sobre cambios entre años, para no basar el diseño en rumores.

## Criterios de aceptación (EARS)

### Fuentes y licencias

- **DAT-001.** WHEN el usuario ejecuta `python -m ia5 download`, THE SYSTEM SHALL descargar cada archivo no excluido de `configs/sources.yaml` a `data/raw/<familia_id>/` y registrar URL, fecha UTC, bytes y SHA-256 en `data/profiles/manifiesto_fuentes.json`.
- **DAT-002.** IF una fuente tiene `descarga: manual`, THEN THE SYSTEM SHALL omitir la descarga automática y, en `normalize`, SHALL comprobar que el archivo existe en `data/raw/` y registrar su SHA-256.
- **DAT-003.** WHEN se ejecuta `profile`, IF una familia tiene `licencia` vacía o igual a `POR VERIFICAR`, THEN THE SYSTEM SHALL excluir la familia del corpus e imprimir el motivo.
- **DAT-004.** THE SYSTEM SHALL rechazar la descarga y el procesamiento de toda fuente con `excluida: true`, y `sources.yaml` SHALL marcar así el catastro RUC por provincia y el listado de empresas fantasmas.
- **DAT-025.** WHEN se registra SERCOP (OCDS), THE SYSTEM SHALL guardar en `sources.yaml` la licencia leída de la publicación, la estructura de los CSV (tablas y columnas) y el año usado. Hasta entonces el estado es POR VERIFICAR y DAT-003 la deja fuera.

### Exclusión de datos personales

- **DAT-005.** WHEN `normalize` procesa una tabla, THE SYSTEM SHALL eliminar las columnas de `columnas_excluidas` y las columnas cuyo nombre normalizado coincida con los patrones de identificadores (ruc, cedula, identificacion, nombre, apellido, razon social y variantes configuradas), salvo las listadas en `columnas_permitidas` con un `motivo`.
- **DAT-006.** IF una columna retenida contiene valores con formato de cédula (10 dígitos), RUC (13 dígitos) o correo electrónico en una proporción mayor que `umbral_identificador` (configurable; valor inicial POR DECIDIR), THEN THE SYSTEM SHALL abortar e informar la columna, sin mostrar los valores.
- **DAT-018.** THE SYSTEM SHALL NOT escribir en ningún perfil ni muestra valores de columnas excluidas, ni `valores_unicos` de columnas de texto libre.

### Lectura y normalización

- **DAT-007.** WHEN se lee un CSV, THE SYSTEM SHALL usar la codificación y el separador declarados en `sources.yaml` (candidatas: latin-1 y utf-8) y registrar la codificación usada. IF la decodificación falla o aparece el carácter de reemplazo U+FFFD, THEN THE SYSTEM SHALL abortar e informar el archivo.
- **DAT-008.** WHEN `python -m ia5 normalize` termina sin errores, THE SYSTEM SHALL escribir `data/processed/<familia_id>/<archivo_id>.csv` en UTF-8, con cabeceras canónicas, fechas ISO, decimales con punto y sin columnas excluidas, y SHALL registrar en el perfil las transformaciones aplicadas por columna.
- **DAT-009.** WHEN se normaliza una columna de fecha, THE SYSTEM SHALL interpretarla con el `formato_fecha` declarado y escribirla en ISO 8601 (AAAA-MM-DD). Con formato DD/MM/AAAA, `01/03/2023` SHALL resultar `2023-03-01`.
- **DAT-010.** IF hay más valores no nulos de fecha sin interpretar que `tolerancia_fallos_fecha` (por defecto 0), OR IF los datos contradicen el formato declarado (un valor con primer campo mayor que 12 bajo MM/DD, o segundo campo mayor que 12 bajo DD/MM), THEN THE SYSTEM SHALL abortar e informar hasta 10 ejemplos.
- **DAT-011.** WHEN se normaliza una columna decimal, THE SYSTEM SHALL convertir la coma decimal en punto, respetar el separador de miles declarado y producir un número (`1234,50` SHALL resultar `1234.5`). IF el porcentaje de valores no interpretables supera `tolerancia_fallos_decimal`, THEN THE SYSTEM SHALL abortar.
- **DAT-012.** WHEN las cabeceras de una tabla coinciden con un alias declarado en `alias_columnas` (por ejemplo AVALÚO y AVALUO), THE SYSTEM SHALL asignar la misma clave canónica y conservar `nombre_original` en el perfil.
- **DAT-013.** WHEN el usuario ejecuta `python -m ia5 normalize --diagnostico` sobre Vehículos Nuevos, THE SYSTEM SHALL escribir `data/profiles/vehiculos_nuevos/diagnostico.json` con, para cada año disponible, cabeceras, codificación, formato de fecha, representación del cantón, conteo de caracteres corruptos, número de filas y estado (`confirmada`, `refutada`, `no_concluyente`) de las hipótesis H1 a H6 con su evidencia.

### Perfil de verdad

- **DAT-014.** WHEN se ejecuta `python -m ia5 profile`, THE SYSTEM SHALL calcular el perfil de verdad de cada archivo principal sobre el archivo normalizado completo y escribir `data/profiles/<familia_id>/<archivo_id>.json`.
- **DAT-015.** THE SYSTEM SHALL incluir en el perfil `n_filas`, `n_columnas` y, por columna: `tipo_logico`, `es_codigo`, `n_nulos`, `pct_nulos`, `n_unicos`; para numéricas mínimo, máximo, media, mediana, desviación y cuantiles; para fechas mínimo y máximo en ISO; para categóricas y códigos los valores únicos con frecuencias; para texto la longitud mínima, máxima y media.
- **DAT-016.** WHEN se asigna `tipo_logico`, THE SYSTEM SHALL aplicar primero las declaraciones de `sources.yaml` (`columnas_codigo`, `tipos_forzados`) y después las heurísticas, registrando el origen (`config` o `heuristica`). IF `es_codigo` es verdadero, THEN THE SYSTEM SHALL marcar la columna como código aunque sus valores sean numéricos.
- **DAT-017.** THE SYSTEM SHALL guardar `valores_unicos` solo para columnas categóricas o código con `n_unicos` menor o igual que `max_valores_unicos`. IF se excede, THEN THE SYSTEM SHALL fijar `valores_unicos_completos: false` y no guardar la lista.
- **DAT-019.** THE SYSTEM SHALL tomar la unidad de cada columna únicamente de `configs/units.yaml`. IF el estado de la unidad no es `confirmada`, THEN THE SYSTEM SHALL dejar `unidad: null` en el perfil.
- **DAT-024.** WHEN `profile` se ejecuta dos veces sobre los mismos archivos y configuración, THE SYSTEM SHALL producir JSON idénticos byte a byte (claves ordenadas, redondeo fijo).

### Muestra y corpus

- **DAT-020.** WHEN se ejecuta `profile`, THE SYSTEM SHALL escribir `data/samples/<familia_id>/<archivo_id>_muestra.csv` con 20 filas elegidas al azar de toda la tabla con semilla 42, ya normalizadas y sin columnas excluidas. IF la tabla tiene menos de 20 filas, THEN THE SYSTEM SHALL incluirlas todas.
- **DAT-021.** WHEN se ejecuta `python -m ia5 profile --resumen`, THE SYSTEM SHALL escribir `data/profiles/resumen_corpus.json` con el número de familias, de columnas descriptibles y de columnas excluidas por motivo, y SHALL imprimir una advertencia mientras haya menos de 15 familias o menos de 150 columnas.
- **DAT-022.** IF dos familias tienen conjuntos de cabeceras normalizadas con similitud de Jaccard mayor o igual que `umbral_familia` (configurable; valor POR DECIDIR), THEN THE SYSTEM SHALL emitir una advertencia para que una persona decida si son una sola familia.
- **DAT-023.** THE SYSTEM SHALL versionar en git `data/profiles/`, `data/samples/` y el manifiesto de fuentes, y SHALL excluir de git `data/raw/` y `data/processed/`.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea que lo comprueba |
|---|---|
| URLs y esquemas de las otras 12 familias del SRI | T01-03 |
| Licencia del SRI y de SERCOP | T01-03, T01-04 |
| Unidades de Vehículos Nuevos (USD, cilindrada) | T01-19 |
| Cambios entre años (H1 a H6) | T01-15 |
| Las 15 familias suman exactamente la meta, sin margen | T01-22 |
| Falsos positivos del detector de identificadores por contenido | T01-12 |
| Valor de `max_valores_unicos`, `umbral_identificador`, `umbral_familia` | T01-17, T01-22 |

Hipótesis del diagnóstico (DAT-013): H1 cambian cabeceras entre años (AVALÚO/AVALUO, PAÍS/PAIS). H2 cambia la codificación. H3 cambia el formato de fecha. H4 el cantón es código o nombre según el año. H5 en 2025 se pierde la Ñ. H6 el archivo 2026 tiene 241.363 filas, latin-1 y 31,6 % de nulos en COLOR 2.
