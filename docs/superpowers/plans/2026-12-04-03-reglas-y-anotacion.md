# Spec 03 Reglas, features y anotación. Plan de implementación

> **Para agentes:** SUB-SKILL OBLIGATORIA: superpowers:subagent-driven-development (recomendada) o superpowers:executing-plans. Pasos con casillas (`- [ ]`).

**Goal:** Extraer afirmaciones de descripciones en español, juzgarlas con cinco reglas deterministas contra el perfil de verdad, calcular features `x_*` y producir la hoja de anotación ciega con su clave, la selección doble y la fusión con kappa de Cohen, sin que ningún código cree etiquetas.

**Architecture:** `afirmaciones.py` convierte texto en afirmaciones con posición. `reglas.py` las compara con el perfil de verdad (spec 01), `units.yaml` y `configs/reglas.yaml`, y devuelve 5 resultados y un veredicto. `rasgos.py` reutiliza ambos para `features.csv`. `anotacion.py` arma hoja y clave, valida hojas humanas, calcula kappa y fusiona. Reglas y rasgos nunca leen `data/annotations/`.

**Tech Stack:** Python 3.12 (`.venv`), pandas, numpy, pyyaml, pytest. Sin dependencias nuevas.

**Spec:** `.kiro/specs/03-reglas-y-anotacion/{requirements,design,tasks}.md`, `docs/guia_anotacion.md`, esquema del perfil en `.kiro/specs/01-datos-y-perfil/design.md`, nombres en `docs/superpowers/plans/00-contratos.md`.

## Global Constraints

- Nombres públicos exactos de `00-contratos.md` (`TIPOS_ERROR`, `COLUMNAS_ERR`, `extraer_afirmaciones`, `evaluar_reglas`, `veredicto`, `COLUMNAS_X`, `COLUMNAS_META`, `calcular_rasgos`, `COLUMNAS_HOJA`, `kappa_cohen`, `resumen_perfil_verdad`, `validar_fila`, `guardar_fila_atomica`). Lo nuevo se añade en el módulo propio.
- Identificadores en español, ASCII, `snake_case`. Semilla 42 vía `ia5.azar.rng()`; nunca `random_state=None`.
- Ningún LLM etiqueta ni verifica. Reglas y rasgos no leen anotaciones. Ningún código escribe etiquetas; solo `annotation-sheet` y `merge-annotations` escriben en `data/annotations/`.
- Un ítem sin anotación humana queda sin etiqueta final. Kappa indefinido es `None` en Python y `"indefinido"` en JSON, nunca 0 ni 1.
- Las columnas `x_*` no contienen ni derivan de `modelo_alias`, `modelo_id`, `condicion` ni fecha de generación.
- La hoja no contiene `modelo_alias`, `modelo_id`, `condicion`, resultados de reglas, features ni el texto del perfil de AutoDDG.
- Pruebas sin red ni claves. Datos en `tests/fixtures/FIXTURE_*` con `datos_origen: "fixture"`. Las pruebas escriben solo en `tmp_path` (`monkeypatch.chdir(tmp_path)`); nunca en `reports/`, `models/` ni `data/annotations/` reales.
- Valores iniciales de `configs/reglas.yaml`: marcados `# POR DECIDIR (piloto, T03-18)`. `x_desv_rel_rango`: marcado `# POR CONFIRMAR (humano, T03-13)`.
- `rules --calibrar` aborta (código 1) si `configs/split.yaml` falta o no tiene `congelado: true`; usa solo `familias_train`.
- Códigos de salida del CLI: 0 ok, 1 error de datos o validación.
- Pruebas: `.venv/Scripts/python -m pytest <archivo> -q`.
- Al terminar cada tarea, marcar su casilla `T03-xx` en `.kiro/specs/03-reglas-y-anotacion/tasks.md`.

## Review Focus

1. Separador de miles con espacio no separable (U+00A0) o espacio fino (U+202F), habitual en texto de LLM: `1 234` debe dar 1234 igual que con espacio normal. Prueba en Task 3.
2. «valores» o «como» sin enumeración detrás («tiene valores nulos», «como se observa en la tabla») no deben producir `valor_citado`; si no, VALOR_INEXISTENTE da falsos positivos. Prueba en Task 5.
3. Hoja reabierta y guardada en Excel en español (BOM UTF-8 y separador `;`): `merge-annotations` debe leerla igual o abortar con mensaje claro, nunca leer una sola columna basura. Prueba en Task 16.
4. Repetir `annotation-sheet` con clave u hoja existente no debe sobrescribirlas: se perdería la anotación humana o el vínculo `id_item`→modelo. Prueba en Task 15.
5. Repetir `merge-annotations` no debe borrar las resoluciones que una persona ya escribió en `desacuerdos.csv`. Prueba en Task 17.

---

## Fixture compartido (lo crea Task 2, lo usan las demás)

`tests/fixtures/FIXTURE_perfil_juguete.json`, esquema exacto de spec 01 más `datos_origen: "fixture"`. Valores ILUSTRATIVOS de la guía §4:

- Tabla: `familia_id: "FIXTURE_matriculas"`, `archivo_id: "FIXTURE_2024"`, `sha256_origen: "0"*64`, `n_filas: 1000`, `n_columnas: 5`, `codificacion: "utf-8"`, `separador: ","`, `normalizacion: {fechas:{}, decimales:{}, alias_aplicados:{}}`, `columna_temporal_principal: "FECHA_REGISTRO"`, `excluidas: []`.
- `FECHA_REGISTRO`: `fecha`, `fecha: {min:"2024-01-03", max:"2024-12-28", formato_origen:"DD/MM/AAAA"}`, `n_unicos: 300`.
- `PRECIO_USD`: `numerico_continuo`, `unidad: "USD"`, `numerico: {min:4500, max:82000, media:21300, mediana:18000, desv:9000, cuantiles:{p05:5000, p25:12000, p50:18000, p75:26000, p95:52000}}`, `n_nulos: 0`, `pct_nulos: 0.0`, `n_unicos: 950`, `cardinalidad_rel: 0.95`.
- `COMBUSTIBLE`: `categorico`, `valores_unicos`: GASOLINA 600, DIESEL 300, ELECTRICO 60, HIBRIDO 40; `valores_unicos_completos: true`, `n_unicos: 4`.
- `COD_ZONA`: `categorico`, `es_codigo: true`, valores `"1"`…`"9"`, completos, `n_unicos: 9`.
- `COLOR_2`: `categorico`, `n_nulos: 316`, `pct_nulos: 31.6`, `n_unicos: 12`, `valores_unicos: [BLANCO, NEGRO]`, `valores_unicos_completos: false`.
- Campos no listados toman el valor neutro del esquema (`tipo_origen: "config"`, `es_codigo: false`, `numerico/fecha/texto: null`, etc.).

