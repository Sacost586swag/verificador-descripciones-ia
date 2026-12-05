# Plan 06: Reproducibilidad y entregables

> **Para quien ejecuta:** usar superpowers:subagent-driven-development (o superpowers:executing-plans). Cada tarea sigue TDD: prueba roja, código mínimo, prueba verde, commit. Al cerrar cada tarea, marcar su casilla en `.kiro/specs/06-reproducibilidad-entregables/tasks.md` (solo la casilla del ID indicado; las [HUMANO] nunca las marca un agente).

**Goal:** Que un docente clone el repositorio, cree un entorno nuevo, instale `requirements.txt` y obtenga con `python -m ia5 reproduce`, sin red ni claves ni `data/raw/`, las mismas métricas y la misma matriz de confusión que `reports/metrics.json`; y dejar al grupo las piezas de soporte (README, tablas, mapa de números, guion de demo, declaración de IA, `--check`) sin redactar nada que le corresponda.

**Architecture:** `src/ia5/reproducir.py` copia las entradas versionadas a un directorio temporal, cambia `cwd` a ese directorio (los contratos usan rutas relativas a `Path.cwd()`) y encadena las funciones ya existentes de los specs 03 y 04: `rules` → `features` → comparación con `features.csv` → núcleo de `evaluate` con los modelos guardados → `figures`. Compara el `metrics.json` temporal con el versionado (conteos exactos, reales con tolerancia), escribe `reports/reproduccion.json` y solo copia a `reports/` con `--actualizar`. `--retrain` inserta `train`. `--check` es una lista de comprobaciones de entregables. No se crean capas nuevas: se reutilizan las funciones de los specs 01 a 04.

**Tech Stack:** Python 3.12 (`py -3.12`, `.venv\Scripts\python`), argparse, pytest, `ast`, `socket`, `subprocess`, `tempfile`, `shutil`, `hashlib`, `git` (CLI). Nada nuevo en `requirements.txt` salvo lo que fije `pip freeze`.

**Spec:** `.kiro/specs/06-reproducibilidad-entregables/{requirements,design,tasks}.md`. Contratos: `docs/superpowers/plans/00-contratos.md`. Esquema de `metrics.json`: `.kiro/specs/04-entrenamiento-evaluacion/design.md`.

## Global Constraints

