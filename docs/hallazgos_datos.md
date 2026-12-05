# Hallazgos de datos (T01-03 y T01-04)

Investigación hecha el 2026-12-04 y 2026-12-05 sobre las páginas oficiales y sobre los archivos descargados a `data/raw/` (fuera de git). Todo lo que figura como POR VERIFICAR lo decide una persona en T01-17. No se rellenó nada hasta alcanzar la meta.

## Conteo alcanzado

> Estas cifras son la estimación previa a la ejecución. Las medidas reales (perfiles, 2026-12-05) están en «Ejecución real» más abajo y las sustituyen.

| Medida | SRI | SERCOP | Total |
|---|---|---|---|
| Familias admitidas (licencia leída) | 15 | 24 | 39 |
| Familias excluidas (`excluida: true`) | 2 | 0 | 2 |
| Columnas brutas del archivo principal | 127 | 2120 | 2247 |
| Columnas tras quitar las excluidas explícitas | 121 | 2097 | 2218 |
| Columnas con menos de 90 % de nulos (estimación de «descriptibles») | 121 | 201 | 322 |

- Meta 15 familias: la estimación daba 15 solo con el SRI. Tras la ejecución real, el SRI perfilado es 14 (`autorizados_oficio` falló) y 13 si `cierres` e `inscripciones` (Jaccard 1,00) son UNA familia. SERCOP suma por decisión del usuario una familia por tabla CSV (F2); el total 36 depende de esa decisión, y las tablas SERCOP comparten `main_ocid`.
- Meta 150 columnas: SRI solo llega a 121. Con SERCOP se supera. Ojo: `sercop_main` tiene 1922 columnas, de las cuales 1881 son `contracts_N_*` repetidas (209 contratos x 9 campos) casi vacías. Sin ellas `sercop_main` aporta 41 base (37 tras excluir 4). La cifra honesta de la estimación era la última fila (322); ver la medida real abajo (2179 con `sercop_main`, 262 sin ella).
- «Descriptible» está sin definir con precisión: la cifra es una estimación (columnas no excluidas con menos de 90 % de nulos). La define `resumen_corpus.json` en T01-16.

## Recuento de familias

- Las 39 familias admitidas cuentan cada tabla SERCOP como una familia (decisión del grupo, F2). Solo con el SRI hay 15 admitidas, pero 14 perfiladas tras la ejecución real (`autorizados_oficio` no se pudo normalizar) y 13 si `cierres` e `inscripciones` son una sola.
- Varias tablas SERCOP tienen cabeceras casi iguales (`tender_tenderers`, `awards_suppliers`, `bids_details_tenderers`; las dos `*_additionalclassifications`) y todas comparten `main_ocid`. En la partición (spec 04) todas las familias SERCOP irán en un solo grupo.

## Páginas leídas

- https://www.sri.gob.ec/datasets (enlaces y diccionarios). No contiene texto de licencia.
- https://www.sri.gob.ec/datos-abiertos (enlazada en el pie de la anterior): sección «Clasificación y licenciamiento de datos abiertos». Es la única fuente de licencia del SRI.
- https://descargas.sri.gob.ec/download/datosAbiertos/ (índice): responde HTTP 403 a WebFetch. No se construyó ninguna URL por patrón; solo se usaron las de la página `/datasets`.
- https://data.open-contracting.org/en/publication/110 (SERCOP).

## Licencias

- SRI. Texto copiado de https://www.sri.gob.ec/datos-abiertos: «Licencia Creative Commons CC BY: El crédito debe ser otorgado al creador. Esta licencia permite a los reutilizadores distribuir, remezclar, adaptar y construir sobre el material en cualquier medio o formato, siempre y cuando la atribución se de al creador. La licencia permite un uso comercial.» Enlace de esa página: https://creativecommons.org/licenses/by/4.0/deed.es. La página habla del portal en general, no de cada dataset. POR VERIFICAR (T01-17): que una persona confirme que aplica a cada familia. `fecha_verificacion: null`.
- SERCOP. «Publisher's license: Creative Commons Attribution 3.0 Ecuador (CC BY 3.0 EC)», enlace https://creativecommons.org/licenses/by/3.0/ec/, política de publicación https://datosabiertos.compraspublicas.gob.ec/PLATAFORMA/documentos/politica-publicacion-SERCOP-OCDS.pdf. El pie de la página OCP dice que su propia licencia CC BY 4.0 no cubre los datos OCDS. Exige atribución e indicar cambios. `fecha_verificacion: null`.