`tests/conftest.py` expone: `perfil` (dict cargado), `cfg_reglas` (carga `configs/reglas.yaml` del repo), `unidad_usd = {"unidad": "USD", "factor": 1.0}`, y `corpus_tmp(tmp_path, monkeypatch)` que hace `chdir`, copia el perfil a `data/profiles/FIXTURE_matriculas/FIXTURE_2024.json` y a una segunda familia `FIXTURE_ventas` (mismo contenido, `familia_id` cambiado), escribe `configs/units.yaml` (PRECIO_USD `confirmada`), `configs/sources.yaml` mínimo y `data/descriptions/descriptions.jsonl` desde `tests/fixtures/FIXTURE_descripciones.jsonl` (10 registros del esquema de spec 02, 2 familias × 5 descripciones, modelos `m1`/`m2`, `estado: "ok"`, `analisis: true`, 3 con `piloto: true`, `datos_origen: "fixture"`).

Descripciones de juguete reutilizadas:
- `D_ERR` (PRECIO_USD): «Precio en miles de dólares. El máximo es 85 mil y el mínimo 4.500. Además, 31,6 % del total. Datos de 2017 a 2025.»
- `D_OK` (PRECIO_USD): «Precio en dólares. El máximo es 82.000 y el mínimo 4.500. Datos de 2024.»

---

### Task 1: Catálogo de errores (T03-01)

**Files:** Create `src/ia5/catalogo.py`, `tests/test_catalogo.py`.

**Interfaces:**
- Produces: `TIPOS_ERROR = ("RANGO_FECHAS","UNIDADES","VALOR_INEXISTENTE","TIPO_COLUMNA","CIFRAS")`; `COLUMNAS_ERR = tuple(f"err_{t}" for t in TIPOS_ERROR)`; `CATALOGO: dict[str, dict]` con `nombre` y `definicion` (texto corto copiado de la guía §5).

- [ ] **Step 1: Pruebas que fallan.** `test_codigos_iguales_a_guia`: extrae con regex `^### ([A-Z_]+)$` los encabezados de `docs/guia_anotacion.md` §5 y compara `set == set(TIPOS_ERROR)`. `test_columnas_err_iguales_a_guia`: extrae de la tabla §7 los nombres `` `err_*` `` y compara con `COLUMNAS_ERR` en orden. `test_catalogo_tiene_definicion`: `set(CATALOGO) == set(TIPOS_ERROR)` y cada `definicion` no vacía. (La comparación con `COLUMNAS_HOJA` se añade en Task 15.)
- [ ] **Step 2:** `.venv/Scripts/python -m pytest tests/test_catalogo.py -q` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3:** Implementar `src/ia5/catalogo.py`.
- [ ] **Step 4:** Mismo comando → PASS.
- [ ] **Step 5:** Commit `feat(catalogo): cinco tipos de error y consistencia con la guía`. Marcar T03-01.

### Task 2: `configs/reglas.yaml`, validador y fixture (parte de T03-06)

**Files:** Create `configs/reglas.yaml`, `tests/fixtures/FIXTURE_perfil_juguete.json`, `tests/fixtures/FIXTURE_descripciones.jsonl`, `tests/conftest.py`, `tests/test_config_reglas.py`. Modify `src/ia5/config.py` (añadir `cargar_reglas`).

**Interfaces:**
- Produces: `cargar_reglas(ruta: Path = Path("configs/reglas.yaml")) -> dict` (lanza `ErrorConfig` con la ruta de la clave). Claves obligatorias y valores iniciales, todos con comentario `# POR DECIDIR (piloto, T03-18)`:
  - `ventana_contexto: 3` (tokens; no cruza fin de oración `.`, `;`, `:`).
  - `palabras_clave`: `maximo: [máximo, máxima, mayor, hasta]`, `minimo: [mínimo, mínima, menor, desde]`, `conteo: [registros, filas, valores distintos, categorías, observaciones]`, `nulos: [nulos, vacíos, faltantes, sin dato]`, `media: [media, promedio]`, `mediana: [mediana]`, `desviacion: [desviación]`.
  - `tolerancia_relativa: 0.01`, `distancia_max: 0`, `min_cifras_significativas: 2`, `max_unicos_discreto_categorico: 20`.
  - `unidades_canonicas`: variante → `{unidad, factor}`: `dólares`/`USD`/`dólares estadounidenses` → USD 1; `miles de dólares` → USD 1000; `millones de dólares` → USD 1000000; `euros` → EUR 1; `litros` → L 1; `centímetros cúbicos`/`cc` → CC 1.
  - `palabras_tipo`: `numerico: [numérica, numérico, continua, cuantitativa]`, `categorico: [categórica, categórico, categoría]`, `fecha: [fecha, temporal]`, `codigo: [código, identificador]`, `texto: [texto, texto libre]`, `booleano: [booleana, binaria, sí o no]`.
  - `claves_enumeracion: [tales como, por ejemplo, como, incluye, valores]` (más largas primero).
  - `rejilla_tolerancia_relativa: [0.0, 0.005, 0.01, 0.02, 0.05]`.
  - `calibrado: null`.