- Nombres de `00-contratos.md` obligatorios (`ia5.azar.SEMILLA`, `rng`, `cargar_modelo`, `cargar_conjunto`, `COLUMNAS_X`, `RUTA_DESCRIPCIONES`…). Lo nuevo vive en `reproducir.py`; no se cambian contratos.
- Integridad académica (`.kiro/steering/integridad-academica.md`): ningún agente inventa métricas, etiquetas, referencias ni DOI; ningún agente llena «Verificación por ejecución propia» ni «Aporte del grupo»; ningún agente redacta el artículo ni la bibliografía. Si falta un dato: «POR VERIFICAR» y seguir.
- Datos de prueba solo en `tests/fixtures/FIXTURE_*` con `datos_origen: "fixture"`. Ninguna prueba escribe en `reports/`, `models/` ni `data/annotations/` reales (`monkeypatch.chdir(tmp_path)`).
- `reproduce` y sus pruebas: sin red, sin claves, sin importar `autoddg` ni `openai` (importación diferida, regla de `tech.md`).
- Semilla única 42 desde `ia5.azar`. Ningún literal `42` suelto fuera de `azar.py` y de `configs/`.
- Códigos de salida del contrato: 0 ok, 1 diferencias o faltantes.
- Rama de trabajo `spec-06-reproducibilidad` (el repositorio aún no tiene commits en `main`). Commits en español, formato Conventional Commits, con la línea de atribución vigente.
- Plataforma: Windows 11, PowerShell. Rutas con `Path`, nunca `\` literales.

## Review Focus

Cinco fallos que las pruebas del spec no cubren de forma explícita; cada uno tiene su prueba en la tarea dueña.

1. **Comparación que pasa siempre.** Si `reproduce` compara el `metrics.json` consigo mismo, o ignora claves de más/de menos, o trata `null` como 0, todo da `OK`. Prueba: `test_metrica_alterada_detectada`, `test_clave_faltante_detectada` y `test_null_vs_cero` (Task 3).
2. **Detector de semillas vacío.** Un escáner que no encuentra nada porque mira la carpeta equivocada o usa una expresión mal escrita pasa en verde. Prueba: `test_detector_atrapa_casos_malos` alimenta fragmentos FIXTURE con cada patrón prohibido y exige que todos se detecten, y `test_detector_permite_casos_buenos` (Task 1).
3. **Bloqueo de red ineficaz en Windows.** Parchear solo `socket.socket.connect` no cubre `create_connection` ni `getaddrinfo`. Prueba: `test_bloqueo_red_es_efectivo` intenta conectar con el bloqueo puesto y exige la excepción antes de probar `reproduce` (Task 3).
4. **`reproduce` contamina el repositorio.** Sin `--actualizar`, nada de `reports/`, `models/` ni `data/` cambia salvo `reports/reproduccion.json` y la línea de `evaluaciones.log`. Prueba: `test_sin_actualizar_no_modifica` compara SHA-256 de todo el árbol del proyecto de juguete antes y después (Task 3).
5. **Clave real escapando al escáner de secretos.** El escáner debe mirar archivos versionados y no ignorados (incluidos `.md`, `.yaml`, `.ipynb`) y no solo `.py`. Prueba: `test_detecta_clave_en_markdown_y_yaml` con archivos FIXTURE creados en `tmp_path` dentro de un `git init` temporal, más `test_patrones_no_dan_falso_positivo_en_env_example` (Task 2).

---

### Task 1: Semilla única y escáner de aleatoriedad (T06-02)

**Files:** `src/ia5/azar.py` (existe por spec 01; solo verificar), `tests/test_semillas.py`.

**Interfaces:** en la prueba, función local `buscar_aleatoriedad_sin_semilla(codigo: str, ruta: str) -> list[str]` basada en `ast` (no regex, para no confundir comentarios ni cadenas). Prohíbe: `random_state=None` (palabra clave con constante `None`); llamadas `np.random.<x>` / `numpy.random.<x>` salvo `default_rng(<arg>)` con argumento; `default_rng()` sin argumento; llamadas a funciones del módulo `random` (`random.random`, `random.shuffle`, `random.choice`…) salvo `random.Random(<arg>)`; `sample(...)` de pandas sin `random_state`. Recorre `src/ia5/**/*.py`.

- [ ] Escribir `test_detector_atrapa_casos_malos` con un fragmento por patrón prohibido (cadenas FIXTURE en la propia prueba) y `test_detector_permite_casos_buenos` (`rng(SEMILLA)`, `default_rng(SEMILLA)`, `random_state=SEMILLA`). Rojo.
- [ ] Implementar el detector en la prueba. Verde.
- [ ] Escribir `test_src_sin_aleatoriedad_sin_semilla` (falla con la lista `ruta:línea: patrón`) y `test_semilla_es_42` (`azar.SEMILLA == 42` y, si existe `configs/entrenamiento.yaml`, que su semilla coincida).
- [ ] Si `src/` tiene infracciones, corregirlas usando `ia5.azar.rng` / `SEMILLA`, nunca con un `42` literal.
- [ ] `.venv\Scripts\python -m pytest tests/test_semillas.py -q` en verde.
- [ ] Commit `test(semillas): rechaza aleatoriedad sin semilla en src (T06-02)`; marcar T06-02.

### Task 2: `.env.example`, `.gitignore` y escáner de secretos (T06-06)

**Files:** `.env.example`, `.gitignore`, `tests/test_secretos.py`.

**Interfaces:** `archivos_versionados(raiz: Path) -> list[Path]` vía `git ls-files --cached --others --exclude-standard` (cubre lo versionado y lo que se versionaría; funciona sin commits). `buscar_secretos(texto: str) -> list[str]`, con patrones: `sk-or-v1-…`, `sk-ant-…`, `sk-[A-Za-z0-9]{20,}`, `ghp_…`, `AKIA[0-9A-Z]{16}`, `-----BEGIN … PRIVATE KEY-----`, y asignaciones `*_API_KEY=<valor no vacío>`.

- [ ] Pruebas rojas: `test_detecta_clave_en_markdown_y_yaml` (en `tmp_path` con `git init`, archivos FIXTURE con claves falsas de formato válido); `test_patrones_no_dan_falso_positivo_en_env_example`; `test_repo_sin_secretos` (recorre el repo real); `test_gitignore_excluye` (`.env`, `data/raw/`, `data/processed/`, `web/node_modules/`, `web/dist/`); `test_env_example_sin_valores` (cada línea `NOMBRE=` vacía; contiene `OPENROUTER_API_KEY` y `OLLAMA_BASE_URL`).
- [ ] Crear o completar `.gitignore` y `.env.example` (nombres de `tech.md`, sin valores). Las claves FIXTURE se construyen por concatenación dentro de la prueba para que el propio archivo de prueba no dispare el escáner.
- [ ] `.venv\Scripts\python -m pytest tests/test_secretos.py -q` en verde.
- [ ] Commit `test(secretos): escaner de claves en archivos versionados (T06-06)`; marcar T06-06.

### Task 3: Proyecto de juguete, pruebas y comando `reproduce` (T06-04, T06-03)

**Files:** `tests/fixtures/FIXTURE_proyecto_juguete/` (configs, `data/profiles/`, `data/descriptions/descriptions.jsonl`, `data/annotations/anotaciones_finales.csv`, `configs/split.yaml` congelado, todo con `datos_origen: "fixture"`), `tests/conftest.py` (fixture `proyecto_juguete`), `tests/test_reproducir.py`, `src/ia5/reproducir.py`, `src/ia5/cli.py`, `configs/entrenamiento.yaml` (clave `reproduce.tolerancia_reales`).

**Interfaces (nuevas, en `reproducir.py`):**
- `ENTRADAS_VERSIONADAS: tuple[str, ...]` (rutas relativas que se copian al temporal).
- `comparar_metricas(esperado: dict, obtenido: dict, tol_reales: float, ignorar: tuple[str, ...] = ("meta.generado_utc", "meta.git_commit")) -> list[dict]` → `[{clave, esperado, obtenido, tolerancia}]`; `int` exacto, `float` con tolerancia absoluta, `bool`/`str`/`None` exactos, claves faltantes o sobrantes son diferencias; `null` ≠ 0.
- `comparar_features(ruta_a: Path, ruta_b: Path) -> list[str]` (primeras diferencias, máx. 10).
- `reproducir(retrain: bool = False, actualizar: bool = False) -> int` (código de salida).
- CLI: `reproduce [--retrain] [--actualizar] [--check]`.

**Fixture de juguete:** el directorio guarda solo entradas de texto. `conftest.py` copia el directorio a `tmp_path`, hace `chdir`, ejecuta `train` + núcleo de `evaluate` + `figures` una vez para producir `models/` y `reports/metrics.json` de juguete (marcados `fixture`), y entrega la ruta. Así no se versionan `.joblib` binarios de prueba.

**Guarda `fixture`:** `evaluate` aborta con filas no `real` (regla 6). `reproducir()` llama al núcleo de evaluación de spec 04 (la función que `evaluate` usa; si solo existe dentro del CLI, extraerla en `evaluacion.py` sin cambiar su comportamiento) con un parámetro de solo-Python `permitir_fixture: bool = False`, que la CLI nunca expone. Con `permitir_fixture=True` la salida solo puede ir a un directorio temporal; si el destino resuelve dentro de `reports/` real, se lanza error. Ver «Dudas» al final.

- [ ] Pruebas rojas en `test_reproducir.py`:
  - `test_bloqueo_red_es_efectivo` (parchear `socket.socket.connect`, `socket.create_connection`, `socket.getaddrinfo`; intentar conectar y exigir excepción).
  - `test_reproduce_ok_sin_red_sin_claves_sin_autoddg`: subproceso `python -c` que instala el bloqueo de red, borra `*_API_KEY` del entorno, inserta en `sys.meta_path` un buscador que lanza al importar `autoddg` u `openai`, llama `reproducir()` con `permitir_fixture` vía la API de prueba, y comprueba código 0, `OK` en salida y las tres rutas de matriz impresas (REP-012).
  - `test_metrica_alterada_detectada` (cambiar un F1 en `metrics.json` → código 1 y la clave en la salida), `test_conteo_alterado_detectado` (una celda de `matriz.absoluta`), `test_clave_faltante_detectada`, `test_null_vs_cero`, `test_tolerancia_respeta_ruido` (diferencia menor que la tolerancia → OK).
  - `test_features_difieren_no_continua` (alterar `features.csv` → código 1 y no se llama al núcleo de evaluación).
  - `test_entrada_faltante_lista_rutas`.
  - `test_sin_actualizar_no_modifica` (SHA-256 de todo el árbol antes/después; solo cambian `reports/reproduccion.json` y `reports/evaluaciones.log` con `repeticion: true`).
  - `test_actualizar_reescribe_reports`.
  - `test_version_sklearn_distinta_avisa` (manifiesto con otra versión → aviso «recrear el entorno» y código 1, porque `cargar_modelo` aborta).
- [ ] Implementar `comparar_metricas` y `comparar_features`; verdes sus pruebas unitarias.
- [ ] Implementar `reproducir()`: verificar entradas; `tempfile.TemporaryDirectory`; copiar `ENTRADAS_VERSIONADAS`; `chdir` (restaurar en `finally`); `rules` → `features` → comparar → aviso de versión con `reports/manifiesto.json` → núcleo de `evaluate` con modelos guardados → `figures` → comparar → escribir `reports/reproduccion.json` (esquema del diseño) → imprimir `OK` o diferencias y las rutas de `fig02_matriz_absoluta.png`, `fig03_matriz_normalizada.png` y `reports/matriz_confusion.md`. Las figuras se comprueban por existencia, no por bytes.
- [ ] Fijar `reproduce.tolerancia_reales` en `configs/entrenamiento.yaml` (propuesta 1e-9; la decide el grupo, ver «Dudas») y registrarla en `tolerancias` del manifiesto.
- [ ] Conectar el subcomando en `cli.py`.
- [ ] `.venv\Scripts\python -m pytest tests/test_reproducir.py -q` en verde; suite completa en verde.
- [ ] Commit `feat(reproduce): regenera y compara metricas sin red ni claves (T06-03, T06-04)`; marcar T06-03 y T06-04.

### Task 4: `reproduce --retrain` (T06-05)

**Files:** `src/ia5/reproducir.py`, `tests/test_reproducir.py`.

**Interfaces:** `reproducir(retrain=True)` inserta `train` (con `GridSearchCV` y cálculo del umbral, funciones de spec 04) antes de evaluar, en el temporal; compara además `busqueda.<modelo>.mejores_hiperparametros` y `busqueda.<modelo>.umbral` con el versionado.

- [ ] Pruebas rojas: `test_retrain_ok_en_juguete`; `test_retrain_detecta_hiperparametro_distinto` (alterar el valor versionado → código 1 con la clave).
- [ ] Implementar. Verde con `-k retrain`.
- [ ] Commit `feat(reproduce): opcion --retrain compara busqueda y umbral (T06-05)`; marcar T06-05.

### Task 5: Tablas para el artículo y `fuentes.md` (T06-08)

**Files:** `src/ia5/evaluacion.py` (generación de `reports/tablas/` desde `metrics.json`), `src/ia5/reproducir.py` (`generar_fuentes_md`), `tests/test_tablas.py`.

**Interfaces:** `generar_tablas(metricas: dict, destino: Path) -> list[Path]` (CSV y Markdown: datos, hiperparámetros, métricas por clase y macro, tasas, reglas por tipo). `generar_fuentes_md(sources: dict, manifiesto_fuentes: dict, destino: Path) -> Path` con familia, URL oficial, licencia, fecha de descarga y SHA-256.

- [ ] Pruebas rojas: `test_tablas_salen_de_metrics` (cambiar un valor del `metrics.json` de juguete → cambia la celda; las tablas se generan con `metrics.json` como única entrada, sin leer otros archivos: parchear `open`/`Path.read_text` y registrar las rutas leídas); `test_tablas_sin_cifras_ajenas` (todo número de las tablas aparece en `metrics.json`); `test_fuentes_md_columnas`; `test_fuentes_excluidas_marcadas`.
- [ ] Implementar; `evaluate` y `reproduce` llaman a `generar_tablas`.
- [ ] `.venv\Scripts\python -m pytest tests/test_tablas.py -q` en verde.
- [ ] Commit `feat(tablas): tablas del articulo y fuentes.md desde archivos versionados (T06-08)`; marcar T06-08.

### Task 6: `reproduce --check` (T06-14)

**Files:** `src/ia5/reproducir.py`, `tests/test_reproducir.py`, `configs/entrenamiento.yaml` (clave `reproduce.tamano_max_git_mb`).

**Interfaces:** `comprobar_entregables(raiz: Path) -> dict` → `{faltan: list[str], fallos: list[str], avisos: list[str]}`; la CLI imprime las tres listas y sale con 1 si `faltan` o `fallos` no están vacías.

Comprueba (REP-015, REP-006): existencia de `README.md`, `requirements.txt` con todas las líneas fijadas con `==` (o la línea `autoddg @ git+…@<commit>`), `models/`, `reports/metrics.json`, las diez figuras `fig01`…`fig10` del diseño 04, `reports/matriz_confusion.md`, `docs/declaracion_uso_ia.md`, `docs/trazabilidad.md`, `.env.example`. Fallos: `.env` o `data/raw/` en `git ls-files`; cualquier archivo de `reports/` con `fixture` / `FIXTURE_`; `metrics.json` con `meta.parcial: true`. Avisos: entradas de la declaración con «Verificación por ejecución propia» o «Aporte del grupo» vacíos o con el texto de plantilla; `docs/mapa_numeros_articulo.md` sin filas; `docs/trazabilidad.md` con «POR VERIFICAR»; archivos versionados mayores que `tamano_max_git_mb` (si la clave falta o vale `POR DECIDIR`, se avisa de eso y no se inventa un valor).

- [ ] Pruebas rojas, una por regla, sobre una copia del juguete en `tmp_path` con `git init`; más `test_check_no_inventa` (la salida solo nombra archivos que existen o faltan).
- [ ] Implementar. Verde.
- [ ] Commit `feat(reproduce): --check de entregables (T06-14)`; marcar T06-14.

### Task 7: Plantilla del mapa de números (T06-09)

**Files:** `docs/mapa_numeros_articulo.md`.

- [ ] Prueba roja en `tests/test_reproducir.py`: `test_mapa_tiene_columnas` (cabecera exacta `numero_o_figura | seccion | valor | comando | archivo | clave | fecha_verificacion | verificado_por`) y que `--check` lo considera vacío.
- [ ] Crear el archivo: explicación breve, la cabecera y cero filas. Ningún valor.
- [ ] Commit `docs(mapa): plantilla vacia del mapa de numeros (T06-09)`; marcar T06-09.

### Task 8: Guion de la demo (T06-12)

**Files:** `docs/guion_demo.md`.

- [ ] Redactar: requisitos previos (API en `127.0.0.1`, web levantada, sin red ni claves), orden de las tres vistas del spec 05, columnas del corpus a mostrar, pasos numerados con tiempo por paso y total ≤ 5 min, recordatorio de subtítulos, qué hacer si aún hay ejemplos «EJEMPLO DE PRUEBA». Sin cifras de resultados.
- [ ] Verificación de agente: nombres de vistas y columnas coinciden con `.kiro/specs/05-*`. El ensayo cronometrado es del grupo.
- [ ] Commit `docs(demo): guion de la demo en vivo (T06-12)`; marcar T06-12 (el ensayo queda como pendiente humano en la sección final).

### Task 9: `requirements.txt` fijado desde el entorno real (T06-01)

**Files:** `requirements.txt`, `tests/test_reproducir.py`.

- [ ] Prueba roja `test_requirements_fijado`: toda línea no vacía ni comentario es `paquete==versión`, la línea `autoddg @ git+https://github.com/VIDA-NYU/AutoDDG@f286ac697bdb0a199eac1ce0778401f30341b4bb`, o `-e .`; contiene `openai==1.61.0` y `scikit-learn==1.6.1`.
- [ ] En el `.venv` donde corrieron los experimentos: `.venv\Scripts\python -m pip freeze > requirements.txt`. Reemplazar la línea de AutoDDG por la del contrato y la de `ia5` por `-e .` (para que `pip install -r requirements.txt` deje `python -m ia5` disponible). No editar versiones a mano.
- [ ] Anotar la versión exacta de Python (`.venv\Scripts\python --version`) en un comentario al inicio de `requirements.txt` y en el README.
- [ ] Verificar en un venv temporal del scratch: `py -3.12 -m venv <scratch>\v` y `pip install -r requirements.txt` sin errores.
- [ ] Commit `build: fija requirements con pip freeze del entorno real (T06-01)`; marcar T06-01.

