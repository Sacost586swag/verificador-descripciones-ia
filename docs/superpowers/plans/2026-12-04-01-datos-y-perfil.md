# Spec 01 Datos y perfil: plan de implementación

> **Para agentes:** ejecutar con superpowers:subagent-driven-development o superpowers:executing-plans, tarea por tarea. Los pasos usan casillas `- [ ]`. TDD obligatorio: prueba que falla, implementación mínima, prueba que pasa, commit.

**Goal:** descargar, normalizar y perfilar las familias de datos del SRI y SERCOP, y producir perfiles de verdad deterministas y muestras de 20 filas versionables. Todo lo posterior (specs 02 a 06) lee solo perfiles y muestras.

**Architecture:** pipeline en tres comandos (`download`, `normalize`, `profile`) del paquete `src/ia5/`. Los módulos son `config`, `azar`, `descarga`, `normalizacion`, `exclusion`, `tipos`, `perfilado`, `muestreo` y `corpus`. `configs/sources.yaml` declara codificación, separador, formatos y exclusiones; no se autodetecta nada en código. `data/raw/` y `data/processed/` quedan fuera de git; `data/profiles/` y `data/samples/` se versionan.

**Tech Stack:** Python 3.12 en `.venv`, argparse, pandas, numpy, pyyaml, pytest. `urllib.request` de la biblioteca estándar para descargas (admite `file://` en pruebas). No se añade ninguna dependencia fuera de `tech.md`.

**Spec:** `.kiro/specs/01-datos-y-perfil/{requirements,design,tasks}.md`; `.kiro/steering/{tech,datos,structure,integridad-academica}.md`; contratos en `docs/superpowers/plans/00-contratos.md`.

## Global Constraints

- Semilla `SEMILLA = 42`; muestra de `20` filas; con menos de 20 filas, todas.
- Fechas: `01/03/2023` con `DD/MM/AAAA` da `2023-03-01`. `25/01/2023` con `MM/DD/AAAA` aborta. `31/02/2023` cuenta como fallo. Un año de dos dígitos cuenta como fallo. `tolerancia_fallos_fecha` vale `0` por defecto. El error muestra como máximo `10` ejemplos. Nunca se autodetecta DD/MM frente a MM/DD.
- Decimales: `1234,50` da `1234.5`; `1.234,50` con miles `.` da `1234.5`; `1,234.50` con decimal `.` y miles `,` da `1234.5`.
- Identificadores por contenido: cédula de `10` dígitos, RUC de `13` dígitos, correo. Los mensajes de error nunca muestran valores.
- Patrones de nombre por defecto: ruc, cedula, identificacion, nombre, apellido, razon_social.
- Fuentes excluidas siempre: catastro RUC por provincia y listado de empresas fantasmas (`excluida: true`).
- Licencia vacía o `POR VERIFICAR`: la familia sale del corpus y se imprime el motivo.
- Lectura: se usa la codificación y el separador declarados. Un carácter U+FFFD aborta.
- Descarga: hasta `3` reintentos con espera creciente. Un SHA-256 distinto del esperado da una advertencia con ambos valores y no sobrescribe sin `--aceptar-cambio`.
- Códigos de salida: `0` ok, `1` error de datos o validación, `2` fuente excluida.
- Perfil: `dumps_determinista` usa `sort_keys=True`, `ensure_ascii=False`, `indent=2` y floats redondeados a `6` decimales. `pct_nulos` va de 0 a 100. Cuantiles `p05`, `p25`, `p50`, `p75`, `p95`. Una columna 100 % nula tiene `n_unicos = 0` y estadísticos `null`.
- `tipo_logico` ∈ {`numerico_continuo`, `numerico_discreto`, `categorico`, `fecha`, `texto_libre`, `booleano`}; `tipo_origen` ∈ {`config`, `heuristica`}.
- Unidades: solo de `configs/units.yaml` con `estado: confirmada`; en otro caso `unidad: null`.
- Meta: 15 familias y 150 columnas descriptibles. Se reporta lo alcanzado y se advierte por debajo de la meta. Nunca se rellena.
- Estado de las hipótesis H1 a H6: `confirmada`, `refutada` o `no_concluyente`.
- Rutas: `data/raw/<familia_id>/`, `data/processed/<familia_id>/<archivo_id>.csv`, `data/profiles/<familia_id>/<archivo_id>.json`, `data/samples/<familia_id>/<archivo_id>_muestra.csv`, `data/profiles/manifiesto_fuentes.json`, `data/profiles/resumen_corpus.json`, `data/profiles/vehiculos_nuevos/diagnostico.json`.
- Umbrales POR DECIDIR. Se dan valores iniciales en `configs/sources.yaml`, nunca en código, y los revisa una persona en T01-17: `umbral_identificador: 0.05`, `umbral_familia: 0.8`, `max_valores_unicos: 50` por familia, `tolerancia_fallos_decimal: 0.0` (porcentaje de 0 a 100), `umbrales_tipo: {max_unicos_discreto: 20, max_cardinalidad_rel_discreto: 0.05, max_cardinalidad_rel_codigo: 0.05}`, `umbral_canton_codigo: 0.95` (global, Task 11). `tolerancia_fallos_decimal` va por archivo, como en `design.md`. Cada uno lleva el comentario YAML `# POR DECIDIR: revisar en T01-17`.
- Comandos: `.venv/Scripts/python -m pytest ...` y `.venv/Scripts/python -m ia5 ...`. Las pruebas no usan red ni claves. Fixtures en `tests/fixtures/FIXTURE_*`. Las pruebas trabajan con `monkeypatch.chdir(tmp_path)`.
- Al cerrar cada tarea, marcar su casilla `T01-xx` en `.kiro/specs/01-datos-y-perfil/tasks.md`. Cada commit hace `git add` solo de los archivos de su tarea, nunca `git add -A`: hay sin rastrear `.claude/`, `.agents/` y `.remember/`.

### Hallazgos previos (lectura de los primeros 1.500 bytes de los archivos reales el 2026-12-04)

- `SRI_Vehiculos_Nuevos_2025.csv` pesa 78.667.373 bytes. Usa latin-1/cp1252, separador `;` y fin de línea CRLF. Las cabeceras dicen `PAIS` y `AVALUO`, y el cantón es código (`21701`). Hay valores `IMPORTACI?N`: la Ñ y las tildes se pierden como `?` literal, no como U+FFFD.
- `SRI_Vehiculos_Nuevos_2026.csv` pesa 98.248.153 bytes. Es UTF-8 con BOM y fin de línea LF. Las cabeceras dicen `PAÍS` y `AVALÚO`, y el cantón es nombre (`QUITO`). Esto contradice la parte «latin-1» de H6.
- Las fechas no llevan cero a la izquierda (`17/9/2025`). Las cabeceras llevan el formato (`FECHA COMPRA (DD/MM/AAAA)`). AVALUO usa coma decimal (`32092,75`, `170930,00`).