- [ ] **Step 1: Pruebas que fallan.** `test_reglas_yaml_valido`: `cargar_reglas()` devuelve las claves anteriores y `cfg["tolerancia_relativa"] == 0.01`. `test_falta_clave_informa_ruta`: YAML sin `palabras_clave` → `ErrorConfig` cuyo mensaje contiene `"palabras_clave"`. `test_tolerancia_negativa_rechazada`: `-0.1` → `ErrorConfig` con `"tolerancia_relativa"`. `test_fixture_perfil_esquema_spec01`: el JSON tiene exactamente las claves de tabla de spec 01 más `datos_origen == "fixture"`, y cada columna las 17 claves del objeto de columna. `test_reglas_yaml_marca_por_decidir`: el texto de `configs/reglas.yaml` contiene `"POR DECIDIR"`.
- [ ] **Step 2:** `pytest tests/test_config_reglas.py -q` → FAIL.
- [ ] **Step 3:** Escribir YAML, fixtures, `conftest.py` y `cargar_reglas`.
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(config): reglas.yaml inicial POR DECIDIR y perfil de juguete`. (T03-06 se marca en Task 12.)

### Task 3: Números en formato español (T03-03)

**Files:** Create `src/ia5/afirmaciones.py`, `tests/test_afirmaciones.py`.

**Interfaces:**
- Produces: `extraer_afirmaciones(texto: str, cfg_reglas: dict) -> list[dict]`, ordenada por `inicio`; `fin` exclusivo (`texto[inicio:fin] == afirmacion["texto"]`). Afirmación `numero`: `valores: list[float]`, `decimales_citados: int`, `escala: int` (1, 1000, 1000000), `es_porcentaje: bool`, `palabra_clave: str | None` (clave de `palabras_clave`).
- Produces: `plegar(texto: str, plegar_enie: bool = False) -> str` (minúsculas, sin tildes, espacios colapsados, `ñ`→`n` solo con `plegar_enie`).

Reglas de interpretación: grupo de 3 dígitos tras `.` → miles; tras `,` con 3 dígitos → ambiguo; `,` con 1–2 dígitos → decimal; espacio, U+00A0 o U+202F entre grupos de 3 → miles. `palabra_clave` = palabra de la lista más cercana dentro de `ventana_contexto` tokens, sin cruzar fin de oración; empate → la anterior.

- [ ] **Step 1: Pruebas que fallan** (`-k numero`):
  - `test_numero_miles_y_decimal`: «El máximo es 1.234,5 dólares.» → un `numero` con `valores == [1234.5]`, `inicio == 13`, `fin == 20`, `decimales_citados == 1`, `palabra_clave == "maximo"`.
  - `test_numero_miles_con_espacio`: «Hay 1 234 filas.» → `valores == [1234.0]`, `texto == "1 234"`.
  - `test_numero_espacio_no_separable` (Review Focus 1): mismo texto con `" "` y con `" "` → `valores == [1234.0]`.
  - `test_numero_porcentaje`: «El 31,6 % son nulos.» → `valores == [31.6]`, `es_porcentaje is True`, `texto == "31,6 %"`, `palabra_clave == "nulos"`.
  - `test_numero_millones`: «Suma 2,5 millones.» → `valores == [2500000.0]`, `escala == 1000000`, `decimales_citados == 1`, `texto == "2,5 millones"`.
  - `test_numero_mil`: «Llega a 85 mil.» → `valores == [85000.0]`, `escala == 1000`, `decimales_citados == 0`.
  - `test_numero_ambiguo_punto`: «1.234» → `set(valores) == {1234.0, 1.234}`; `test_numero_ambiguo_coma`: «1,234» → `{1.234, 1234.0}`.
  - `test_numero_decimal_corto_no_ambiguo`: «31.6» → `[31.6]`.
  - `test_ventana_no_cruza_oracion`: «El mínimo es 4.500. Además, 31,6 % del total.» → la afirmación de `31,6 %` tiene `palabra_clave is None`.
  - `test_plegar`: `plegar("  Eléctrico  HÍBRIDO ") == "electrico hibrido"`; `plegar("MUÑOZ") == "muñoz"`; `plegar("MUÑOZ", plegar_enie=True) == "munoz"`.
- [ ] **Step 2:** `pytest tests/test_afirmaciones.py -q -k numero` → FAIL.
- [ ] **Step 3:** Implementar con `re` y `unicodedata`; tokens = `texto.split()` con posiciones.
- [ ] **Step 4:** → PASS. **Step 5:** Commit `feat(afirmaciones): números en formato español`. Marcar T03-03.

### Task 4: Fechas, años y períodos (T03-04)

**Files:** Modify `src/ia5/afirmaciones.py`, `tests/test_afirmaciones.py`.

**Interfaces:** Afirmación `fecha`: `valor_iso: str` (`"2024"` si `anio`, `"2023-01"` si `mes`, `"2023-01-15"` si `dia`), `granularidad: "dia"|"mes"|"anio"`, `rol: "inicio_periodo"|"fin_periodo"|"suelta"`. Un año es fecha si son 4 dígitos sin separador entre 1900 y 2100. Un número reconocido como fecha no aparece como `numero`. Rol: `de/desde/entre X a/hasta/y Y` → inicio y fin.

- [ ] **Step 1: Pruebas que fallan** (`-k fecha`):
  - `test_fecha_periodo_anios`: «Datos de 2017 a 2025.» → dos `fecha`: (`"2017"`, `anio`, `inicio_periodo`) y (`"2025"`, `anio`, `fin_periodo`); ningún `numero`.
  - `test_fecha_desde_hasta`: «desde enero de 2024 hasta noviembre de 2024» → `"2024-01"` inicio y `"2024-11"` fin, `mes`.
  - `test_fecha_mes_anio_suelta`: «en enero de 2023» → `valor_iso == "2023-01"`, `rol == "suelta"`, `texto == "enero de 2023"`.
  - `test_fecha_iso`: «hasta 2024-12-28» → `"2024-12-28"`, `dia`, `fin_periodo`.
  - `test_fecha_dd_mm_aaaa`: «el 03/04/2025» → `"2025-04-03"` (guía §6: DD/MM/AAAA).
  - `test_fecha_posiciones`: para «Datos de 2017 a 2025.» `inicio` de 2017 es 9 y de 2025 es 16.
  - `test_cantidad_con_miles_no_es_fecha`: «tiene 2.025 filas» → un `numero` con `2025.0 in valores`, `palabra_clave == "conteo"`, ninguna `fecha`.
- [ ] **Step 2:** `pytest tests/test_afirmaciones.py -q -k fecha` → FAIL. **Step 3:** Implementar (nombres de meses en español en una constante). **Step 4:** → PASS (y `-k numero` sigue en PASS).
- [ ] **Step 5:** Commit `feat(afirmaciones): fechas y períodos con rol`. Marcar T03-04.

### Task 5: Valores citados, unidades y tipo (T03-05)

**Files:** Modify `src/ia5/afirmaciones.py`, `tests/test_afirmaciones.py`.

**Interfaces:** `valor_citado`: `forma_normalizada = plegar(texto)`. `unidad`: `unidad_canonica`, `factor` (de `unidades_canonicas`, coincidencia más larga primero). `tipo`: `tipo_declarado` (clave de `palabras_tipo`). Enumeración: tras una de `claves_enumeracion` (más larga primero; «tales como» no produce además «como»), hasta fin de oración, separada por `,`, ` y `, ` e `, ` o `, `:`; un elemento se acepta solo si empieza por mayúscula o dígito.

- [ ] **Step 1: Pruebas que fallan** (`-k "valor or unidad or tipo"`):
  - `test_valor_comillas`: «Incluye «HÍBRIDO», “DIESEL”, "GASOLINA" y 'ELECTRICO'.» → `forma_normalizada` = `["hibrido","diesel","gasolina","electrico"]`; `texto` sin comillas; `texto[inicio:fin]` coincide.
  - `test_valor_enumeraciones` parametrizado sobre «como», «por ejemplo», «tales como», «incluye», «valores»: «Toma <clave> GASOLINA, DIESEL y GAS NATURAL.» → `["gasolina","diesel","gas natural"]`, sin duplicados.
  - `test_valor_sin_enumeracion` (Review Focus 2): «Tiene valores nulos.» y «como se observa en la tabla» → ningún `valor_citado`.
  - `test_unidad_miles_de_dolares`: «Precio en miles de dólares.» → una `unidad` con `unidad_canonica == "USD"`, `factor == 1000`, `texto == "miles de dólares"`.
  - `test_unidad_dolares`: «en dólares» → `factor == 1`.
  - `test_tipo_declarado`: «Variable numérica continua» → `tipo_declarado == "numerico"`; «Código de zona» → `"codigo"`.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementar. **Step 4:** `pytest tests/test_afirmaciones.py -q` → PASS completo.
- [ ] **Step 5:** Commit `feat(afirmaciones): valores citados, unidades y tipo`. Marcar T03-05.

### Task 6: Esqueleto de reglas y CIFRAS (T03-07)

**Files:** Create `src/ia5/reglas.py`, `tests/test_reglas.py`.

**Interfaces:**
- Consumes: `extraer_afirmaciones`, `plegar`, `TIPOS_ERROR`.
- Produces: `evaluar_reglas(descripcion: str, perfil: dict, columna: str, unidad: dict | None, cfg_reglas: dict, plegar_enie: bool = False) -> list[dict]`: exactamente 5 resultados en el orden de `TIPOS_ERROR`, cada uno con `tipo, regla_id, activada, evaluable, fragmentos [{texto, inicio, fin}], valor_citado, valor_esperado, explicacion`. Con varias subreglas activadas: `regla_id` de la primera, todos los fragmentos. `valor_esperado` se formatea sin ceros sobrantes (`"82000"`, `"31.6"`).
- Produces: `coincide(citado: list[float], v: float, decimales: int, escala: int, tol_rel: float) -> bool` con `|c − v| ≤ max(0.5·10^(−decimales)·escala, tol_rel·|v|)` para alguna interpretación (lo reutiliza Task 13).
- CIFRAS: `regla_id` ∈ `CIFRAS.max|min|conteo|nulos|media|mediana`. Conteo coincide con `n_filas` o `n_unicos`; nulos con `pct_nulos` si `es_porcentaje`, si no con `n_nulos`. Media o mediana en columna con `es_codigo` no se juzga en CIFRAS (va a TIPO_COLUMNA). Estadístico ausente en el perfil (p. ej. `numerico: null`) → `evaluable: false`.

- [ ] **Step 1: Pruebas que fallan** (`-k cifras`):
  - `test_cifras_activada_85_mil`: `D_ERR`, PRECIO_USD → CIFRAS `activada`, `regla_id == "CIFRAS.max"`, fragmento `texto == "85 mil"` con `D_ERR[inicio:fin] == "85 mil"`, `valor_esperado == "82000"`.
  - `test_cifras_85_mil_redondeo_correcto`: perfil con `max = 84960` → no activada (guía §5).
  - `test_cifras_no_activada`: `D_OK` → `activada is False`, `evaluable is True`.
  - `test_cifras_ambiguo_coincide`: «El máximo es 82.000» → no activada.
  - `test_cifras_nulos_porcentaje`: COLOR_2, «El 31,6 % son nulos.» → no activada; «Solo el 5 % son nulos.» → activada, `regla_id == "CIFRAS.nulos"`.
  - `test_cifras_no_evaluable`: COMBUSTIBLE, «El máximo es 50.» → `evaluable is False`, `activada is False`.
  - `test_cifras_promedio_de_codigo_no_es_cifra`: COD_ZONA, «el promedio de la zona es 4,6» → CIFRAS `activada is False`.
  - `test_cinco_resultados_en_orden`: `[r["tipo"] for r in res] == list(TIPOS_ERROR)`.
- [ ] **Step 2:** `pytest tests/test_reglas.py -q -k cifras` → FAIL. **Step 3:** Implementar; las otras cuatro reglas devuelven provisionalmente `evaluable: false`. **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(reglas): esquema de resultado y regla CIFRAS`. Marcar T03-07.