### Task 10: README en español (T06-10)

**Files:** `README.md`.

- [ ] Prueba roja `test_readme_secciones` (en `test_reproducir.py`): están los 13 encabezados del diseño, el comando `python -m ia5 reproduce`, las rutas de `fig02`, `fig03` y `reports/matriz_confusion.md`, `10.1145/3786626`, `Apache-2.0`, enlace a `docs/declaracion_uso_ia.md`; y ningún número decimal de `metrics.json` aparece en el README.
- [ ] Redactar con las secciones del diseño. Contenido obligatorio:
  - Instalación en Windows: `py -3.12 -m venv .venv`, `.venv\Scripts\activate`, `python -m pip install -r requirements.txt`, `npm --prefix web ci`; versión de Python de Task 9; Node requerido.
  - Inicio rápido de la demo: arranque de la API (spec 05) y de la web, sin claves.
  - Reproducir: `python -m ia5 reproduce`, qué imprime, dónde quedan métricas, figuras y matriz (absoluta, normalizada, `matriz_confusion.md`), `--retrain`, `--check`, `--actualizar`.
  - Pipeline: la tabla de 17 pasos del diseño con columnas red / claves / `data/raw/` / humano.
  - Datos: enlace a `reports/tablas/fuentes.md`, datos abiertos del SRI y del SERCOP con sus enlaces oficiales tomados de `configs/sources.yaml` (no de memoria), licencias, exclusiones.
  - Semillas (42, `ia5.azar`), qué se reproduce y qué no (generación e anotación).
  - Limitaciones, atribución a AutoDDG (Apache-2.0, DOI 10.1145/3786626, enlace al repositorio y commit), declaración de uso de IA, trazabilidad, licencia (enlace a `LICENSE`; si aún no existe, «POR DECIDIR, T06-07»).
  - Ningún número de resultados: se enlaza `reports/metrics.json`.