## Familias del SRI (archivo principal propuesto)

Todas con codificación y separador comprobados en bytes: UTF-8 estricto y, si falla, latin-1. «Cols» es el número de columnas de la cabecera.

| familia_id | Archivo principal (URL) | Cols | Filas | Codif. | Sep. | Diccionario XLSX |
|---|---|---|---|---|---|---|
| vehiculos_nuevos | `https://descargas.sri.gob.ec/download/datosAbiertos/SRI_Vehiculos_Nuevos_2025.csv` | 20 | 482754 | latin-1 | `;` | SRI_Vehiculos_DD.xlsx |
| recaudacion | `.../sri_recaudacion_2025.csv` | 11 | 696289 | latin-1 | `\|` | SRI_Diccionario_Recaudacion.xlsx |
| ventas_compras | `www.sri.gob.ec/o/.../41a94fef-.../sri_ventas_2025.csv` | 16 | 47784 | utf-8 (BOM) | `,` | SRI_Diccionario_Ventas.xlsx |
| iaenp_mensual | `.../b517acd4-.../SRI_IAENP_Mensual.csv` | 7 | 280 | latin-1 | `;` | SRI_Diccionario_IAENP.xlsx |
| iaenp_trimestral | `.../93a266d2-.../SRI_IAENP_Trimestral.csv` | 7 | 93 | latin-1 | `;` | SRI_Diccionario_IAENP.xlsx |
| presion_fiscal | `.../7e45627e-.../SRI_Presion_Fiscal.csv` | 5 | 3364 | latin-1 | `;` | SRI_Diccionario_Presion.xlsx |
| contribuyentes_activos | `.../sri_activos_2024.csv` | 12 | 398682 | latin-1 | `\|` | SRI_RUC_DD.xlsx |
| inscripciones | `www.sri.gob.ec/DocumentosAlfrescoPortlet/.../sri_inscripciones_2024.csv` | 6 | 4502 | latin-1 | `\|` | SRI_RUC_DD.xlsx |
| cierres | `.../DocumentosAlfrescoPortlet/.../sri_cierres_2024.csv` | 6 | 4959 | latin-1 | `\|` | SRI_RUC_DD.xlsx |
| emisores_cel | `.../EMISORES_CEL_2024.csv` | 8 | 152932 | utf-8 (BOM) | tab | SRI_CEL_DD.xlsx |
| comprobantes_cel | `.../COMPROBANTES_CEL_2025.zip` (manual) | 9 | >1500000 | utf-8 | `\|` | SRI_CEL_DD.xlsx |
| facturacion_fisica | `.../FACTURACION_FISICA_2025.zip` (manual) | 9 | 26519 | utf-8 | `\|` | SRI_autorizaciones_físicas.xlsx |
| autorizados_oficio | `.../SRI_CONTRI_AUTO_OFICIO_COMP_ELECT_2025.csv` | 3 | 250920 | latin-1 | `,` | SRI_CONTRI_AUTO_OFICIO_COMP_ELECT_DD.xlsx |
| agregadores_pago | `.../c0bd362d-.../SRI_AGREGADORESPAGO.csv` | 4 | 12 | latin-1 | `;` | SRI_Agregadorespago_DD.xlsx |
| mercados_en_linea | `.../4fd0da0f-.../SRI_MERCADOSENLINEA.csv` | 4 | 24 | latin-1 | `;` | SRI_Mercadosenlinea_DD.xlsx |

Notas:

- Las URLs completas, los bytes y los SHA-256 están en `configs/sources.yaml`. Las URLs de diccionario son las de la página `/datasets`.
- Elección del año principal: «el año completo más reciente». Para activos, inscripciones, cierres y emisores CEL, 2025 y 2026 solo se publican como `.tar.gz` o `.zip`. Se propuso 2024 (último CSV plano) para no obligar a descomprimir. Es una propuesta; la revisa una persona en T01-17.
- Comprobantes CEL y facturación física solo existen como ZIP en todos los años: `descarga: manual`, CSV extraído a mano a `data/raw/<familia_id>/<archivo_id>.csv`. SHA-256 del ZIP comprobantes: `5a621ef2c99e0f278349219f1b49579d2ddf52bb54e16e8da718047e0ec5f2e7`; ZIP facturación: `6c2f6af535b4365f3bc79b773bb74744386c55b62369d47be634a4edd45faea8`. El `sha256_esperado` del YAML es el del CSV extraído. Comprobantes CEL 2025 pesa 625.559.351 bytes; solo se leyeron las primeras 1,5 millones de filas.
- Los demás años de cada familia (URLs literales de la página) no están en el YAML, salvo Vehículos Nuevos:
  - Recaudación 2017 a 2026: `https://descargas.sri.gob.ec/download/datosAbiertos/sri_recaudacion_AAAA.csv`.
  - Ventas 2017 a 2026: ids distintos en `www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/<uuid>/sri_ventas_AAAA.csv` (listados en la página).
  - Activos 2017 a 2024 `.csv`, 2025 y 2026 `.tar.gz`, en `descargas.sri.gob.ec/download/datosAbiertos/sri_activos_AAAA`.
  - Inscripciones y cierres 2017 a 2024 `.csv` (hosts mixtos), 2025 y 2026 `.tar.gz`.
  - Emisores CEL 2017 a 2024 `.csv` (nombres mixtos `EMISORES_CEL_` y `SRI_emisores_cel_`), 2025 y 2026 `.zip`.
  - Comprobantes CEL 2017 a 2026 `.zip`; autorizaciones físicas 2017 a 2026 `.zip` (`SRI_AUTORIZACIONESFISICAS_AAAA.zip` hasta 2023 y `FACTURACION_FISICA_AAAA.zip` desde 2024).
  - Autorizados de oficio 2022 a 2025.

### Excluidas (no se descargan)

- `catastro_ruc_provincia`: 24 ZIP provinciales `SRI_RUC_<Provincia>.zip`. Motivo: RUC, razón social y nombre comercial. Diccionario: `SRI_Diccionario_Catastro.xlsx`.
- `empresas_fantasmas`: `SRI_Catastro_Empresas_Fantasmas.csv`. Motivo: listado nominal. Diccionario: `SRI_CATASTRO_EMPRESAS_FANTASMAS_DD.xlsx`.
- Ambas están en el YAML con `excluida: true` y `motivo_exclusion`.

## Vehículos Nuevos, 2017 a 2026 (observación; la comprobación de H1 a H6 es de `normalize --diagnostico`)

Los diez años se descargaron sin fallos.

| Año | Bytes | Filas | Codif. | Cols | Cabecera de fecha | Formato real de los valores | AVALUO |
|---|---|---|---|---|---|---|---|
| 2017 | 40975085 | 275320 | latin-1 | 20 | sin fechas completas (Mes Adquisición) | n/a | coma |
| 2018 | 61050411 | 366696 | latin-1 | 19 | `(MM/DD/AA)` | `28/12/2018 21:50` (DD/MM/AAAA con hora) | punto |
| 2019 | 64399472 | 366354 | latin-1 | 19 | `(MM/DD/AA)` | `27/12/2019 22:46:06` | coma |
| 2020 | 50238321 | 322187 | latin-1 | 19 | `(DD/MM/AA)` | `27-Nov-20` | coma |
| 2021 | 112289200 | 661062 | latin-1 | 21 | `(DD/MM/AA)` | `2-dic-21` | coma |
| 2022 | 105486924 | 629524 | latin-1 | 21 | `(DD/MM/AA)` | `28-dic-22` | coma |
| 2023 | 91106215 | 555126 | latin-1 | 21 | `(DD/MM/AA)` | `2-nov-23` | coma |
| 2024 | 75645106 | 460550 | latin-1 | 21 | `(DD/MM/AA)` | `9/12/2024` | coma |
| 2025 | 78667373 | 482754 | latin-1 | 20 | `(DD/MM/AAAA)` | `17/9/2025` | coma |
| 2026 | 98248153 | 568425 | utf-8 con BOM | 20 | `(DD/MM/AAAA)` | `25/11/2026` | coma |