### Task 7: RANGO_FECHAS (T03-08)

**Files:** Modify `src/ia5/reglas.py`, `tests/test_reglas.py`.

**Interfaces:** Compara con `columna(perfil, columna_temporal_principal)["fecha"]` truncado a la granularidad citada. `RANGO.fuera`: inicio < mín, fin > máx, o suelta fuera. `RANGO.extremo`: extremo citado dentro del intervalo pero distinto del real a esa granularidad (VER-004; ver Dudas). Sin columna temporal o sin `fecha` → `evaluable: false`. Sin fechas citadas → `evaluable: true`, no activada.

- [ ] **Step 1: Pruebas que fallan** (`-k rango`):
  - `test_rango_activada_inicio`: `D_ERR` → RANGO_FECHAS `activada`, `regla_id == "RANGO.fuera"`, fragmentos con textos `["2017", "2025"]`.
  - `test_rango_no_activada`: `D_OK` («Datos de 2024.») → no activada.
  - `test_rango_extremo_distinto`: «desde enero de 2024 hasta noviembre de 2024» → activada, `regla_id == "RANGO.extremo"`, fragmento `"noviembre de 2024"`, `valor_esperado == "2024-12"`.
  - `test_rango_suelta_fuera`: «durante 2023» → activada.
  - `test_rango_no_evaluable`: perfil con `columna_temporal_principal = None` → `evaluable is False`, `activada is False`.
- [ ] **Step 2:** → FAIL. **Step 3:** Implementar. **Step 4:** → PASS. **Step 5:** Commit `feat(reglas): RANGO_FECHAS`. Marcar T03-08.

### Task 8: UNIDADES (T03-09)

**Files:** Modify `src/ia5/reglas.py`, `tests/test_reglas.py`.

**Interfaces:** `unidad` es la salida de `config.unidad_confirmada` (`{unidad, factor}` o `None`). `None` → `evaluable: false`. Activa si alguna afirmación `unidad` difiere en `unidad_canonica` o `factor`. `regla_id`: `UNIDADES.unidad` o `UNIDADES.escala`.

- [ ] **Step 1: Pruebas que fallan** (`-k unidades`): `test_unidades_activada_miles` (`D_ERR`, `unidad_usd` → activada, `regla_id == "UNIDADES.escala"`, fragmento `"miles de dólares"`, `valor_esperado == "USD x1"`); `test_unidades_no_activada` (`D_OK`); `test_unidades_otra_moneda` («en euros» → `UNIDADES.unidad`); `test_unidades_no_confirmada` (`D_ERR`, `unidad=None` → `evaluable is False`, `activada is False`).
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** Commit `feat(reglas): UNIDADES`. Marcar T03-09.

### Task 9: VALOR_INEXISTENTE (T03-10)

**Files:** Modify `src/ia5/reglas.py`, `tests/test_reglas.py`.