- [ ] Verde. Commit `docs(readme): instalacion, pipeline y reproduccion (T06-10)`. La casilla T06-10 se marca después de Task 12, porque su verificación es el clon limpio.

### Task 11: Entradas de la declaración de uso de IA (parte de agente de T06-11)

**Files:** `docs/declaracion_uso_ia.md`.

- [ ] Añadir una entrada por spec (UIA-002 a UIA-007, specs 01 a 06) con la plantilla existente: herramienta «Claude Code; Claude Opus 5.5 planifica, Claude Sonnet 5.5 construye»; sesión (dejar «(llenar)» si no se conoce); rol; prompt (ruta del plan en `docs/superpowers/plans/` y del encargo; texto íntegro a pegar por el grupo si no está en archivo); resultado (archivos y commits). Añadir otra entrada para esta revisión final si se hace.
- [ ] Dejar «Verificación por ejecución propia» y «Aporte del grupo» con el texto de plantilla «(vacío: lo llena el grupo)». Actualizar la tabla índice con «No» en ambas columnas.
- [ ] Comprobar que `python -m ia5 reproduce --check` avisa de esas entradas vacías.
- [ ] Commit `docs(declaracion): entradas por spec del uso de Claude Code (T06-11 parcial)`. No marcar T06-11: es [HUMANO].