## Review Focus

Cinco fallos que la spec implica y que ninguna prueba de la spec cubre. Cada uno tiene su prueba en la tarea dueña.

1. **El archivo grande se muestrea sin aviso (trampa 3).** El principal real pesa unos 79 MB. Prueba `test_perfil_archivo_grande_sin_muestreo` en la Task 13: genera en `tmp_path` una tabla de más de 5 MB con el valor máximo en la última fila. Comprueba que `n_filas` iguala el total y que `numerico.max` iguala ese último valor.
2. **El BOM UTF-8 del archivo 2026 ensucia la primera cabecera.** Prueba `test_leer_csv_utf8_con_bom` en la Task 6: comprueba `df.columns[0] == "CATEGORÍA"` y `clave_canonica(df.columns[0]) == "CATEGORIA"`.
3. **Los códigos con cero a la izquierda pierden el cero al pasar por `data/processed/`** (cantón `0101`). Prueba `test_codigo_conserva_ceros` en la Task 15: ejecuta normalize y profile de punta a punta. Comprueba que `{"valor": "0101", ...}` está en `valores_unicos`, que `es_codigo is True` y que `numerico is None`.
4. **Un dato personal se filtra a un artefacto o a un mensaje.** Pruebas `test_error_identificador_sin_valores` en la Task 9 y `test_sin_fuga_de_excluidas` en la Task 15. En la Task 9 el centinela `0912345678` va en una columna retenida `X` por encima del umbral: el texto de `ErrorIdentificador` no lo contiene. En la Task 15 el centinela va solo en la columna excluida `RUC`: el JSON del perfil y el CSV de la muestra no lo contienen.
5. **El patrón de nombre excluye por subcadena** (`ruc` dentro de `CONSTRUCCION` o `ESTRUCTURA`). Prueba `test_patron_por_token` en la Task 9: `CONSTRUCCION` y `ESTRUCTURA` se retienen; `NOMBRES`, `RAZON SOCIAL` y `NUMERO_RUC` se excluyen.

---

### Task 1: Andamiaje, entorno y CLI con 15 stubs (T01-01)

**Files:** crear `pyproject.toml`, `requirements.txt`, `src/ia5/__init__.py`, `src/ia5/__main__.py`, `src/ia5/cli.py`, `tests/__init__.py` (vacío), `tests/test_cli.py`. `.gitignore` y `.env.example` ya existen: solo se comprueba que `.gitignore` contiene `data/raw/` y `data/processed/`.

**Interfaces:** Produces `cli.SUBCOMANDOS: tuple[str, ...]` (nuevo, en el orden de `tech.md`) y `cli.main(argv: list[str] | None = None) -> int`.

- [ ] Crear el entorno: `py -3.12 -m venv .venv`. Escribir `requirements.txt` inicial con las líneas exactas `autoddg @ git+https://github.com/VIDA-NYU/AutoDDG@f286ac697bdb0a199eac1ce0778401f30341b4bb`, `openai==1.61.0` y `scikit-learn==1.6.1`. Añadir sin versión los paquetes del contrato: pandas, numpy, scipy, joblib, matplotlib, fastapi, uvicorn, python-multipart, pydantic, pyyaml, python-dotenv, openpyxl, charset-normalizer, pytest, httpx. Ejecutar `.venv/Scripts/python -m pip install -r requirements.txt`. Si pip no resuelve AutoDDG con Python 3.12, detenerse e informar al usuario; no cambiar de versión de Python por cuenta propia.
- [ ] Escribir `pyproject.toml` mínimo: proyecto `ia5`, `requires-python = ">=3.12"`, paquete en `src/ia5`, sin dependencias duplicadas (la fuente es `requirements.txt`). Ejecutar `.venv/Scripts/python -m pip install -e .`.
- [ ] Fijar versiones: reescribir cada línea sin versión de `requirements.txt` con el `==` que muestra `.venv/Scripts/python -m pip freeze`. Solo las dependencias directas; la línea de AutoDDG queda igual.
- [ ] Prueba que falla, `tests/test_cli.py`:
  - `test_help_lista_15`: `main(["--help"])` lanza `SystemExit(0)` y la salida contiene los 15 nombres `download normalize profile generate rules annotation-sheet merge-annotations features split augment train evaluate figures predict reproduce`. Además `len(SUBCOMANDOS) == 15`.
  - `test_stub_no_implementado`: para `generate`, `main(["generate"]) == 1` y stderr contiene `no implementado`.
  - `test_modulo_ejecutable`: `subprocess.run([sys.executable, "-m", "ia5", "--help"])` devuelve código 0.
- [ ] `.venv/Scripts/python -m pytest tests/test_cli.py -q` debe FALLAR (ModuleNotFoundError o ImportError).
- [ ] Implementar `cli.main` con argparse y subparsers. Cada stub imprime `<subcomando>: no implementado` en stderr y devuelve 1. `__main__.py` hace `raise SystemExit(main())`.
- [ ] `.venv/Scripts/python -m pytest tests/test_cli.py -q` PASA; `.venv/Scripts/python -m ia5 --help` lista los 15.
- [ ] Marcar T01-01. Commit `feat(ia5): andamiaje del paquete, entorno fijado y CLI con 15 subcomandos`.

### Task 2: Configuración, semilla y unidades (T01-02, T01-20)

**Files:** `src/ia5/config.py`, `src/ia5/azar.py`, `tests/test_config.py`, `tests/test_units.py`, `tests/fixtures/FIXTURE_units.yaml`.

**Interfaces:**
- Produces (contrato): `azar.SEMILLA = 42`, `azar.rng(semilla=SEMILLA) -> numpy.random.Generator`, `config.ErrorConfig`, `config.cargar_yaml(ruta: Path) -> dict`, `config.cargar_units(ruta=Path("configs/units.yaml")) -> dict[tuple[str,str], dict]`, `config.unidad_confirmada(units, familia_id, columna) -> dict | None`.
- Produces (nuevo): `config.ESTADOS_UNIDAD = ("confirmada", "no_documentada", "POR VERIFICAR")`.

