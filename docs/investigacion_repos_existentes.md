# Investigación de repositorios y herramientas existentes (IA5)

> **Borrador de investigación generado por IA; cada enlace debe verificarlo una persona.**

Fecha de consulta: 2026-12-04. Método: cada URL listada fue abierta con WebFetch (página del repo, API pública de GitHub para licencia y `pushed_at`, o JSON de PyPI). "Última actividad" = `pushed_at` de GitHub salvo que se indique otra cosa. No se instaló ni se ejecutó nada: la compatibilidad real con Python 3.12 y scikit-learn 1.6.1 está **sin probar** y solo se infiere de los metadatos de PyPI. No se incluye bibliografía formateada; las referencias académicas las verifica el grupo.

Restricciones usadas para recomendar: Python 3.12, scikit-learn 1.6.1, sin dependencias pesadas, sin LLM como verificador.

---

## Resumen ejecutivo

| # | Recomendación | Acción |
|---|---|---|
| 1 | Perfil propio con pandas (no adoptar ydata-profiling, GX ni frictionless) | Descartar como dependencia; citar |
| 2 | Extracción de cifras y fechas con regex propia para formato es-EC (`1.234,56`, `12/03/2024`) + `dateparser` solo para fechas en texto ("5 de marzo de 2023") | Reutilizar `dateparser` (opcional) |
| 3 | `hardfacts` como referencia de diseño (comprobación determinista de números/fechas contra fuente); TabFact, RAGTruth y AutoDDG como trabajo relacionado | Solo citar / inspirarse |

---

## 0. Generador base: AutoDDG

- **Nombre:** AutoDDG
- **URL:** https://github.com/VIDA-NYU/AutoDDG
- **Licencia:** Apache-2.0 (README y API de GitHub).
- **Última actividad:** `pushed_at` 2026-11-27. 24 estrellas. Sin releases listadas. Descripción del repo: "[SIGMOD '26] Automated Dataset Description Generation using Large Language Models".
- **Qué hace:** genera descripciones de datasets combinando un resumen del contenido (perfil) con un LLM. Modos: API OpenAI o LLM local con `transformers`.
- **Dependencias (de `pyproject.toml`, abierto en raw.githubusercontent.com/VIDA-NYU/AutoDDG/main/pyproject.toml):** `requires-python >=3.10`; `datamart_profiler==0.11`, `fastembed==0.5.1`, `nltk==3.9.1`, `numpy>=1.26`, `openai==1.61.0`, `pandas>=2.2.3`, `rank-bm25==0.2.2`, **`scikit-learn==1.6.1`**, `beartype`, `pyyaml==6.0.2`. Extra `local-llm`: `transformers`, `torch`.
- **Observación útil:** AutoDDG fija exactamente `scikit-learn==1.6.1`, la misma versión del proyecto, así que no hay conflicto con el clasificador. Usa `datamart_profiler` como perfilador, es decir, el "perfil" que el LLM describe puede venir de ese paquete. Conviene decidir si el verificador contrasta contra ese perfil o contra el perfil propio en pandas (ver sección 3).
- **Sobre exactitud (arXiv abs 2502.01050, abierto):** el resumen habla de descripciones "accurate" y de evaluación con referencia, sin referencia y validación humana, pero **no menciona** alucinaciones ni errores de cobertura temporal. Esto refuerza que el verificador de IA5 cubre un hueco que el artículo no aborda explícitamente. (Una afirmación de que los autores advierten sobre el periodo de cobertura incorrecto vino de un resumen de búsqueda y no se pudo confirmar en la página abierta; no usarla sin comprobarla.)
- **Recomendación:** **Reutilizar como generador** (ya decidido). Citar el artículo como trabajo relacionado.

---

## 1. Detección de alucinaciones / verificación de hechos sobre tablas o data-to-text

### 1.1 hardfacts (el más cercano en espíritu)
- **URL:** https://github.com/seekerPrice/hardfacts
- **Licencia:** MIT.
- **Última actividad:** `pushed_at` 2026-09-27 (creado 2026-09-26). 1 estrella, 0 forks, 50 commits, sin releases; "Not on PyPI or npm yet".
- **Qué cubre:** comprobaciones deterministas (sin llamadas a modelos) de números, dinero, porcentajes, fechas, horas, temperaturas, IDs en texto de LLM contra fuentes. API `check(output, sources, kinds=...)` con `unsupported` y evidencia por afirmación. Python >=3.10, sin dependencias.
- **Límites:** idiomas documentados: inglés, malayo y chino; **no menciona español**. Las unidades pegadas al número ("30minutes") no se leen. Las cifras de rendimiento son del propio autor, sin verificación independiente. Proyecto de una sola persona y muy joven.
- **Cobertura IA5:** idea de "extraer cifras/fechas del texto y comprobarlas contra la fuente" (errores de cifras y rango de fechas).
- **Recomendación:** **solo citar / usar como referencia de diseño.** No depender de él (inmaduro, sin español, sin PyPI). La lógica equivalente son pocas líneas propias.