Hechos observados:

- 2018 y 2019: la cabecera dice `MM/DD` pero el primer campo llega a 31. Los datos son DD/MM. La cabecera contradice los datos.
- 2021 a 2024 traen una 21.ª columna sin nombre, 100 % vacía (separador final).
- La Ñ y las tildes se pierden como `?` literal en 2024 (578 apariciones entre letras) y en 2025 (6169). No hay U+FFFD en ningún archivo.
- El cantón es código en 2017 a 2025 y nombre en 2026. En 2026 `COLOR 2` tiene 57858 nulos de 568425 filas (10,2 %); la cifra 241.363 filas y 31,6 % de `datos.md` no se observó en esta descarga. Se deja a `normalize --diagnostico`.
- 2025: `AVALUO` mezcla enteros y coma decimal (`32092,75`); 2026: coma en todas las filas (`170930,00`). No hay separador de miles en ningún año. 2018 usa punto.
- En 2025 y 2026 los días van sin cero a la izquierda en algunos registros (`17/9/2025`); 2026 con cero. El campo día llega a 31 y el mes a 12, así que DD/MM/AAAA queda desambiguado. Con ese motivo se fijó `DD/MM/AAAA` solo para 2024, 2025 y 2026.
- Alias cargados en el YAML: la cabecera con sufijo de formato `(DD/MM/AA)` y `(MM/DD/AA)` se iguala a la de 2025, `CODIGO SUB CATEGORIA` a `CATEGORIA`, `CODIGO VEHICULO` a `CODIGO_DE_VEHICULO` (nombres del diccionario) y `Valor Avaluo` a `AVALUO`. No se igualaron: `PERSONA NATURAL - SOCIEDAD` (2021) y las demás cabeceras de 2017 (`Código Vehículo 1`, `Sub Categoria 1`, `Forma de Adquisición`...). POR VERIFICAR (T01-17).

## Formatos que el validador no admite (`FORMATOS_FECHA` solo `DD/MM/AAAA`, `MM/DD/AAAA`, `AAAA-MM-DD`)

No se declaró `formato_fecha` y queda como comentario en el YAML:

- Vehículos 2018 y 2019 (con hora), 2020 a 2023 (`D-Mmm-AA`, mes en español, año de dos dígitos).
- `autorizados_oficio` `FECHA_CERTIFICACION`: `01/01/2025 00:33:33` (día llega a 31).
- SERCOP: fechas `2025-10-07T17:00:00-05:00` (ISO con hora y zona). Por eso `columna_temporal_principal` de SERCOP es `null`.
- `agregadores_pago` `FECHA_DESDE`: `1/8/2022`, `1/10/2022`, `1/12/2022`... Ningún campo supera 12 en la primera posición. DD/MM frente a MM/DD sin desambiguar: POR VERIFICAR (T01-17). `columna_temporal_principal: null`.
- `mercados_en_linea` `FECHA_DESDE`: el primer campo llega a 20, así que `DD/MM/AAAA` está fijado.

## Otros hallazgos y riesgos

- `autorizados_oficio_2025.csv`: 256 filas con comas sin comillas dentro de `RAZON_SOCIAL`, que no tienen 3 campos. Un lector estricto (pandas con separador `,`) fallará. Además tiene 229 bytes en 0x80-0x9F, así que la codificación real podría ser cp1252, no latin-1. Tras excluir `NUMERO_RUC` y `RAZON_SOCIAL` queda 1 columna descriptible. Se dejó en el YAML con la advertencia; una persona decide si sale del corpus.
- `agregadores_pago` (12 filas) y `mercados_en_linea` (24 filas): tras excluir RUC y razón social quedan 2 columnas, y en agregadores una es constante (`SI`). Con 12 filas la muestra lleva todas.
- `presion_fiscal`: 2 de 3364 valores van en notación científica con coma (`9,39E-03`, Dinamarca 2008 y 2009). `tolerancia_fallos_decimal: 0.1` (POR DECIDIR, T01-17), porque con `0.0` abortaría.
- `emisores_cel` y `comprobantes_cel`: el diccionario publica otros nombres de cabecera (`ANIO_EMISION`, `PROVINCIA_CONTRIBUYENTE`...) que los de `emisores_cel` (`ANIO_CERTIFICACION`, `DES_PROVINCIA`...). `facturacion_fisica` trae `NUMERO_AUTORIZACIONES`, que no figura en su diccionario. Los diccionarios de `contribuyentes_activos`, `inscripciones` y `cierres` (`SRI_RUC_DD.xlsx`) no listan `TOTAL`.
- `ventas_compras`: el diccionario tiene dos hojas (`Hasta 2024` y `Desde 2025`) con nombres distintos (`VENTAS_NETAS_TARIFA_12` frente a `..._GRAVADA`). El archivo 2025 sigue la hoja `Desde 2025`.
- `www.sri.gob.ec` no responde a `curl -I` (HEAD) pero sí a GET con User-Agent de navegador; el sitio ignora `Range` y devuelve el archivo completo. Todas las descargas se hicieron con GET completo.