### Task 12: Prueba en clon limpio (F6, T06-13: ejecución delegada)

**Files:** `docs/prueba_clon_limpio.md`.

Requisito previo: la rama está commiteada y existen `reports/metrics.json` y `models/` reales del spec 04. Si no existen, se ejecuta igual, se registra el resultado tal cual («BLOQUEADO: faltan resultados reales») y no se fabrica nada.

- [ ] En el scratch, fuera del repo: `git clone --branch spec-06-reproducibilidad <ruta del repo> <scratch>\clon`.
- [ ] `py -3.12 -m venv <scratch>\clon\.venv`, `.venv\Scripts\activate`, `python -m pip install -r requirements.txt`, siguiendo el README paso a paso (sin pasos que el README no diga).
- [ ] `python -m ia5 reproduce`; guardar la salida completa. Debe imprimir `OK` y las rutas de la matriz. Comprobar que `reports/reproduccion.json` del clon dice `OK`.
- [ ] `python -m ia5 reproduce --check`; guardar la salida.
- [ ] Escribir `docs/prueba_clon_limpio.md`: fecha, Windows y versión, `python --version`, commit probado, comandos exactos, salida literal de ambos comandos, desviaciones del README encontradas, campo «Confirmado por (persona)» vacío. Si el README falló, corregir el README en el repo y repetir desde cero.
- [ ] Commit `docs(reproduccion): registro de la prueba en clon limpio (T06-13)`. Marcar T06-10. No marcar T06-13: la firma la pone una persona.