### 1.2 TabFact
- **URL:** https://github.com/wenhuchen/Table-Fact-Checking (abierto vía https://api.github.com/repos/wenhuchen/Table-Fact-Checking; la página de búsqueda lo describe como datos y código del artículo de ICLR 2020).
- **Licencia:** MIT.
- **Última actividad:** `pushed_at` 2023-09-19. 417 estrellas.
- **Qué cubre:** benchmark de verificación de enunciados sobre tablas de Wikipedia (ENTAILED / REFUTED). Inglés, tablas de Wikipedia, no perfiles estadísticos ni columnas de dataset.
- **Recomendación:** **solo citar como trabajo relacionado.** Sus modelos (Table-BERT, etc.) son pesados y en inglés; no sirven para el verificador. Útil para justificar la formulación "afirmación vs. tabla".

### 1.3 FEVEROUS
- **URL:** https://github.com/Raldir/FEVEROUS (abierto vía API de GitHub).
- **Licencia:** Apache-2.0. **Última actividad:** `pushed_at` 2024-07-01. 77 estrellas.
- **Qué cubre:** extracción y verificación de hechos sobre información estructurada y no estructurada (NeurIPS 2021 según la descripción del repo).
- **Recomendación:** **solo citar.** Inglés, basado en Wikipedia, pipeline de recuperación de evidencia innecesario aquí.

### 1.4 RAGTruth (benchmark de alucinaciones con tarea data-to-text)
- **URL:** https://github.com/ParticleMedia/RAGTruth
- **Licencia:** MIT. **Última actividad:** `pushed_at` 2024-12-02 (README: código de entrenamiento y evaluación publicado en 2024/06). 295 estrellas.
- **Qué cubre:** tarea "Data2txt": descripción de negocios Yelp a partir de JSON; 1033 instancias, 6198 respuestas, 4254 con alucinaciones, 9290 spans alucinados. Anotaciones por span con `label_type`, `due_to_null`, `implicit_true`.
- **Límites:** inglés, dominio Yelp, no estadístico.
- **Recomendación:** **solo citar** como trabajo relacionado y como ejemplo de formato de anotación a nivel de span y de taxonomía de errores. No sirve como datos de entrenamiento para español/SRI.

### 1.5 ToTTo
- **URL:** https://github.com/google-research-datasets/ToTTo (abierto vía API de GitHub).
- **Licencia:** el campo `license` de la API vino `null` (sin licencia declarada en metadatos; revisar el repo a mano). **Última actividad:** `pushed_at` 2026-12-01. 472 estrellas.
- **Qué cubre:** dataset table-to-text inglés con más de 120.000 ejemplos de entrenamiento.
- **Recomendación:** **solo citar** (si se necesita). No reutilizable.

### 1.6 LLM-Hallucination-Detector (Go), TaDA 2025 y otros: no verificados
- Aparecieron en una búsqueda: un detector en Go (ATLURI0001/LLM-Hallucination-Detector) y un artículo de taller VLDB 2025 (TaDA) sobre table-to-text con métricas numéricas/temporales. **El PDF de TaDA se descargó pero el texto no fue legible con las herramientas disponibles, y el repo en Go no se abrió.** No se incluyen detalles; verificarlos a mano. El enfoque del artículo (juicio LLM + métricas objetivas de exactitud numérica y temporal) parece cercano a IA5, así que merece lectura manual.

---

## 2. Extracción de números y fechas en español

Contexto: las descripciones de LLM suelen traer cifras en dígitos con formato es (`1.234.567,89`, `12,5 %`) y fechas ("del 1 de enero de 2020 al 31 de diciembre de 2023", "2018-2022"). Palabras-número ("tres millones") son menos frecuentes. Una regex propia cubre la mayoría; las bibliotecas aportan fechas textuales y números en palabras.