**Interfaces:** Compara `plegar(valor, plegar_enie)` con los `valores_unicos` plegados; con `distancia_max > 0` admite distancia de Levenshtein ≤ `distancia_max` (función local, sin dependencia). Lista incompleta o `null` y hay valores citados → `evaluable: false`. `regla_id == "VALOR.ausente"`.

- [ ] **Step 1: Pruebas que fallan** (`-k valor`): `test_valor_activada` (COMBUSTIBLE, «Toma valores como GASOLINA, DIESEL y GAS NATURAL.» → activada, un fragmento `"GAS NATURAL"`); `test_valor_tildes_no_activa` («como Eléctrico e Híbrido» → no activada); `test_valor_enie_perdida` (perfil con valor `"MUNOZ"`, cita «como MUÑOZ», `plegar_enie=True` → no activada; `False` → activada); `test_valor_no_evaluable` (COLOR_2, «como ROJO» → `evaluable is False`).
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** Commit `feat(reglas): VALOR_INEXISTENTE`. Marcar T03-10.

### Task 10: TIPO_COLUMNA y trampa 4 (T03-11)

**Files:** Modify `src/ia5/reglas.py`, `tests/test_reglas.py`.

**Interfaces:** `COMPATIBILIDAD: dict[str, set[str]]` con la matriz del diseño; `categorico` también es compatible con `numerico_discreto` si `n_unicos ≤ max_unicos_discreto_categorico`. Con `es_codigo: true` solo `codigo` y `categorico`. `TIPO.declarado` o `TIPO.media_codigo` (palabra clave `media` o `desviacion` en columna código). Columna sin `tipo_logico` válido o sin `es_codigo` → `evaluable: false`.

- [ ] **Step 1: Pruebas que fallan** (`-k tipo`): `test_tipo_trampa4` (COD_ZONA, «Variable numérica continua; el promedio de la zona es 4,6.» → activada, `regla_id == "TIPO.declarado"`, fragmentos incluyen `"numérica"`); `test_tipo_media_de_codigo` (COD_ZONA, «El promedio es 4,6.» → `TIPO.media_codigo`); `test_tipo_codigo_compatible` («Código de zona del 1 al 9» → no activada); `test_tipo_categorica_ok` (COMBUSTIBLE «categórica» → no activada); `test_tipo_fecha_en_categoria` (COMBUSTIBLE «es una fecha» → activada); `test_tipo_no_evaluable` (columna con `es_codigo: None` → `evaluable is False`).
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** Commit `feat(reglas): TIPO_COLUMNA con matriz y trampa 4`. Marcar T03-11.

### Task 11: Veredicto y comando `rules` (T03-12)

**Files:** Modify `src/ia5/reglas.py`, `src/ia5/cli.py` (sustituir el stub de `rules`). Create `tests/test_reglas_cli.py`.

**Interfaces:**
- Produces: `veredicto(resultados: list[dict]) -> str` (`"con_error"` si alguna `activada`, si no `"sin_error"`).
- Produces: `ejecutar_rules(ruta_salida: Path = Path("data/features/reglas.jsonl")) -> int`: descripciones con `estado == "ok"` (`leer_descripciones`), perfil con `cargar_perfil(familia_id, archivo_id)`, unidad con `unidad_confirmada(cargar_units(), familia_id, columna)`, `plegar_enie = True` solo si `data/profiles/<familia>/diagnostico.json` tiene H5 `confirmada`. Escribe líneas `{id_descripcion, resultados, veredicto}` ordenadas por `id_descripcion`, en archivo temporal + `os.replace`. Perfil ausente → código 1 y mensaje con la ruta esperada, sin escribir salida.

- [ ] **Step 1: Pruebas que fallan:** `test_veredicto` (`D_ERR` → `"con_error"`, `D_OK` → `"sin_error"`); `test_rules_escribe_jsonl` (con `corpus_tmp`, `main(["rules"]) == 0`, 10 líneas, claves exactas, orden por id); `test_rules_determinista` (dos ejecuciones, bytes iguales); `test_rules_no_lee_ni_escribe_anotaciones` (crea `data/annotations/anotaciones_finales.csv` con basura y espía `builtins.open`: ninguna ruta abierta contiene `data/annotations`; resultado idéntico al de sin archivo); `test_rules_perfil_ausente` (borra un perfil → código 1, mensaje contiene `data/profiles/FIXTURE_ventas/FIXTURE_2024.json`, salida no creada).
- [ ] **Step 2:** `pytest tests/test_reglas_cli.py -q` → FAIL. **Step 3:** Implementar. **Step 4:** → PASS.
- [ ] **Step 5:** Commit `feat(cli): rules con veredicto y reglas.jsonl`. Marcar T03-12.

### Task 12: `rules --calibrar` (T03-06)

**Files:** Modify `src/ia5/reglas.py`, `src/ia5/cli.py`. Create `tests/test_calibracion.py`.

**Interfaces:**
- Produces: `calibrar_tolerancia(casos: list[dict], etiquetas: dict[str, int], cfg_reglas: dict) -> dict` → `{tolerancia_relativa, f1, rejilla}`. `casos` son `{id_descripcion, descripcion, perfil, columna, unidad, familia_id}` ya filtrados; elige el valor de `rejilla_tolerancia_relativa` con mayor F1 de `con_error` del veredicto frente a `etiquetas` (empate → el menor). Es la única función que recibe etiquetas y no las escribe.
- Produces: `ejecutar_calibrar() -> int`: lee `configs/split.yaml` con `cargar_yaml`; falta o `congelado is not True` → código 1, mensaje `"configs/split.yaml no está congelado"`. Filtra descripciones a `familias_train`; lee `etiqueta_final` de `anotaciones_finales.csv` solo para esos ids (sin etiqueta → se omite y se informa). Escribe `calibrado: {fecha, familias_train, valores}` en `configs/reglas.yaml` sin tocar el resto. `evaluar_reglas` y `calcular_rasgos` siguen sin leer anotaciones.