- [ ] Pruebas que fallan:
  - `test_semilla`: `SEMILLA == 42` y `rng().integers(0, 10**9, 5)` es igual en dos llamadas.
  - `test_cargar_yaml_inexistente`: la excepción es `ErrorConfig` y el mensaje contiene la ruta.
  - `test_units_confirmada`: el fixture tiene `vehiculos_nuevos/AVALUO` con `USD`, factor 1 y `confirmada`, y `CILINDRAJE` con `POR VERIFICAR`. `unidad_confirmada(u, "vehiculos_nuevos", "AVALUO") == {"unidad": "USD", "factor": 1.0}`; para `CILINDRAJE` da `None`.
  - `test_units_estado_invalido`: `estado: "supuesta"` lanza `ErrorConfig`, y el mensaje contiene `unidades[0].estado`.
  - `test_units_confirmada_sin_fuente`: con `confirmada` y `fuente.referencia` vacío lanza `ErrorConfig`, porque una unidad confirmada exige archivo, hoja y referencia.
- [ ] `.venv/Scripts/python -m pytest tests/test_config.py tests/test_units.py -q` FALLA.
- [ ] Implementar las firmas: YAML con `yaml.safe_load` y errores con la ruta de la clave.
- [ ] El mismo comando PASA. Marcar T01-02 y T01-20. Commit `feat(config): carga YAML, semilla global y unidades`.

### Task 3: Validador de `sources.yaml` y `profile --validar-config` (T01-05)

**Files:** `src/ia5/config.py`, `src/ia5/cli.py`, `tests/test_sources.py`, `tests/fixtures/FIXTURE_sources.yaml` (válido: una familia admitida, una con `POR VERIFICAR` y las dos excluidas).

**Interfaces:**
- Produces (contrato): `cargar_sources(ruta=Path("configs/sources.yaml")) -> dict`, `validar_sources(cfg) -> list[str]`, `familias_admitidas(cfg) -> list[dict]`.
- Produces (nuevo): `config.FORMATOS_FECHA = ("DD/MM/AAAA", "MM/DD/AAAA", "AAAA-MM-DD")`; `config.FAMILIAS_EXCLUIDAS_OBLIGATORIAS = ("catastro_ruc_provincia", "empresas_fantasmas")`; `config.familia(cfg, familia_id) -> dict`. `cargar_sources` copia los globales `umbrales_tipo` y `umbral_identificador` dentro de cada familia con `setdefault`, para que `asignar_tipo` reciba los umbrales sin cambiar su firma de contrato.

- [ ] Pruebas que fallan (sobre copias del fixture modificadas en memoria):
  - `test_fixture_valido`: `validar_sources(cfg) == []`.
  - `test_id_duplicado`: el error contiene `familias[1].familia_id`.
  - `test_excluidas_presentes`: si se quita `empresas_fantasmas` o se pone `excluida: false`, hay un error que la nombra.
  - `test_licencia_vacia_fuera`: `licencia: ""` o `"POR VERIFICAR"` deja la familia fuera de `[f["familia_id"] for f in familias_admitidas(cfg)]`, y las excluidas tampoco aparecen.
  - `test_formato_fecha_desconocido`: `formato_fecha: {FECHA: "DD-MM-AA"}` da un error con `archivos[0].formato_fecha.FECHA`.
  - `test_archivo_principal_existe`: un `archivo_principal` que no está en `archivos` da error.
  - `test_permitida_sin_motivo`: `columnas_permitidas: [{columna: X}]` da error.
  - `test_cli_validar_config`: `main(["profile", "--validar-config"])` devuelve 0 con un `configs/sources.yaml` válido en `tmp_path` y 1 con uno inválido. Imprime cada error.
- [ ] `.venv/Scripts/python -m pytest tests/test_sources.py -q` FALLA.
- [ ] Implementar. Los campos obligatorios y sus tipos son los de la tabla de `design.md`. `cargar_sources` lanza `ErrorConfig` con todos los errores unidos. En `cli`, `profile` acepta `--validar-config`, `--resumen` y `--familia`; `normalize` acepta `--familia` y `--diagnostico`; `download` acepta `--familia` y `--aceptar-cambio`. Las ramas aún sin implementar siguen como stub.
- [ ] El mismo comando PASA. Marcar T01-05. Commit `feat(config): validador de sources.yaml`.

### Task 4: Investigar fuentes (T01-03 y T01-04, delegadas por el usuario)

**Files:** crear `configs/sources.yaml`, `configs/units.yaml` y `docs/hallazgos_datos.md`; añadir `tests/test_sources.py::test_sources_real_valido`. Los archivos descargados van a `data/raw/<familia_id>/`, fuera de git.

**Interfaces:** Consumes `cargar_sources` y `validar_sources`. Produces `configs/sources.yaml` válido y `configs/units.yaml` con estado `POR VERIFICAR`.

- [ ] Leer con WebFetch https://www.sri.gob.ec/datasets, el índice https://descargas.sri.gob.ec/download/datosAbiertos/ y https://data.open-contracting.org/en/publication/110. Copiar solo enlaces que aparecen en esas páginas; no construir URLs por patrón salvo que el índice las liste. Para cada familia de `datos.md` (Vehículos Nuevos y las 13 restantes del SRI), anotar en `docs/hallazgos_datos.md` las URLs de todos los años, el diccionario XLSX y el texto de licencia literal con su URL. Si una familia no aparece, dejar `POR VERIFICAR (T01-03)`.
- [ ] Descargar el archivo principal de cada familia (el año completo más reciente; elección propuesta, la revisa una persona en T01-17) y Vehículos Nuevos de 2017 a 2026 a `data/raw/<familia_id>/`. Si una descarga falla dos veces, detenerse con esa fuente y pedir al usuario que la baje a mano a `data/raw/<familia_id>/`. Marcarla `descarga: manual`.
- [ ] Inspeccionar cada archivo sin autodetección en código del paquete, solo con lectura de bytes y un vistazo:
  - codificación: BOM, luego `utf-8` estricto y si falla `latin-1`;
  - separador: conteo de `;`, `,`, `|` y tab en la cabecera;
  - columnas de fecha y su formato: un formato se fija solo si algún valor tiene un campo mayor que 12 que lo desambigua; si no, `POR VERIFICAR (T01-17)`;
  - columnas con coma decimal y separador de miles;
  - columnas sensibles para `columnas_excluidas`;
  - códigos para `columnas_codigo`;
  - `alias_columnas` entre años;
  - `columna_temporal_principal`.
  Registrar `sha256_esperado` con `hashlib` y el número de bytes.