## SERCOP (OCDS, publicación 110, año 2025)

Fuente: `https://data.open-contracting.org/en/publication/110/download?name=2025.csv.tar.gz` (102.711.855 bytes, SHA-256 `0e48b14ad4d80b701fb350b5f0a187f8e3a694ddd5a9a760a5b08785619f101e`). Datos disponibles de enero de 2015 a noviembre de 2026; también hay `.jsonl.gz` y `.xlsx`. Se usó 2025 CSV, el último año completo.

La publicación ofrece un `.tar.gz` con 24 CSV. Cada tabla es una familia (`origen: sercop`), todas `descarga: manual` con el CSV extraído a `data/raw/<familia_id>/<familia_id>_2025.csv`. El nombre de la familia sale del de la tabla en minúsculas: `awards_items_valueBreakdown.csv` pasa a `sercop_awards_items_valuebreakdown`. Todos UTF-8, separador `,`, sin BOM. No hay diccionario XLSX (`url_diccionario: null`).

| Tabla | Cols | Filas | Excluidas |
|---|---|---|---|
| main | 1922 | 111983 | buyer_id, buyer_name, tender_procuringEntity_id, tender_procuringEntity_name |
| parties | 15 | 338460 | id, name, address_streetAddress, identifier_id, identifier_scheme, identifier_legalName, contactPoint_name |
| tender_enquiries | 10 | 222064 | author_id, author_name |
| tender_tenderers | 5 | 143217 | id, name |
| awards_suppliers | 5 | 109580 | id, name |
| auctions_stages_bids_tenderers | 7 | 112120 | id, name |
| auctions_winningBids_tenderers | 6 | 13545 | id, name |
| bids_details_tenderers | 5 | 1963 | id, name |
| auctions | 6 | 13545 | |
| auctions_stages | 5 | 13545 | |
| auctions_stages_bids | 9 | 112120 | |
| auctions_stages_rounds | 7 | 13545 | |
| auctions_winningBids | 8 | 13545 | |
| awards | 15 | 109580 | |
| awards_items | 18 | 173763 | |
| awards_items_additionalClassifications | 8 | 172158 | |
| awards_items_valueBreakdown | 8 | 352052 | |
| bids_details | 5 | 1963 | |
| bids_statistics | 7 | 4069 | |
| contracts | 11 | 107539 | |
| relatedProcesses | 7 | 83279 | |
| tender_items | 15 | 92686 | |
| tender_items_additionalClassifications | 8 | 91628 | |
| tender_lots | 8 | 16968 | |

Hechos y decisiones:

- Exclusión de nombres e identificadores: «ante la duda, se excluye». Los patrones por nombre del código son en español (`nombre`, `razon_social`...) y no cubren `name`, `legalName`, `streetAddress` ni los ids `EC-RUC-...` (13 dígitos más sufijo, que el patrón de contenido tampoco reconoce). Por eso van en `columnas_excluidas`. Una persona revisa la lista en T01-17 (por ejemplo `identifier_scheme`, constante, quedó excluida por pertenecer al grupo de identificación).
- Las cuantías (`*_amount`) llevan punto decimal; se declararon en `columnas_decimales` solo las de `sercop_main` base (los `contracts_N_*` no).
- `sercop_main` y los `contracts_N`: 1881 columnas casi vacías. Solo 33 columnas de `main` tienen menos de 90 % de nulos.
- `address_postalCode` de `parties` y varios textos libres parecen fechas (`17-21-266`) pero no lo son; no se declararon.
- Moneda: `value_currency` vale `USD` en todas las filas observadas, pero no hay diccionario que lo confirme. Las unidades siguen `POR VERIFICAR`.