### Task 13: Revisión final de la rama

- [ ] Suite completa: `.venv\Scripts\python -m pytest -q` en verde.
- [ ] Revisión con Opus (superpowers:requesting-code-review) de toda la rama frente a la spec 06, el Review Focus y las reglas de integridad. Corregir los hallazgos con nuevos commits.
- [ ] `git status` limpio; `git ls-files` sin `.env` ni `data/raw/`; `--check` sin fallos (los avisos de tareas humanas pueden quedar).
- [ ] Cerrar con superpowers:finishing-a-development-branch.

---

## Tareas [HUMANO] (ningún agente las ejecuta ni marca)

| ID | Qué hace la persona | Verifica |
|---|---|---|
| T06-07 | Elegir licencia del código; crear `LICENSE` y `NOTICE.md` con la atribución a AutoDDG (Apache-2.0) | Revisión del grupo; luego actualizar la sección Licencia del README |
| T06-11 | Llenar «Verificación por ejecución propia» y «Aporte del grupo» de UIA-001 a UIA-007 y pegar prompts íntegros | `reproduce --check` sin avisos de declaración |
| T06-13 | Revisar `docs/prueba_clon_limpio.md`, firmar «Confirmado por» y marcar la casilla | Lectura del registro y, si quiere, repetición |
| T06-15 | Redactar el artículo Springer LNCS (español, 6 a 8 páginas) con el anexo de declaración; llenar `docs/mapa_numeros_articulo.md` | Conteo de páginas del PDF |
| T06-16 | Armar y verificar la bibliografía (≥ 10 referencias con DOI o ISBN) y el DOI de AutoDDG | Cada DOI/ISBN resuelto por una persona |
| T06-17 | Ensayar el guion y grabar el video (≤ 5 min, subtítulos) | Duración y subtítulos |
| T06-18 | Copiar A1–A8 y V1–V6 de la rúbrica oficial a `docs/trazabilidad.md` | Sin «POR VERIFICAR» |
| T06-19 | Revisión final del repositorio (tamaños, `git status`, `data/raw/`, `.env`, `fixture` en `reports/`, README) | `python -m ia5 reproduce --check` |

## Dudas y contradicciones abiertas

- **Guarda `fixture` frente a `reproduce` de juguete:** la regla 6 exige que `evaluate` aborte con datos no reales, pero T06-04 prueba `reproduce` con datos de juguete. El plan usa `permitir_fixture` solo en la API de Python y solo hacia directorios temporales. El grupo debe aceptarlo.
- **`pip install -r requirements.txt` no instala `ia5`:** el contrato pide `pip install -e .` aparte. El plan añade `-e .` a `requirements.txt` para que la prueba F6 funcione con un solo `pip install`. REP-002 habla solo de dependencias fijadas con `==`.
- **Tolerancia de reales** (propuesta 1e-9) y **`tamano_max_git_mb`** (POR DECIDIR): los decide el grupo.
- **«El manifiesto» de `fuentes.md`:** `reports/manifiesto.json` no tiene fecha de descarga ni SHA de los archivos crudos. El plan usa `data/profiles/manifiesto_fuentes.json` (spec 01).
- **Versión de scikit-learn distinta:** el diseño pide «aviso fuerte», pero `cargar_modelo` aborta (contrato). El plan avisa y sale con 1.