- [ ] Rellenar `sources.yaml` siguiendo `design.md`:
  - `licencia` y `licencia_url` como aparecen en la página, o `POR VERIFICAR` si no se encuentran.
  - `fecha_verificacion: null` siempre; lo llena una persona.
  - `catastro_ruc_provincia` y `empresas_fantasmas` con `excluida: true` y `motivo_exclusion`.
  - Los globales y `max_valores_unicos` con los valores iniciales de Global Constraints, con su comentario `# POR DECIDIR`.
- [ ] SERCOP (DAT-025): registrar la licencia leída, las tablas y columnas de los CSV y el año usado. Decisión del usuario: cada tabla CSV es UNA familia (`origen: sercop`). Si la publicación solo ofrece un ZIP, cada tabla queda `descarga: manual` y el CSV extraído va a `ruta_raw(familia_id, archivo_id)`.
- [ ] Crear `units.yaml` con las columnas de magnitud de Vehículos Nuevos (`AVALUO`, `CILINDRAJE`) y de las demás familias. Todas con `estado: POR VERIFICAR`, `fuente.archivo` igual a la URL del diccionario, y `verificado_por` y `fecha` en `null`.
- [ ] Prueba `test_sources_real_valido`: `validar_sources(cargar_yaml(Path("configs/sources.yaml"))) == []`. Se salta con `pytest.skip` si el archivo no existe. Ejecutar `.venv/Scripts/python -m pytest tests/test_sources.py -q` y `.venv/Scripts/python -m ia5 profile --validar-config`; ambos PASAN.
- [ ] En `hallazgos_datos.md`, escribir el conteo alcanzado de familias candidatas y columnas brutas. No rellenar hasta la meta de 15 y 150.
- [ ] Marcar T01-03 y T01-04. Commit `docs(datos): fuentes del SRI y SERCOP, licencias y formatos inspeccionados`.

### Task 5: Descarga con manifiesto (T01-06)

**Files:** `src/ia5/descarga.py`, `src/ia5/cli.py`, `tests/test_descarga.py`.

**Interfaces (todo nuevo, módulo de esta spec):**
- `class FuenteExcluida(Exception)` y `class ErrorDescarga(Exception)`.
- `RUTA_MANIFIESTO = Path("data/profiles/manifiesto_fuentes.json")`.
- `sha256_archivo(ruta: Path) -> str`.
- `ruta_raw(familia_id: str, archivo_id: str) -> Path` = `data/raw/<familia_id>/<archivo_id>.csv`. Destino de `download` y ruta que leen `normalize` (Task 10) y el diagnóstico (Task 11); un archivo `descarga: manual` se coloca con ese nombre.
- `descargar_archivo(url: str, destino: Path, esperas: tuple[float, ...] = (1, 2, 4)) -> None`.
- `registrar_manifiesto(entrada: dict, aceptar_cambio: bool = False) -> bool`: devuelve `False` y advierte con ambos hashes si el SHA difiere y no se acepta el cambio. El manifiesto queda ordenado por `(familia_id, archivo_id)`.
- `descargar(cfg: dict, familia_id: str | None = None, aceptar_cambio: bool = False, esperas=(1, 2, 4)) -> list[dict]`.

- [ ] Pruebas que fallan, sin red: las URL son `file://` hacia `tmp_path`; `urlopen` se sustituye con monkeypatch cuando hace falta.
  - `test_descarga_y_manifiesto`: el archivo queda en `data/raw/<f>/`. El manifiesto tiene `url`, `fecha_utc` (ISO con `Z` o `+00:00`), `bytes` igual al tamaño real, `sha256` igual a `hashlib.sha256` y `codificacion`.
  - `test_excluida_no_toca_red`: con `urlopen` sustituido por una función que falla si se llama, `descargar(cfg, "empresas_fantasmas")` lanza `FuenteExcluida`, y `main(["download", "--familia", "empresas_fantasmas"]) == 2`.
  - `test_reintentos`: con un `urlopen` que falla 2 veces y luego responde, se hacen 3 llamadas. Si siempre falla, se lanza `ErrorDescarga` después de 4 intentos (1 + 3 reintentos) y no hay entrada en el manifiesto. Las pruebas usan `esperas=(0, 0, 0)`.
  - `test_manual_se_omite`: `descarga: manual` no llama a `urlopen`.
  - `test_sha_distinto`: con un `sha256_esperado` distinto, la advertencia contiene ambos valores y el manifiesto no cambia. Con `aceptar_cambio=True` se actualiza.
- [ ] `.venv/Scripts/python -m pytest tests/test_descarga.py -q` FALLA.
- [ ] Implementar con `urllib.request.urlopen` y escritura a un archivo temporal que luego se renombra. Conectar `download` en `cli` con salidas 0, 1 y 2.
- [ ] PASA. Marcar T01-06. Commit `feat(descarga): download con reintentos, manifiesto y rechazo de excluidas`.

### Task 6: Lectura de CSV, clave canónica y alias (T01-08, T01-11)

**Files:** `src/ia5/normalizacion.py`, `tests/test_lectura.py`, `tests/test_alias.py`.

**Interfaces:**
- Produces (contrato): `clave_canonica(nombre) -> str` y `leer_csv(ruta, codificacion, separador) -> DataFrame`.
- Produces (nuevo): `class ErrorLectura(Exception)`, `class ErrorAlias(Exception)`, `aplicar_alias(columnas: list[str], alias: dict[str, str]) -> tuple[list[str], dict[str, str]]`. Devuelve las claves canónicas y el mapa `clave -> nombre_original`. Lanza `ErrorAlias` si dos cabeceras de la misma tabla dan la misma clave.

- [ ] Pruebas que fallan:
  - `test_clave_canonica`: `"AVALÚO"` y `"AVALUO"` dan `"AVALUO"`. `"FECHA COMPRA (DD/MM/AAAA)"` da `"FECHA_COMPRA_DD_MM_AAAA"`. `"AÑO MODELO"` da `"ANO_MODELO"`. `"Razón social"` da `"RAZON_SOCIAL"`. Regla: cada tramo de caracteres no alfanuméricos se convierte en un solo `_` y se recortan los `_` de los extremos.
  - `test_leer_latin1_y_utf8`: los bytes `"PAÍS;AVALÚO\nJAPÓN;1\n"` en latin-1 (separador `;`) y en utf-8 dan la misma tabla. Todo es `str` y un campo vacío da `pd.NA`.
  - `test_leer_csv_utf8_con_bom` (Review Focus 2): comprueba lo indicado allí.
  - `test_fffd_aborta`: un archivo utf-8 con `�` lanza `ErrorLectura` con la ruta y la codificación en el mensaje. Una decodificación imposible (bytes latin-1 declarados como `utf-8`) también lanza `ErrorLectura`.
  - `test_alias`: con `alias_columnas: {"PAÍS": "PAIS"}`, `aplicar_alias(["PAÍS", "AVALÚO"], ...)` da `(["PAIS", "AVALUO"], {"PAIS": "PAÍS", "AVALUO": "AVALÚO"})`.
  - `test_alias_colision`: `["PAÍS", "PAIS"]` lanza `ErrorAlias`.