### 2.1 dateparser
- **URL:** https://github.com/scrapinghub/dateparser
- **Licencia:** BSD-3-Clause. **Última actividad:** `pushed_at` 2026-12-04; PyPI 1.5.1, `requires_python >=3.10`; changelog del README indica 1.5.1 (2026-11-17). 2868 estrellas.
- **Dependencias (PyPI):** `python-dateutil`, `pytz`, `regex`, `tzlocal` (ligeras). Extras opcionales no necesarios.
- **Qué cubre:** `parse('Martes 21 de Octubre de 2014')` funciona (ejemplo del README). `search_dates` extrae fechas de texto libre; el ejemplo del README es en francés, el uso con `languages=['es']` es lo esperable pero **no se ejecutó**.
- **Cautelas (del propio README):** la búsqueda en textos largos tiene soporte limitado, la detección automática de idioma es poco fiable (pasar `languages=['es']`), y hay que fijar `DATE_ORDER` (`DMY`) explícitamente. Puede dar falsos positivos.
- **Cobertura IA5:** error de rango de fechas (normalizar mínima/máxima mencionadas y compararlas con min/max de la columna).
- **Recomendación:** **reutilizar, de forma opcional**, solo para fechas escritas en texto; probar primero con 20-30 frases reales. Rangos de años ("2018-2022", "entre 2015 y 2020") son más fáciles con regex propia.

### 2.2 text2num (allo-media)
- **URL:** https://github.com/allo-media/text2num
- **Licencia:** MIT (API de GitHub; PyPI no la declara en metadatos). **Última actividad:** `pushed_at` 2026-08-21; PyPI 3.1.0, `requires_python >=3.8`. 120 estrellas.
- **Qué cubre:** convierte números escritos con palabras a cifras en 8 idiomas, incluido español (`alpha2digit(text, "es")`: "ciento veinticinco coma cuarenta" -> "125,40"). Ordinales en español solo con `threshold=0`. Versión 3.x implementada en Rust con wheels precompilados (no hace falta Rust para instalar; el README menciona wheels para Linux, Windows y macOS 11, esto último solo desde Python 3.11).
- **Límites:** no documenta cifras ya en dígitos con separador de miles; no extrae unidades.
- **Cobertura IA5:** cifras escritas con palabras ("tres millones de registros").
- **Recomendación:** **reutilizar solo si** las descripciones reales de AutoDDG contienen cifras en palabras con frecuencia; si no, descartar. Es una rueda binaria (Rust), pero ligera.

### 2.3 quantulum3
- **URL:** https://github.com/nielstron/quantulum3
- **Licencia:** MIT. **Última actividad:** `pushed_at` 2026-12-04. 151 estrellas. Requiere Python 3.11+.
- **Qué cubre:** extracción de cantidades y unidades con desambiguación (modelo opcional ONNX con `onnxruntime`).
- **Límite decisivo:** el README solo documenta `en_US`; **no hay soporte de español.**
- **Recomendación:** **descartar** para español. Solo citar como ejemplo de extracción de unidades.

### 2.4 Microsoft Recognizers-Text
- **URL:** https://github.com/microsoft/Recognizers-Text
- **Licencia:** MIT. **Última actividad:** `pushed_at` 2026-04-17. 1804 estrellas.
- **Qué cubre:** reconocimiento de números, unidades, moneda, fecha/hora. La tabla de soporte del README muestra español en la plataforma principal (.NET); Python figura como alfa.
- **Verificación Python:** el paquete `recognizers-text-suite` en PyPI es 1.0.2a2, subido en 2019-11-12, sin `requires_python`. Es una versión alfa de hace años, no confirmada con Python 3.12.
- **Recomendación:** **descartar** (alfa, antigua en PyPI, estructura pesada); citar como referencia del problema de normalización de unidades y fechas.

### 2.5 Babel (nota)
- **URL:** https://pypi.org/project/babel/ (se abrió el JSON de PyPI: versión 2.19.0, BSD-3-Clause, `requires_python >=3.9`, sin dependencias de ejecución).
- **Uso posible:** `babel.numbers.parse_decimal("1.234,56", locale="es")` para normalizar números con formato es. No se ejecutó; las firmas son de conocimiento general y deben comprobarse.
- **Recomendación:** opcional. Una regex que convierta `.` miles y `,` decimal en pocas líneas es igual de válida y evita la dependencia.

---

## 3. Perfilado de datos y validación por reglas: ¿aporta algo frente a un perfil propio con pandas?