## Archivos auxiliares

- `configs/units.yaml`: NO está creado todavía. El borrador (55 entradas, validado con `cargar_units`) está en `data/raw/units.yaml.borrador` y debe copiarse a `configs/units.yaml` (pendiente de aprobación del usuario): la escritura en `configs/units.yaml` quedó fuera del alcance de esta pasada. Todas las entradas son `POR VERIFICAR`, `fuente.archivo` igual a la URL del diccionario (o a la publicación OCDS para SERCOP), `verificado_por` y `fecha` en `null`. Las filas citadas son las observadas en el XLSX, no confirman la unidad.
- Diccionarios XLSX descargados a `data/raw/_diccionarios/` (fuera de git).

## Lo que queda POR VERIFICAR

1. Licencia de cada familia: que una persona confirme el texto y complete `fecha_verificacion` (T01-17).
2. Año principal propuesto (2024 para activos, inscripciones, cierres y emisores CEL; 2025 en el resto).
3. Formato de fecha de las columnas no declaradas (ver sección de formatos).
4. Umbrales y `max_valores_unicos` (comentario `# POR DECIDIR: revisar en T01-17`).
5. Unidades (todas), incluida la de `value_amount` de SERCOP y `TOTAL` de las estadísticas del RUC.
6. `autorizados_oficio`: lectura con filas malformadas y posible cp1252.
7. Tolerancia decimal de `presion_fiscal` y alias de 2017 y de `PERSONA NATURAL - SOCIEDAD`.

## Ejecución real (T01-24, 2026-12-05)

Comandos: `download` (86 s; 22 archivos automáticos, todos con el SHA-256 esperado), `normalize` (381 s), `normalize --diagnostico --familia vehiculos_nuevos` (37 s), `profile --resumen` (216 s). `configs/units.yaml` no existe: todas las unidades salen `null`.

### Conteos (tal como salen de `data/profiles/resumen_corpus.json`)

| Medida | Valor |
|---|---|
| `n_familias` | 36 |
| `n_columnas_descriptibles` | 2179 (262 sin `sercop_main`) |
| Familias admitidas en `sources.yaml` | 39 (3 sin perfil, ver abajo) |
| Familias fuera del corpus | 2 (`catastro_ruc_provincia`, `empresas_fantasmas`) |

Las dos metas (15 familias, 150 columnas) se superan en cifras brutas, pero `sercop_main` aporta 1917 de las 2179 columnas (casi todas `contracts_N_*`, casi vacías). Sin `sercop_main` quedan 262 (la meta de 150 se alcanza también así). Del SRI hay 14 familias perfiladas (las 15 admitidas menos `autorizados_oficio`; 13 si `cierres` e `inscripciones` son una sola); de SERCOP, 22 de 24 (cada tabla es una familia por F2, con `main_ocid` en común, así que la partición las tratará como un grupo). La meta de 15 familias solo se alcanza contando las tablas SERCOP.

Advertencias del resumen (43): 36 `licencia sin confirmar por una persona (fecha_verificacion vacía)`; 3 `familia admitida sin perfil`; 2 de exclusión de fuente; 2 de similitud de cabeceras: `cierres` e `inscripciones` (Jaccard 1,00) y `sercop_auctions_stages_bids` con `sercop_auctions_winningbids` (Jaccard 0,89) podrían ser UNA familia. Decide una persona (T01-17).

### Familias que fallaron en `normalize` (sin perfil, sin cambios en `sources.yaml`)

| Familia | Paso | Error |
|---|---|---|
| `autorizados_oficio` | normalize | `no se pudo leer con codificación 'latin-1' (Error tokenizing data. C error: Expected 3 fields in line 989, saw 8)`. Son las filas con comas sin comillas ya anotadas; no hay arreglo inequívoco desde `sources.yaml`. |
| `sercop_awards_items` | normalize | `la columna 'CLASSIFICATION_ID' contiene valores con formato de cédula, RUC o correo` |
| `sercop_tender_items` | normalize | `la columna 'CLASSIFICATION_ID' contiene valores con formato de cédula, RUC o correo` |