- [ ] `.venv/Scripts/python -m pytest tests/test_lectura.py tests/test_alias.py -q` FALLA.
- [ ] Implementar. `utf-8` se lee como `utf-8-sig`. `pd.read_csv(..., dtype=str, keep_default_na=False)` y después `""` pasa a NA. Las tildes se quitan con `unicodedata` NFKD.
- [ ] PASA. Marcar T01-08 y T01-11. Commit `feat(normalizacion): lectura con codificación declarada, clave canónica y alias`.

### Task 7: Fechas a ISO (T01-09, prueba obligatoria)

**Files:** `src/ia5/normalizacion.py`, `tests/test_normalizacion_fechas.py`, `tests/fixtures/FIXTURE_fechas.csv`.

**Interfaces:** Produces (contrato) `normalizar_fecha(serie, formato, tolerancia) -> Series`. Produces (nuevo) `class ErrorFecha(Exception)` con el atributo `ejemplos: list[str]` (como máximo 10).

- [ ] Pruebas que fallan:
  - `test_trampa_dd_mm`: `"01/03/2023"` con `DD/MM/AAAA` da `"2023-03-01"`.
  - `test_sin_cero_inicial`: `"17/9/2025"` con `DD/MM/AAAA` da `"2025-09-17"` (hallazgo real).
  - `test_contradice_mm_dd`: `"25/01/2023"` con `MM/DD/AAAA` lanza `ErrorFecha` aunque `tolerancia=1000`.
  - `test_contradice_dd_mm`: `"01/25/2023"` con `DD/MM/AAAA` lanza `ErrorFecha`.
  - `test_nulos`: NA se queda NA y no cuenta como fallo.
  - `test_dos_digitos`: `"01/03/23"` cuenta como fallo y lanza con `tolerancia=0`.
  - `test_invalida`: `"31/02/2023"` cuenta como fallo; con `tolerancia=1` pasa y el valor queda NA.
  - `test_max_10_ejemplos`: 15 fallos dan `len(e.ejemplos) == 10`.
  - `test_fixture`: el fixture se normaliza sin error y da los ISO esperados que figuran en la propia prueba.
- [ ] `.venv/Scripts/python -m pytest tests/test_normalizacion_fechas.py -q` FALLA.
- [ ] Implementar con una regex por formato `^(\d{1,2})/(\d{1,2})/(\d{4})$` (o `^\d{4}-\d{2}-\d{2}$`) y validación con `datetime.date`. Primero se revisa la contradicción y después la tolerancia.
- [ ] PASA. Marcar T01-09. Commit `feat(normalizacion): fechas a ISO con formato declarado`.

### Task 8: Decimales (T01-10, prueba obligatoria)

**Files:** `src/ia5/normalizacion.py`, `tests/test_normalizacion_decimales.py`, `tests/fixtures/FIXTURE_decimales.csv`.

**Interfaces:** Produces (contrato) `normalizar_decimal(serie, decimal, miles, tolerancia) -> Series[float]`. Produces (nuevo) `class ErrorDecimal(Exception)`.

- [ ] Pruebas que fallan:
  - `test_trampa_coma`: `"1234,50"` con `decimal=","` y `miles=None` da `1234.5`.
  - `test_miles_punto`: `"1.234,50"` con `(",", ".")` da `1234.5`.
  - `test_ingles`: `"1,234.50"` con `(".", ",")` da `1234.5`.
  - `test_entero_sin_decimales`: `"240000"` da `240000.0`.
  - `test_negativo_y_vacio`: `"-12,5"` da `-12.5`, y NA se queda NA.
  - `test_tolerancia`: `["1,0", "abc", "2,0", "3,0"]` lanza `ErrorDecimal` con `tolerancia=20.0` y pasa con `30.0`; en ese caso `"abc"` queda NA.
- [ ] `.venv/Scripts/python -m pytest tests/test_normalizacion_decimales.py -q` FALLA.
- [ ] Implementar: quitar el separador de miles, cambiar el decimal por `.` y aplicar `pd.to_numeric(errors="coerce")`. El porcentaje de fallos se calcula sobre los valores no nulos.
- [ ] PASA. Marcar T01-10. Commit `feat(normalizacion): decimales con coma y miles declarados`.

### Task 9: Exclusión de columnas (T01-12)

**Files:** `src/ia5/exclusion.py`, `tests/test_exclusion.py`.

**Interfaces:**
- Produces (contrato): `PATRONES_NOMBRE_DEFECTO`, `columnas_a_excluir(df, familia, patrones) -> list[dict]`, `comprobar_contenido(df, umbral) -> None`, `texto_tiene_dato_personal(texto) -> bool`.
- Produces (nuevo): `class ErrorIdentificador(Exception)` con el atributo `columna`.
- Los patrones son regex por token sobre `clave_canonica(nombre).lower()`, de la forma `(^|_)ruc(_|$)`, `(^|_)nombres?(_|$)`, `(^|_)apellidos?(_|$)`, `(^|_)razon_social(_|$)`, `(^|_)cedula(_|$)` e `(^|_)identificacion(_|$)`. Se suman los de `patrones_nombre_sensible` de la configuración.

- [ ] Pruebas que fallan:
  - `test_por_lista`: una columna de `columnas_excluidas` da `{"nombre_original": ..., "motivo": "lista"}`.
  - `test_por_patron`: `RUC`, `Cédula`, `Razón social` y `NOMBRE` dan motivo `patron_nombre`.
  - `test_patron_por_token` (Review Focus 5).
  - `test_permitida`: `NOMBRE` en `columnas_permitidas` con un motivo no se excluye.
  - `test_contenido_10_y_13`: una columna `X` con más del 5 % de valores `0912345678` (o de 13 dígitos, o un correo) lanza `ErrorIdentificador` con `umbral=0.05`. Con valores de 8 dígitos no lanza.
  - `test_error_identificador_sin_valores` (Review Focus 4): `"0912345678" not in str(e)` y `e.columna == "X"`.
  - `test_texto_dato_personal`: `"llamar a 0912345678"` da `True`; `"a@b.ec"` da `True`; `"año 2023"` da `False`.