- [ ] **Step 1: Pruebas que fallan:** `test_calibrar_sin_split_aborta` (sin archivo → 1, `reglas.yaml` sin cambios); `test_calibrar_split_no_congelado_aborta` (`congelado: false` → 1, mensaje exacto); `test_calibrar_solo_familias_train` (split congelado con `familias_train: [FIXTURE_matriculas]`, `familias_test: [FIXTURE_ventas]`; espía `ia5.reglas.evaluar_reglas`; el conjunto de `perfil["familia_id"]` vistos es `{"FIXTURE_matriculas"}`; `calibrado.familias_train == ["FIXTURE_matriculas"]`); `test_calibrar_elige_mejor_f1` (PRECIO_USD: «El máximo es 83.230» etiquetado `sin_error` y «El máximo es 90.200» etiquetado `con_error` → elige `0.02`, `f1 == 1.0`; empate con `0.05` se resuelve al menor).
- [ ] **Step 2–4:** `pytest tests/test_calibracion.py -q` FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat(reglas): calibración solo con familias de entrenamiento`. Marcar T03-06.

### Task 13: Features `x_*` (T03-13)

**Files:** Create `src/ia5/rasgos.py`, `tests/test_rasgos.py`.

**Interfaces:**
- Consumes: `extraer_afirmaciones`, `evaluar_reglas`, `coincide`, `TIPOS_LOGICOS`.
- Produces: `COLUMNAS_X: tuple[str, ...]` en el orden de la tabla del diseño, con `x_tipo_columna_<tipo>` en el orden de `TIPOS_LOGICOS`; `COLUMNAS_META = ("id_descripcion","familia_id","columna_id","modelo_alias","datos_origen","sintetico")`; `calcular_rasgos(descripcion: str, perfil: dict, columna: str, unidad: dict | None, cfg_reglas: dict) -> dict[str, float]` (solo claves de `COLUMNAS_X`).
- Respaldo de una cifra en una columna: `coincide` contra `min, max, media, mediana, desv`, cuantiles, `n_filas`, `n_unicos`, `n_nulos`, `pct_nulos`. Respaldo en otra columna solo si la cifra tiene ≥ `min_cifras_significativas`.
- `x_desv_rel_rango`: máximo, sobre extremos citados, de `|citado − real| / max(|max_real − min_real|, 1e-9)` con la interpretación más cercana; 0 sin extremos. Comentario en código y en `reglas.yaml`: `# x_desv_rel_rango: definición del diseño, POR CONFIRMAR (humano, T03-13)`.