Idea central: IA5 necesita un perfil **pequeño y específico** (min/max de fechas, tipo inferido, conjunto de valores categóricos, rango numérico, unidad probable) para construir features de contraste. Ninguna de estas herramientas produce "features de contraste texto-perfil"; solo calcularían parte del perfil.

| Herramienta | URL | Licencia | Última actividad | Peso | Veredicto |
|---|---|---|---|---|---|
| ydata-profiling | https://github.com/ydataai/ydata-profiling | MIT | `pushed_at` 2026-11-16; PyPI 4.18.4 (2026-04-22) | **Pesado** | Descartar como dependencia |
| Pandera | https://github.com/unionai-oss/pandera | MIT | `pushed_at` 2026-12-04; PyPI 0.36.0 | Ligero en el núcleo | Solo citar (opcional) |
| Great Expectations | https://github.com/great-expectations/great_expectations | Apache-2.0 | `pushed_at` 2026-12-02; PyPI 1.25.0 | Medio-pesado | Descartar |
| frictionless | https://github.com/frictionlessdata/frictionless-py | MIT | `pushed_at` 2026-11-24; PyPI 5.21.0 | Medio | Solo citar |

Detalles verificados:

- **ydata-profiling:** `requires_python <3.14,>=3.10` (cubre 3.12). Dependencias de ejecución: scipy, pandas (`<3.0`), matplotlib, seaborn, pydantic, statsmodels, numba, phik, wordcloud, imagehash, visions, entre otras (21 en total). Exporta JSON con `to_json()`. **Es demasiado pesado y fija límites de versión ajustados (numpy<2.4, scipy<1.17, numba<0.63); riesgo de conflicto con scikit-learn 1.6.1 y con el resto del entorno.** Valor añadido para IA5: casi nulo; su JSON trae mucho más de lo necesario y no incluye min/max de fechas ya interpretados como el verificador los necesita.
- **Pandera:** el núcleo depende de `packaging`, `pydantic`, `typeguard`, `typing_extensions`, `typing_inspect`; el soporte para pandas es un extra (`pandas>=2.1.1`). `requires_python >=3.10`. Sirve para validar un DataFrame contra un esquema declarado. En IA5 no hay un DataFrame que validar contra la descripción, así que **sirve solo si se quiere validar el esquema de las tablas del SRI** (p. ej., que las columnas esperadas existan). Fuera de ese uso, no aporta.
- **Great Expectations:** `requires_python <3.15,>=3.10`; núcleo con altair, cryptography, jsonschema, marshmallow, scipy, pydantic, entre otras. Orientado a suites de "expectations" en pipelines de datos, con almacén y documentación de datos. Desproporcionado para un verificador. **Descartar.**
- **frictionless:** `requires_python >=3.8`; núcleo con petl, pydantic, jsonschema, typer, etc. Su valor es el **Table Schema / Data Package**: un formato estándar para describir columnas (tipo, restricciones) y una inferencia de esquema (`describe`). Podría servir como **formato de intercambio** del perfil, pero añadir 20+ dependencias solo por eso no compensa.
- **Perfil propio con pandas:** `describe()`, `pd.to_datetime(..., dayfirst=True, errors="coerce")`, `nunique()`, `value_counts()`, min/max, y una comprobación de proporción de valores numéricos. Pocas decenas de líneas, totalmente controlable, sin dependencias nuevas.

**Recomendación:** **perfil propio con pandas.** Citar a Pandera, GX y frictionless en el informe como alternativas descartadas por peso o por falta de ajuste, con la razón concreta. Si el grupo quiere un perfil "estándar" para comparar, `datamart_profiler` ya viene con AutoDDG (PyPI: versión 0.12 disponible, Apache-2.0, "Data profiling library for Auctus", pero AutoDDG fija 0.11); se puede reutilizar sin coste extra si se instala AutoDDG.

---

## 4. Generación de descripciones de datasets con LLM (además de AutoDDG) y benchmarks de alucinación en tablas

### 4.1 LLMDap
- **URL:** https://github.com/SINTEF-SE/LLMDap
- **Licencia:** MIT. **Última actividad:** `pushed_at` 2026-04-10. 4 estrellas.
- **Qué hace:** pipeline LLM + RAG para generar metadatos de datasets (biomédico), con salidas según esquemas Pydantic y evaluación campo a campo contra valores correctos. Python 3.10 en entorno conda; depende de OpenAI, KeyBERT, Outlines, DSPy, W&B, Streamlit.
- **Límites:** genera, no verifica descripciones nuevas. Dominio biomédico, inglés.
- **Recomendación:** **solo citar** como trabajo relacionado.