- [ ] `.venv/Scripts/python -m pytest tests/test_exclusion.py -q` FALLA.
- [ ] Implementar. El contenido se compara con una coincidencia completa del valor recortado: `^\d{10}$`, `^\d{13}$` o una regex de correo. La proporción se calcula sobre los valores no nulos.
- [ ] PASA. Marcar T01-12. Commit `feat(exclusion): exclusión por lista, patrón de nombre y contenido`.

### Task 10: Comando `normalize` (T01-13)

**Files:** `src/ia5/normalizacion.py`, `src/ia5/cli.py`, `tests/test_normalize_cli.py`, `tests/fixtures/FIXTURE_vehiculos.csv` (latin-1, `;`, 25 filas). El fixture incluye una columna `RUC`, `FECHA COMPRA (DD/MM/AAAA)`, `AVALÚO` con coma y `CANTÓN` con códigos `0101`.

**Interfaces:**
- Consumes: Tasks 2, 3, 5, 6, 7, 8 y 9.
- Produces (contrato): `normalizar_tabla(df, familia, archivo) -> (DataFrame, registro)` con `registro = {fechas, decimales, alias_aplicados, excluidas}`.
- Produces (nuevo):
  - `ruta_procesado(familia_id, archivo_id) -> Path`;
  - `ruta_registro(familia_id, archivo_id) -> Path` = `data/processed/<f>/<a>.registro.json`, que conserva el registro hasta `profile`;
  - `normalizar_familia(cfg, familia_id) -> Path`.
  - En el registro: `fechas[clave] = {formato_origen, n_fallos}`; `decimales[clave] = {decimal, miles, n_fallos}`. Las claves de `formato_fecha` y `columnas_decimales` en `sources.yaml` son claves canónicas.

- [ ] Pruebas que fallan, sobre el fixture en `tmp_path`:
  - `test_orden_y_salida`: el CSV procesado es UTF-8 con separador `,`. Sus cabeceras son canónicas; no tiene `RUC`; la fecha sale en ISO; `AVALUO` usa punto.
  - `test_registro`: el registro lista `RUC` en `excluidas` con motivo `patron_nombre` y `AVALÚO` en `alias_aplicados`.
  - `test_manual_registra_sha`: un archivo `descarga: manual` presente produce una entrada en el manifiesto con su SHA-256. Si falta, `main(["normalize", "--familia", f]) == 1` y el mensaje dice la ruta esperada.
  - `test_excluida_codigo_2`: `normalize` de una familia excluida devuelve 2.
  - `test_aborta_identificador`: con una columna retenida llena de cédulas, el resultado es 1 y no se escribe ningún archivo procesado.
- [ ] `.venv/Scripts/python -m pytest tests/test_normalize_cli.py -q` FALLA.
- [ ] Implementar `normalizar_tabla` en este orden: alias y clave canónica, exclusión por nombre, `comprobar_contenido` sobre las retenidas, fechas y decimales. Solo se normaliza el archivo principal. Se escribe con archivo temporal y renombrado.
- [ ] PASA. Marcar T01-13. Commit `feat(normalizacion): comando normalize de punta a punta`.

### Task 11: Diagnóstico H1 a H6 (T01-14)

**Files:** `src/ia5/normalizacion.py`, `src/ia5/cli.py`, `tests/test_diagnostico.py`, `tests/fixtures/FIXTURE_vn_2024.csv` y `FIXTURE_vn_2025.csv` (pocas filas cada uno, con el patrón de los hallazgos previos).

**Interfaces (nuevo):**
- `contar_corruptos(texto: str) -> int`: cuenta U+FFFD más los `?` que tienen una letra a ambos lados, como en `IMPORTACI?N`.
- `diagnosticar(cfg, familia_id="vehiculos_nuevos") -> dict` con el esquema de `diagnostico.json` de `design.md`.
- `canton_representacion` vale `codigo` si más del 95 % de los no nulos son dígitos, y `nombre` en otro caso. El 95 % es POR DECIDIR y va como constante en la configuración (`umbral_canton_codigo: 0.95`).
- `formato_fecha` se toma del formato declarado de cada archivo; si el sufijo de la cabecera (`(DD/MM/AAAA)`) lo contradice, se anota como evidencia.

- [ ] Pruebas que fallan:
  - `test_h1_cabeceras`: 2024 `PAÍS` y 2025 `PAIS` dan `confirmada`, y la evidencia nombra ambas.
  - `test_h2_codificacion`: latin-1 frente a utf-8 da `confirmada`.
  - `test_h4_canton`: código frente a nombre da `confirmada`.
  - `test_h5_enie`: el 2025 con `IMPORTACI?N` da `n_caracteres_corruptos > 0` y H5 `confirmada`.
  - `test_h6_ausente`: sin archivo 2026 da `no_concluyente`. Con 2026 se compara literalmente con 241.363 filas, latin-1 y 31,6 % de nulos en `COLOR_2`; cada parte va a la evidencia.
  - `test_cli_diagnostico`: `normalize --diagnostico --familia vehiculos_nuevos` escribe `data/profiles/vehiculos_nuevos/diagnostico.json` con `json.dumps(sort_keys=True, ensure_ascii=False, indent=2)`. Un año ausente de `data/raw/` no aparece en `anios` y se nombra en la evidencia.
- [ ] `.venv/Scripts/python -m pytest tests/test_diagnostico.py -q` FALLA.
- [ ] Implementar. El diagnóstico lee todos los archivos de la familia con `leer_csv` y no llama a `normalizar_fecha` ni aborta por contradicción: solo informa.
- [ ] PASA. Marcar T01-14. Commit `feat(normalizacion): diagnóstico de hipótesis H1 a H6`.

### Task 12: Tipo lógico y `es_codigo` (T01-16)

**Files:** `src/ia5/tipos.py`, `tests/test_tipos.py`.

**Interfaces:** Produces (contrato) `TIPOS_LOGICOS` y `asignar_tipo(serie, clave, familia, max_valores_unicos) -> (tipo_logico, tipo_origen, es_codigo)`. Los umbrales se leen de `familia["umbrales_tipo"]`, que inyecta la Task 3. La entrada es una serie `str` leída del CSV procesado.