`CLASSIFICATION_ID` en SERCOP: en las primeras 300.000 filas todos los valores son numéricos de 8 a 13 dígitos (la mayoría de 9 a 11), con 5126 y 6458 valores distintos. Parecen códigos de clasificación de producto y no cédulas ni RUC (los de 10 y 13 dígitos activan el detector por contenido), pero eso lo decide una persona con un `columnas_permitidas` y su `motivo` (T01-17). No se tocó el detector ni el umbral.

### Diagnóstico de Vehículos Nuevos (`normalize --diagnostico`)

H1 confirmada, H2 confirmada, H3 confirmada, H4 confirmada, H5 confirmada, H6 refutada. El detalle y la evidencia están en `data/profiles/vehiculos_nuevos/diagnostico.json`. Registrar en `sources.yaml` lo que cambia es T01-15 (humana).

### Privacidad: exclusiones y guarda de muestras

- La primera revisión (solo 10 o 13 dígitos y correos) halló que `sercop_awards.DESCRIPTION` traía RUC y razón social del oferente (2 de 20 filas) y que `sercop_main.PLANNING_BUDGET_ID` traía un valor de 13 dígitos. La revisión posterior de Task 16 (fix 1) añadió que `sercop_parties.CONTACTPOINT_URL` (sitios web de empresas) y `sercop_tender_enquiries.DESCRIPTION`/`ANSWER` (texto libre de oferentes) también eran riesgo.
- Por «ante la duda, se excluye» (`datos.md`), `configs/sources.yaml` excluye ahora `sercop_awards.DESCRIPTION`, `sercop_main.PLANNING_BUDGET_ID`, `sercop_parties.CONTACTPOINT_URL` y `sercop_tender_enquiries.DESCRIPTION`/`ANSWER`, con el motivo en un comentario. Solo una persona los readmite (T01-17) con `columnas_permitidas` y `motivo`. Tras volver a normalizar y perfilar, las 36 muestras salen limpias y se versionan.
- Guarda automática: `muestreo.sin_dato_personal` descarta de la muestra (después del muestreo con semilla 42) toda fila con 10 o 13 dígitos seguidos o un correo en cualquier celda y `profile` imprime en stderr cuántas descartó (sin mostrar valores). En la ejecución real descartó 0 filas en todas las familias.
- Riesgo que sigue abierto: los nombres de personas o empresas sin dígitos dentro de texto libre no se detectan de forma automática (por ejemplo, `TENDER_TITLE`, `TENDER_DESCRIPTION`, `PLANNING_RATIONALE` de `sercop_main`, `TITLE` de `sercop_tender_lots`). Una persona revisa las muestras en T01-17 antes de enviarlas a un modelo externo.
- `CLASSIFICATION_ID` (`sercop_awards_items`, `sercop_tender_items`) no se readmitió: la decisión es humana (T01-17). Esas 2 familias siguen sin perfil.
- Revisión final del plan 01: `sources.yaml` lleva ahora `patrones_nombre_sensible` globales para esquemas en inglés (`name`, `legalname`, `streetaddress`, `email`, `telephone`, `faxnumber`, `contactpoint`, por token). Sobre los archivos reales solo alcanzan una columna aún no excluida: `UNIT_NAME` de `sercop_awards_items` y `sercop_tender_items` (unidad de medida del ítem, falso positivo probable; las dos familias ya no se normalizan por `CLASSIFICATION_ID`). Se readmite, si procede, con `columnas_permitidas` y `motivo` (T01-17). Tras volver a ejecutar `normalize` y `profile --resumen` los conteos no cambian (36 familias, 2179 columnas descriptibles, 43 advertencias, 32 columnas excluidas por lista) y perfiles y muestras salen idénticos. `profile` aborta ahora si el procesado conserva una columna que la configuración vigente excluye o si su SHA-256 no es el del manifiesto: hay que repetir `normalize --familia <f>`.