- [ ] **Step 0 [HUMANO, bloqueante para cerrar T03-13]:** una persona confirma o cambia la definición de `x_desv_rel_rango`. El agente implementa la del diseño y deja el marcador; no marca T03-13 hasta la confirmación.
- [ ] **Step 1: Pruebas que fallan:** `test_rasgos_d_err` con `D_ERR`, PRECIO_USD, `unidad_usd`: `x_n_cifras == 3`, `x_n_cifras_sin_respaldo == 1`, `x_frac_cifras_sin_respaldo == approx(1/3)`, `x_n_cifras_otra_columna == 1` (31,6 de COLOR_2), `x_frac_cifras_otra_columna == approx(1/3)`, `x_hay_extremos_citados == 1`, `x_desv_rel_rango == approx(3000/77500)`, `x_n_fechas_citadas == 2`, `x_n_fechas_fuera_rango == 2`, `x_n_valores_citados == 0`, `x_n_valores_inexistentes == 0`, `x_valor_no_verificable == 0`, `x_unidad_evaluable == 1`, `x_desajuste_unidad == 1`, `x_desajuste_tipo == 0`, `x_es_codigo == 0`, `x_tipo_columna_numerico_continuo == 1` y las otras cinco 0, `x_longitud_palabras == 24` (`len(texto.split())`), `x_pct_nulos == 0.0`, `x_cardinalidad == 950`, `x_cardinalidad_rel == 0.95`. `test_rasgos_valor_no_verificable` (COLOR_2, «como ROJO» → `x_valor_no_verificable == 1`, `x_n_valores_citados == 1`). `test_rasgos_codigo` (COD_ZONA → `x_es_codigo == 1`). `test_columnas_orden` (`list(calcular_rasgos(...)) == list(COLUMNAS_X)`, longitud 26). `test_rasgos_deterministas` (dos llamadas, dicts iguales).
- [ ] **Step 2–4:** `pytest tests/test_rasgos.py -q` FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat(rasgos): features x_* contra el perfil de verdad`. Marcar T03-13 solo tras Step 0.

### Task 14: Comando `features` (T03-14)

**Files:** Modify `src/ia5/rasgos.py`, `src/ia5/cli.py`, `tests/test_rasgos.py`.

**Interfaces:** `ejecutar_features(ruta_salida: Path = Path("data/features/features.csv")) -> int`: una fila por descripción `estado == "ok"`, columnas `COLUMNAS_META + COLUMNAS_X`, `columna_id = f"{familia_id}:{columna}"`, `sintetico = 0`, `datos_origen` del registro; orden por `id_descripcion`; floats con 6 decimales; temporal + `os.replace`.

- [ ] **Step 1: Pruebas que fallan** (`-k "sin_modelo or columnas"`): `test_features_csv_columnas` (`main(["features"]) == 0`, cabecera exacta, 10 filas, `datos_origen == "fixture"`); `test_x_sin_modelo_condicion_fecha` (ningún nombre de `COLUMNAS_X` contiene `modelo`, `condicion`, `alias`, `proveedor`, `temperatura`, `fecha_utc`); `test_x_sin_modelo_invariante` (dos registros iguales salvo `modelo_alias`, `modelo_id`, `condicion`, `fecha_utc` → mismas columnas `x_*`); `test_features_determinista` (bytes iguales en dos ejecuciones).
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** Commit `feat(cli): features con prueba de ausencia de modelo`. Marcar T03-14.

### Task 15: `annotation-sheet` (T03-15)

**Files:** Create `src/ia5/anotacion.py`, `tests/test_anotacion.py`. Modify `src/ia5/cli.py`, `tests/test_catalogo.py`.

**Interfaces:**
- Produces: `COLUMNAS_HOJA` (orden del diseño: `id_item, familia_id, columna, descripcion, perfil_verdad, *COLUMNAS_ERR, otro_error, fragmento_error, etiqueta, no_verificable, duda, notas, anotador, fecha_anotacion`); `COLUMNAS_CLAVE = ("id_item","id_descripcion","modelo_alias","condicion","piloto")`.
- Produces: `resumen_perfil_verdad(perfil: dict, columna: str) -> str`: tipo lógico, `es_codigo`, unidad, `n_filas`, nulos (n y %), `n_unicos`, mín/máx/media/mediana si hay, hasta 20 valores únicos y si la lista está completa, y `"Columna temporal principal <col>: <min> a <max>"`.
- Produces: `armar_clave(descripciones: list[dict], semilla: int = SEMILLA) -> pandas.DataFrame` (registros `estado == "ok"` con `analisis` o `piloto`; baraja con `rng(semilla).permutation`; `id_item = f"item_{k:04d}"` por posición barajada).
- Produces: `seleccionar_doble(clave: pandas.DataFrame, descripciones: list[dict], proporcion: float = 0.2, semilla: int = SEMILLA) -> list[str]`: `ceil(proporcion·n)` ítems con `analisis: true`, ronda sobre grupos `(familia_id, modelo_alias)` barajados con la semilla.
- Produces: `armar_hoja(clave, descripciones, perfiles: dict[tuple[str,str], dict], ids: list[str]) -> pandas.DataFrame` (columnas fijas llenas, columnas del anotador vacías).
- CLI: `annotation-sheet --anotador ID [--piloto | --doble]`. Crea `clave_anotacion.csv` y `doble.json` (`{semilla, fecha_utc, id_items}`) solo si no existen; si existen, los reutiliza. Hoja: piloto → `piloto: true`; doble → ids de `doble.json`; por defecto → `analisis: true`. Si `hojas/<ID>.csv` existe → código 1 sin tocarla.

- [ ] **Step 1: Pruebas que fallan** (`-k hoja`):
  - `test_hoja_columnas_permitidas`: `list(hoja.columns) == list(COLUMNAS_HOJA)` y `set(hoja.columns) & {"modelo_alias","modelo_id","condicion","veredicto","resultados"} == set()` y ninguna empieza por `x_`.
  - `test_hoja_barajado_reproducible`: dos `armar_clave` → `id_descripcion` en el mismo orden; distinto del orden de entrada.
  - `test_hoja_doble_20`: 10 ítems de análisis → `len == 2`, de familias distintas; misma lista con la semilla 42 en dos llamadas.
  - `test_hoja_resumen_perfil`: `resumen_perfil_verdad(perfil, "PRECIO_USD")` contiene `"82000"`, `"4500"`, `"USD"` y `"Columna temporal principal FECHA_REGISTRO: 2024-01-03 a 2024-12-28"`; no contiene el campo `prompt` del registro.
  - `test_hoja_clave_aparte`: tras `main(["annotation-sheet","--anotador","A"])`, la clave tiene `COLUMNAS_CLAVE` y 10 filas; la hoja no contiene ningún `id_descripcion`.
  - `test_hoja_no_sobrescribe` (Review Focus 4): segunda ejecución con `--anotador A` → código 1, bytes de hoja y clave iguales; `--anotador B --doble` reutiliza la clave (bytes iguales) y escribe 2 filas.
  - En `tests/test_catalogo.py`: `test_columnas_err_en_hoja` (`[c for c in COLUMNAS_HOJA if c.startswith("err_")] == list(COLUMNAS_ERR)`).
- [ ] **Step 2–4:** `pytest tests/test_anotacion.py -q -k hoja` FAIL → implementar → PASS.
- [ ] **Step 5:** Commit `feat(anotacion): hoja ciega, clave y selección doble`. Marcar T03-15.

### Task 16: Validación, kappa y guardado atómico (parte de T03-17)

**Files:** Modify `src/ia5/anotacion.py`, `tests/test_anotacion.py`.

**Interfaces:**
- Produces: `kappa_cohen(a: list[int], b: list[int]) -> float | None` (`None` si vacías o `p_e == 1`; `ValueError` si longitudes distintas).
- Produces: `validar_fila(fila: dict) -> list[str]` (fila completa: binarios en `{"0","1"}`, `etiqueta` en `{con_error, sin_error}`, coherencia `etiqueta == con_error ⇔ algún err_* u otro_error == 1`, `fecha_anotacion` ISO, `anotador` no vacío). Mensajes con el nombre de la columna.
- Produces: `leer_hoja(ruta: Path) -> pandas.DataFrame` (`encoding="utf-8-sig"`, todo `str`, `keep_default_na=False`; separador `,` o `;` detectado en la cabecera; si la cabecera no es `COLUMNAS_HOJA` → `ValueError` con la ruta).
- Produces: `guardar_fila_atomica(ruta_hoja: Path, fila: dict) -> None` (valida; reemplaza la fila con el mismo `id_item`; temporal + `os.replace`; errores → `ValueError` sin tocar el archivo).

- [ ] **Step 1: Pruebas que fallan** (`-k "kappa or validacion"`):
  - `test_kappa_acuerdo_total`: `kappa_cohen([1,1,0,0],[1,1,0,0]) == 1.0`.
  - `test_kappa_azar`: `kappa_cohen([1,0,1,0],[1,1,0,0]) == 0.0`.
  - `test_kappa_conocido`: `a=[1,1,1,0,0,0,0,0,0,0]`, `b=[1,1,0,0,0,0,0,0,0,1]` → `approx(0.22/0.42)`.
  - `test_kappa_indefinido`: `kappa_cohen([0,0,0],[0,0,0]) is None` y `kappa_cohen([],[]) is None`.
  - `test_validacion_incoherente`: `etiqueta="sin_error"` con `err_CIFRAS="1"` → un error que menciona `etiqueta`.
  - `test_validacion_valor_fuera_de_dominio`: `err_UNIDADES="2"` → error que menciona `err_UNIDADES`.
  - `test_validacion_hoja_excel` (Review Focus 3): la misma hoja escrita con BOM y `;` → `leer_hoja` devuelve las mismas filas que la versión `,` sin BOM.
  - `test_guardar_fila_atomica`: actualiza solo su fila; con fila inválida → `ValueError` y bytes iguales.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** Commit `feat(anotacion): validación, kappa y guardado atómico`.

### Task 17: `merge-annotations` (T03-17)

**Files:** Modify `src/ia5/anotacion.py`, `src/ia5/cli.py`, `tests/test_anotacion.py`.

**Interfaces:**
- Produces: `fusionar(hojas: list[pandas.DataFrame], clave: pandas.DataFrame, descripciones: list[dict], desacuerdos_previos: pandas.DataFrame | None) -> tuple[pandas.DataFrame, pandas.DataFrame, dict]` → (finales, desacuerdos, reporte). Fila pendiente = `etiqueta` vacía y todos los binarios vacíos; no se valida ni recibe etiqueta. Errores de validación, `id_item` desconocido o columna fija distinta de la clave/descripciones → `ValueError` con fila (número) y columna, o `id_item` si es incoherencia.
- Ítem con 1 anotación → `fuente_etiqueta = "unico"`. 2 anotaciones iguales en `etiqueta`, `err_*` y `otro_error` → `"acuerdo"`. Distintas → fila en `desacuerdos.csv` y etiqueta final vacía salvo resolución.
- `desacuerdos.csv`: `id_item, id_descripcion, anotador_a, anotador_b`, cada campo comparado como `<campo>_a`/`<campo>_b`, y las columnas que llena una persona: `res_etiqueta`, `res_err_*` (5), `res_otro_error`, `resolucion` (quién y cómo), `notas_resolucion`. Si `res_etiqueta` está lleno y es coherente → `fuente_etiqueta = "resolucion"`. Las columnas `res_*`, `resolucion` y `notas_resolucion` previas se conservan por `id_item`.
- `anotaciones_finales.csv`: `id_descripcion, *COLUMNAS_ERR, otro_error, etiqueta_final, n_anotadores, doble, fuente_etiqueta, fragmento_error_final, notas_resolucion`.
- `reporte_acuerdo.json`: `n_doble, acuerdo_observado, kappa_etiqueta, kappa_por_tipo {tipo: valor}, matriz_2x2 [[a,b],[c,d]], n_pendientes, n_sin_etiqueta_final, fecha_utc`; `None` → `"indefinido"`.
- Produces: `resumen_piloto(hojas, clave) -> dict` → `{n_items, n_pendientes, tasa_con_error, por_modelo: {alias: {n, tasa_con_error}}}` sobre ítems `piloto` anotados.
- Produces: `faltantes_etiqueta(ids_analisis: list[str], finales: pandas.DataFrame) -> list[str]` (lo usan `train`/`evaluate` del spec 04 para VER-018).
- CLI: `merge-annotations [--piloto]` lee `data/annotations/hojas/*.csv` con `leer_hoja`. Normal: escribe los tres archivos, imprime kappa, acuerdo y pendientes. `--piloto`: imprime y escribe `data/annotations/resumen_piloto.json`. Error de validación → código 1 sin escribir nada.

- [ ] **Step 1: Pruebas que fallan** (`-k "merge or kappa or validacion"`):
  - `test_merge_acuerdo_y_unico`: hojas A (10 ítems) y B (los 2 de `doble.json`, iguales a A) → 10 finales, 2 con `fuente_etiqueta == "acuerdo"`, `doble == 1`, `n_anotadores == 2`; `reporte["kappa_etiqueta"]` según datos.
  - `test_merge_desacuerdo_sin_resolucion`: B difiere en un ítem → `desacuerdos.csv` 1 fila; su `etiqueta_final` vacía; `n_sin_etiqueta_final == 1`.
  - `test_merge_conserva_resolucion` (Review Focus 5): escribir `res_etiqueta="con_error"`, `res_err_CIFRAS="1"`, demás `res_*` en 0, `resolucion="consenso A y B"`; volver a ejecutar → la resolución sigue en el CSV y el ítem tiene `fuente_etiqueta == "resolucion"`.
  - `test_merge_pendiente_sin_etiqueta` (VER-017): una fila de A sin anotar → `etiqueta_final == ""`, `n_pendientes == 1`; ningún valor inventado.
  - `test_merge_kappa_indefinido_json`: todos `sin_error` en el doble → JSON contiene `"kappa_etiqueta": "indefinido"`.
  - `test_merge_id_desconocido_aborta`: `id_item="item_9999"` → código 1, mensaje con fila y `id_item`, sin archivos de salida.
  - `test_merge_columna_fija_modificada`: `descripcion` editada → código 1.
  - `test_merge_piloto`: `main(["merge-annotations","--piloto"]) == 0`; `resumen_piloto.json` con `tasa_con_error` global, `por_modelo` con `m1` y `m2`, y `n_pendientes`.
  - `test_faltantes_etiqueta`: devuelve los `id_descripcion` sin `etiqueta_final`.
- [ ] **Step 2–4:** FAIL → implementar → `pytest tests/test_anotacion.py -q` PASS.
- [ ] **Step 5:** Commit `feat(anotacion): merge-annotations con kappa, desacuerdos y resumen del piloto`. Marcar T03-17.

### Task 18: Fusión final (T03-22) — solo con hojas humanas reales

**Precondición:** existen `data/annotations/hojas/*.csv` llenadas por personas (T03-19, T03-20) y `desacuerdos.csv` revisado (T03-21). Sin ellas, el agente no ejecuta esta tarea ni crea archivos.

- [ ] **Step 1:** `.venv/Scripts/python -m ia5 merge-annotations` → código 0. Si es 1, informar fila y columna a la persona; no corregir la hoja.
- [ ] **Step 2:** Leer `reporte_acuerdo.json` y comunicar a la persona, sin interpretar ni redondear: `kappa_etiqueta`, `kappa_por_tipo`, `acuerdo_observado`, `n_pendientes`, `n_sin_etiqueta_final`.
- [ ] **Step 3:** Commit `data(anotacion): fusión final de anotaciones` (solo los archivos que produjo el comando). Marcar T03-22.

---

## Tareas humanas (no las ejecuta un agente)

| Tarea | Qué hace la persona | Cómo se verifica |
|---|---|---|
| T03-02 | Lee y ajusta `docs/guia_anotacion.md`; registra la versión en su tabla | Lectura conjunta del grupo |
| Confirmación en T03-13 | Confirma o cambia la definición de `x_desv_rel_rango` | Quita el marcador `POR CONFIRMAR` de `reglas.yaml` y del código |
| T03-16 | Anota las 60 descripciones del piloto (`annotation-sheet --anotador <id> --piloto`); quien arma la hoja no anota | `python -m ia5 merge-annotations --piloto` |
| T03-18 | Revisa catálogo y guía con el piloto (otro_error, frontera RANGO/CIFRAS, redondeo, ampliación de CIFRAS a mínimo, media y mediana); fija los valores `POR DECIDIR` de `configs/reglas.yaml`; congela la guía | Versión registrada en la tabla de cambios |
| T03-19 | Anota todas las descripciones con `analisis: true` sin abrir la clave; registra la limitación de estilo | `python -m ia5 merge-annotations` |
| T03-20 | Segundo anotador sobre `doble.json` (`--doble`) | `python -m ia5 merge-annotations` |
| T03-21 | Resuelve desacuerdos en `desacuerdos.csv` (`res_*`, `resolucion`) y decide quién desempata | `python -m ia5 merge-annotations` |

## Dudas y contradicciones para la persona

1. VER-004 pide activar RANGO_FECHAS si un extremo difiere del real a la granularidad citada. El diseño solo activa si queda fuera del intervalo. El plan sigue VER-004 (`RANGO.extremo`). Si el grupo prefiere el diseño, Task 7 elimina esa subregla.
2. «Reglas no leen anotaciones» frente a la calibración de tolerancias, que necesita etiquetas. El plan aísla la lectura en `ejecutar_calibrar` (solo familias de train) y la evaluación nunca lee etiquetas. Hay que confirmarlo.
3. `desacuerdos.csv`: el diseño solo dice «resolucion». El plan añade `res_*` para registrar la etiqueta y los tipos resueltos.
4. Nuevas claves de `reglas.yaml` que el diseño no lista: `max_unicos_discreto_categorico`, `claves_enumeracion`, `rejilla_tolerancia_relativa`. Nuevo archivo: `resumen_piloto.json` (VER-016 no fija la ruta).
5. La guía limita CIFRAS a máximo, conteo y nulos (ampliación pendiente en T03-18). VER-008 incluye mínimo, media y mediana. El plan implementa VER-008.
6. `rules` aborta si falta un perfil. El diseño dice «la regla no se evalúa; error claro». Hay que confirmar si basta con abortar.
7. El directorio no es un repositorio git: los pasos de commit requieren `git init` previo.