- [ ] Pruebas que fallan. Cada una da la tripleta exacta, con los umbrales iniciales `20 / 0.05 / 0.05`:
  - `CANTON` en `columnas_codigo` con valores `21701` da `("categorico", "config", True)`.
  - `X` en `tipos_forzados: {X: texto_libre}` da `("texto_libre", "config", False)`.
  - `COD_ZONA` sin declarar, con enteros y cardinalidad relativa ≤ 0.05, da `("categorico", "heuristica", True)`.
  - ISO `2025-01-02` y similares dan `("fecha", "heuristica", False)`.
  - `NATURAL/JURIDICA` da `booleano`.
  - Enteros `1..10` da `numerico_discreto`.
  - 1.000 floats distintos da `numerico_continuo`.
  - 30 textos distintos con `max_valores_unicos=50` dan `categorico`; 60 textos distintos dan `texto_libre`.
  - 100 % NA da `("texto_libre", "heuristica", False)`, decisión documentada en la prueba.
- [ ] `.venv/Scripts/python -m pytest tests/test_tipos.py -q` FALLA.
- [ ] Implementar en el orden de la tabla de `design.md`. La heurística de código va justo después de `columnas_codigo`: un token `cod`, `codigo`, `canton` o `id` en la clave, todos los valores enteros y una cardinalidad relativa (`n_unicos / n_no_nulos`) ≤ `max_cardinalidad_rel_codigo`. Discreto: numérico y (`n_unicos ≤ max_unicos_discreto`, o enteros con cardinalidad relativa ≤ `max_cardinalidad_rel_discreto`).
- [ ] PASA. Marcar T01-16. Commit `feat(tipos): tipo lógico con configuración primero y heurística después`.

### Task 13: Perfil de verdad determinista (T01-18)

**Files:** `src/ia5/perfilado.py`, `tests/test_perfilado.py`, `tests/fixtures/FIXTURE_tabla_juguete.csv` (10 filas: `MONTO` 1 a 10, `CANTON` código, `FECHA` ISO, `OBS` texto, `VACIA` 100 % nula).

**Interfaces:**
- Consumes: `asignar_tipo` y `unidad_confirmada`.
- Produces (contrato): `perfilar(df, familia, archivo, units, sha256, registro) -> dict`, `dumps_determinista(obj) -> str`, `ruta_perfil`, `cargar_perfil(familia_id, archivo_id=None)` y `columna_perfil(perfil, clave)`.
- Decisiones:
  - `cardinalidad_rel = n_unicos / n_no_nulos` (0 si todos son nulos);
  - `desv` con `ddof=1`;
  - cuantiles con interpolación lineal de pandas;
  - `valores_unicos` ordenados por frecuencia descendente y luego por valor;
  - `texto` solo para `texto_libre`;
  - `numerico` solo para tipos `numerico_*`;
  - la `columna_temporal_principal` viene de la familia.

- [ ] Pruebas que fallan:
  - `test_estadisticos`: `MONTO` da `min 1`, `max 10`, `media 5.5`, `mediana 5.5`, `desv 3.02765` (redondeada a 6 decimales: `3.02765`), `p05 1.45`, `p95 9.55`, `n_filas 10`, `pct_nulos 0.0`.
  - `test_codigo_no_numerico`: `CANTON` da `es_codigo True`, `numerico None` y `valores_unicos` con sus frecuencias.
  - `test_fecha`: `fecha.min` y `fecha.max` en ISO, con `formato_origen` tomado del registro.
  - `test_columna_vacia`: `VACIA` da `n_unicos 0` y estadísticos `None`. Además `json.loads(dumps_determinista(p), parse_constant=lambda c: pytest.fail(c))` no falla, porque no hay NaN.
  - `test_unicos_acotados`: una columna en `columnas_codigo` (categórica por config, así la cota se prueba en el camino que guarda lista) con `max_valores_unicos=3` y 4 valores da `valores_unicos None` y `valores_unicos_completos False`. Una columna `texto_libre` nunca tiene lista.
  - `test_unidad`: con `AVALUO` confirmada da `"USD"`; si no está confirmada, `None`.
  - `test_determinismo`: dos llamadas dan `dumps_determinista` idénticos byte a byte, y la salida termina en `\n`.
  - `test_perfil_archivo_grande_sin_muestreo` (Review Focus 1).
  - `test_cargar_perfil_y_columna`: tras escribir un perfil en `tmp_path`, `cargar_perfil(f, a)` lo devuelve igual y `columna_perfil(p, "NO_EXISTE")` lanza `KeyError` que nombra la clave.
- [ ] `.venv/Scripts/python -m pytest tests/test_perfilado.py -q` FALLA.
- [ ] Implementar. El redondeo es recursivo: todo float pasa a `round(x, 6)`, y `NaN` e `inf` pasan a `None`. Los tipos numpy se convierten a tipos nativos.
- [ ] PASA. Marcar T01-18. Commit `feat(perfilado): perfil de verdad completo y determinista`.

### Task 14: Muestra de 20 filas (T01-21)

**Files:** `src/ia5/muestreo.py`, `tests/test_muestreo.py`.

**Interfaces:** Produces (contrato) `tomar_muestra(df, n=20, semilla=SEMILLA) -> DataFrame`. Produces (nuevo) `ruta_muestra(familia_id, archivo_id) -> Path`. Algoritmo: `df.sample(n=min(n, len(df)), random_state=rng(semilla)).sort_index()`.

- [ ] Pruebas que fallan:
  - `test_misma_semilla`: dos llamadas sobre una tabla de 100 filas dan los mismos índices.
  - `test_semilla_distinta`: semillas 42 y 43 dan índices distintos.
  - `test_20_filas`: el resultado tiene 20 filas.
  - `test_tabla_corta`: 7 filas dan 7 filas.
  - `test_toda_la_tabla`: con 1.000 filas, el índice máximo elegido es mayor que 500, para descartar que se tome solo la cabeza.
- [ ] `.venv/Scripts/python -m pytest tests/test_muestreo.py -q` FALLA.
- [ ] Implementar y comprobar que PASA. Marcar T01-21. Commit `feat(muestreo): muestra de 20 filas con semilla 42`.

### Task 15: Comando `profile`, resumen del corpus y similitud (T01-22)

**Files:** `src/ia5/corpus.py`, `src/ia5/cli.py`, `tests/test_corpus.py` y `tests/test_profile_cli.py` (de punta a punta con `FIXTURE_vehiculos.csv`).