### 4.2 "Less Is More? When Dataset Context Hurts LLM-Generated Dataset Descriptions"
- **URL:** https://arxiv.org/abs/2606.02334 (abierto; 5 autores, enviado 2026-06-01, cs.DB).
- **Qué aporta:** 252 datasets (1.336 CSV) del portal de datos europeo; compara descripción con solo títulos, títulos + esquema, y títulos + esquema + datos representativos. Según el resumen, el esquema solo degrada la calidad narrativa; los datos representativos recuperan parte del anclaje en los datos reales.
- **Límites:** el resumen no habla de alucinaciones ni errores de hechos; **no enlaza repositorio** en la página.
- **Recomendación:** **solo citar** (motiva que el contexto influye en la fidelidad al dato real).

### 4.3 Synthetic SQL Column Descriptions (BIRD-Bench)
- **URL:** https://arxiv.org/abs/2408.04691 (abierto; v4, noviembre 2024).
- **Qué aporta:** descripciones de columnas SQL generadas por LLM, refinadas a mano a partir de BIRD-Bench, con taxonomía de dificultad por columna. El resumen dice que los datos, anotaciones y código "will all be made available"; **no hay URL de repositorio en la página abierta.**
- **Recomendación:** **solo citar**; no hay nada reutilizable verificado.

### 4.4 Benchmark de alucinación específico para descripciones de columnas
- La búsqueda no encontró un benchmark público específico de errores en descripciones de columnas (rango de fechas, unidades, tipo). **Esto implica que IA5 debe construir su propio conjunto etiquetado** (descripciones correctas más descripciones con errores inyectados de forma controlada). Es una afirmación sobre una búsqueda, no una garantía de que no exista; el grupo debería repetirla con otros términos.
- Las alternativas abiertas arriba (RAGTruth, TabFact, FEVEROUS, ToTTo) sirven como referencia de **diseño de taxonomía y anotación**, no como datos.

---

## Recomendaciones concretas para IA5

1. **Perfil:** pandas puro; no instalar ydata-profiling, GX, Pandera ni frictionless. Si ya se instala AutoDDG, `datamart_profiler` (Apache-2.0) llega como dependencia; decidir si se aprovecha o se ignora para no acoplar el clasificador a su formato.
2. **Extracción:** regex propias para cifras en formato es (miles con `.`, decimal con `,`, porcentajes, años y rangos de años) y comparación contra el perfil; añadir `dateparser` (BSD-3, ligero, mantenido) únicamente para fechas escritas en texto con `languages=['es']` y `DATE_ORDER='DMY'`, y validar primero con ejemplos reales. `text2num` solo si hay cifras en palabras. Descartar quantulum3 (sin español) y recognizers-text (alfa en PyPI desde 2019).
3. **Línea base y clasificador:** reglas deterministas (misma lógica que hardfacts, pero en español y con el perfil como fuente) frente a árbol de decisión / random forest sobre features de contraste (diferencia relativa de cifras, solapamiento de rangos de fechas, coincidencia de tipo, unidad mencionada vs. unidad inferida). Sin LLM en la verificación.
4. **Datos de evaluación:** construir un conjunto propio con errores inyectados por categoría (rango de fechas, unidades, valor inexistente, tipo de columna, cifras) sobre columnas SRI; usar RAGTruth y TabFact solo como referencia metodológica citada.
5. **Trabajo relacionado a citar (previa verificación humana):** AutoDDG, TabFact, FEVEROUS, RAGTruth, ToTTo, LLMDap, el estudio de contexto en descripciones (arXiv 2606.02334) y el de descripciones de columnas SQL (arXiv 2408.04691).

## Pendiente / no verificado

- Ninguna herramienta se instaló ni se probó con Python 3.12.
- El PDF TaDA 2025 (VLDB) se descargó pero no se pudo leer; el repo en Go "LLM-Hallucination-Detector" no se abrió. No usados.
- Fecha exacta de publicación en PyPI de pandera 0.36.0, great-expectations 1.25.0, frictionless 5.21.0, text2num 3.1.0 y dateparser 1.5.1 no se confirmó (el JSON se truncó); solo se usó `pushed_at` de GitHub.
- La licencia de ToTTo no figuró en la API de GitHub (`null`); comprobar manualmente antes de reutilizar datos.
- Estrellas y fechas pueden cambiar; los datos son de la consulta del 2026-12-04.