**Interfaces (nuevo, módulo `corpus`):**
- `jaccard(a: set[str], b: set[str]) -> float` (0.0 si ambos están vacíos).
- `advertencias_similitud(cabeceras: dict[str, set[str]], umbral: float) -> list[str]`.
- `resumen_corpus(cfg: dict, perfiles: dict[str, dict]) -> dict` con el esquema de `design.md`.
- `perfilar_familia(cfg, familia_id, units) -> dict`: lee el procesado y el registro, perfila y escribe el perfil y la muestra.
- Columna descriptible: retenida, con tipo lógico soportado y `n_unicos > 0`.

- [ ] Pruebas que fallan:
  - `test_jaccard`: `{A,B,C}` frente a `{A,B,D}` da `0.5`; con `umbral=0.5` hay una advertencia que nombra ambas familias, y con `0.6` ninguna.
  - `test_resumen`: dos perfiles fixture de 3 y 2 columnas dan `n_familias 2` y `n_columnas_descriptibles 5`. Hay advertencias que contienen `15` y `150`, y `excluidas_por_motivo` cuenta `patron_nombre`.
  - `test_licencia_fuera`: una familia con `POR VERIFICAR` no produce perfil; su motivo se imprime y figura en `advertencias`.
  - `test_fecha_verificacion_pendiente`: una familia admitida con `fecha_verificacion: null` produce perfil y una advertencia `licencia sin confirmar por una persona`.
  - `test_profile_escribe`: tras `normalize` y `profile` existen el perfil JSON y la muestra CSV (UTF-8, 20 filas, cabecera con claves, sin `RUC`). Un segundo `profile` deja el JSON idéntico byte a byte.
  - `test_codigo_conserva_ceros` (Review Focus 3) y `test_sin_fuga_de_excluidas` (Review Focus 4).
- [ ] `.venv/Scripts/python -m pytest tests/test_corpus.py tests/test_profile_cli.py -q` FALLA.
- [ ] Implementar. `profile` recorre `familias_admitidas` y lee el procesado con `leer_csv(ruta, "utf-8", ",")`, de modo que todo es `str` y los ceros se conservan. `sha256_origen` sale del manifiesto. `--resumen` escribe `resumen_corpus.json` e imprime las advertencias.
- [ ] PASA. Ejecutar la batería de la spec: `.venv/Scripts/python -m pytest tests -q -k "normalizacion or exclusion or perfilado or muestreo or sources or corpus"`. Marcar T01-22. Commit `feat(corpus): comando profile, resumen del corpus y similitud de familias`.

### Task 16: Ejecución real y versionado (T01-24, parte de agente de T01-07)

**Files:** `data/profiles/**`, `data/samples/**`, `data/profiles/manifiesto_fuentes.json`, `docs/hallazgos_datos.md`, `tests/test_versionado.py`.

- [ ] Prueba de regresión `test_versionado`: `git check-ignore -q <ruta>`, llamado una vez por ruta, devuelve 0 para `data/raw/x` y para `data/processed/x`, y 1 para `data/profiles/x.json` y para `data/samples/x.csv`. Se salta si `git` no está en PATH. `.gitignore` ya cubre las rutas, así que puede pasar a la primera.
- [ ] Ejecutar `.venv/Scripts/python -m ia5 download`, después `normalize` para cada familia admitida y después `normalize --diagnostico --familia vehiculos_nuevos`. Si una fuente automática falla dos veces, pedir al usuario la descarga manual a `data/raw/<familia_id>/`. Si `normalize` aborta (fecha, decimal o identificador), NO cambiar la tolerancia ni el umbral para que pase: anotar el caso en `hallazgos_datos.md` y dejarlo para T01-17.
- [ ] Ejecutar `profile` y `profile --resumen`. Copiar a `hallazgos_datos.md` los conteos tal como salen de `resumen_corpus.json`, aunque no lleguen a 15 y 150.
- [ ] `git status --short data/` muestra solo `profiles/` y `samples/`. Marcar T01-24. Commit `data: perfiles, muestras y manifiesto de fuentes`.

---

## Tareas humanas (no las ejecuta un agente)

| Tarea | Qué hace la persona | Qué deja preparado el agente |
|---|---|---|
| Licencias (resto de T01-03 y T01-04) | Leer la licencia en la página, confirmarla y llenar `fecha_verificacion` por familia | Texto y URL de licencia copiados en `sources.yaml`; advertencia `licencia sin confirmar` en el resumen |
| T01-07 (parcial) | Descargar a mano las fuentes que fallaron dos veces y ponerlas en `data/raw/<familia_id>/` | Lista de fuentes fallidas en `hallazgos_datos.md`; `descarga: manual` en `sources.yaml`; `normalize` registra su SHA-256 |
| T01-15 | Leer `diagnostico.json`, registrar en `hallazgos_datos.md` qué hipótesis se confirman o refutan y ajustar `sources.yaml` | `diagnostico.json` generado; hallazgos previos de 2025 y 2026 ya anotados |
| T01-17 | Revisar las columnas con `tipo_origen = heuristica` o `es_codigo`, las exclusiones y permisos (por ejemplo `NOMBRE_CANTON` si aparece) y la columna temporal. Fijar los umbrales `# POR DECIDIR` y los formatos de fecha marcados POR VERIFICAR | Valores iniciales en la configuración; casos abortados anotados en `hallazgos_datos.md` |
| T01-19 | Confirmar en el diccionario XLSX la unidad de cada columna de magnitud, con archivo, hoja y referencia, o marcar `no_documentada` | `units.yaml` con todas las columnas de magnitud en `POR VERIFICAR` y la URL del diccionario |
| T01-23 | Recalcular con hoja de cálculo una muestra de columnas de al menos 3 familias (el tamaño es POR DECIDIR) y anotar coincidencias y diferencias | Perfiles versionados y `n_filas` para contrastar |

## Dudas abiertas para el usuario

1. **H5 y el archivo principal.** En 2025 la Ñ se perdió como `?` literal (`IMPORTACI?N`), no como U+FFFD. DAT-007 no lo detecta y esos valores pasan tal cual a `valores_unicos`. El plan lo conserva (es la verdad del archivo) y solo lo cuenta en el diagnóstico.
2. **(Resuelta: una familia por tabla CSV de SERCOP.)** **La meta no cuadra en la spec.** `datos.md` lista 13 familias SRI además de Vehículos Nuevos y la tabla de riesgos dice «otras 12». ¿Cuentan las tablas de SERCOP como familias distintas (esquemas distintos) o solo una?
3. **¿Debe `fecha_verificacion: null` bloquear la admisión al corpus?** El contrato solo bloquea por licencia vacía o `POR VERIFICAR`. El plan solo advierte.
