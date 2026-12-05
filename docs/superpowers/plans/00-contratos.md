# Contratos compartidos entre planes (IA5)

Todos los planes usan estos nombres. Un plan que necesite algo nuevo lo añade en SU módulo, no cambia estos.
Rutas relativas al directorio de trabajo (`Path.cwd()`); las pruebas usan `monkeypatch.chdir(tmp_path)`.
Tipos: `dict` JSON-serializable salvo que se diga. Python 3.12, `.venv/Scripts/python`.

## Entorno
- `requirements.txt`: versiones `==`; `autoddg @ git+https://github.com/VIDA-NYU/AutoDDG@f286ac697bdb0a199eac1ce0778401f30341b4bb`, `openai==1.61.0`, `scikit-learn==1.6.1`; resto (pandas, numpy, scipy, joblib, matplotlib, fastapi, uvicorn, python-multipart, pydantic, pyyaml, python-dotenv, openpyxl, charset-normalizer, pytest, httpx) fijado con lo que resuelva pip junto a AutoDDG.
- `pyproject.toml` mínimo con paquete `src/ia5`; instalación `pip install -e .`.
- CLI: `python -m ia5 <subcomando>` con argparse; los 15 subcomandos del contrato. Código de salida 0 ok, 1 error de datos/validación, 2 fuente excluida.

## `ia5.azar`
- `SEMILLA: int = 42`
- `rng(semilla: int = SEMILLA) -> numpy.random.Generator`

## `ia5.config`
- `class ErrorConfig(Exception)` (mensaje con la ruta de la clave, p. ej. `familias[3].licencia`).
- `cargar_yaml(ruta: Path) -> dict`
- `cargar_sources(ruta=Path("configs/sources.yaml")) -> dict` (valida; lanza `ErrorConfig`)
- `validar_sources(cfg: dict) -> list[str]` (lista de errores; vacía = válido)
- `familias_admitidas(cfg) -> list[dict]` (no excluidas y con licencia distinta de vacía/`POR VERIFICAR`)
- `cargar_units(ruta=Path("configs/units.yaml")) -> dict[tuple[str,str], dict]` clave `(familia_id, columna)`
- `unidad_confirmada(units, familia_id, columna) -> dict | None` (solo si `estado == "confirmada"`: `{unidad, factor}`)
- `cargar_models`, `cargar_reglas`, `cargar_entrenamiento`, `cargar_split` → `dict` validados (cada plan añade su validador aquí).

## `ia5.normalizacion` (spec 01)
- `clave_canonica(nombre: str) -> str` (sin tildes, MAYÚSCULAS, espacios y signos a `_`, Ñ→N solo para la clave)
- `leer_csv(ruta: Path, codificacion: str, separador: str) -> pandas.DataFrame` (todo `str`, `keep_default_na=False`, vacíos → NA; U+FFFD → `ErrorLectura`)
- `normalizar_fecha(serie, formato: str, tolerancia: int) -> pandas.Series` (ISO `AAAA-MM-DD`; lanza `ErrorFecha` con ≤10 ejemplos)
- `normalizar_decimal(serie, decimal: str, miles: str|None, tolerancia: float) -> pandas.Series` (float; lanza `ErrorDecimal`)
- `normalizar_tabla(df, familia: dict, archivo: dict) -> tuple[DataFrame, dict]` devuelve tabla con claves canónicas y `registro = {fechas, decimales, alias_aplicados, excluidas}`
- Ruta de salida: `data/processed/<familia_id>/<archivo_id>.csv` (UTF-8).

## `ia5.exclusion`
- `PATRONES_NOMBRE_DEFECTO: list[str]` (ruc, cedula, identificacion, nombre, apellido, razon_social)
- `columnas_a_excluir(df, familia: dict, patrones: list[str]) -> list[dict]` → `[{nombre_original, motivo}]` (`lista`, `patron_nombre`)
- `comprobar_contenido(df, umbral: float) -> None` lanza `ErrorIdentificador(columna)` sin valores
- `texto_tiene_dato_personal(texto: str) -> bool` (10/13 dígitos seguidos, correo)

## `ia5.tipos`
- `TIPOS_LOGICOS = ("numerico_continuo","numerico_discreto","categorico","fecha","texto_libre","booleano")`
- `asignar_tipo(serie, clave: str, familia: dict, max_valores_unicos: int) -> tuple[str, str, bool]` → `(tipo_logico, tipo_origen, es_codigo)`

## `ia5.perfilado`
- `perfilar(df, familia: dict, archivo: dict, units: dict, sha256: str, registro: dict) -> dict` (esquema de spec 01 design)
- `dumps_determinista(obj) -> str` (`sort_keys=True`, `ensure_ascii=False`, floats redondeados a 6 decimales, `indent=2`)
- `ruta_perfil(familia_id, archivo_id) -> Path` = `data/profiles/<f>/<a>.json`
- `cargar_perfil(familia_id, archivo_id=None) -> dict` (sin `archivo_id`: el principal de sources)
- `columna_perfil(perfil: dict, clave: str) -> dict` (lanza `KeyError` claro)

## `ia5.muestreo`
- `tomar_muestra(df, n=20, semilla=SEMILLA) -> DataFrame`; ruta `data/samples/<f>/<a>_muestra.csv`

## `ia5.registro` (spec 02)
- `RUTA_DESCRIPCIONES = Path("data/descriptions/descriptions.jsonl")`
- `id_descripcion(familia_id, archivo_id, columna, modelo_alias, condicion) -> str` (16 hex de sha256)
- `leer_descripciones(ruta=RUTA_DESCRIPCIONES) -> list[dict]` (lanza `ErrorRegistro(linea)`)
- `anadir_descripcion(registro: dict, ruta=RUTA_DESCRIPCIONES) -> None` (append + flush + fsync)
- `descripciones_analisis(ruta=...) -> list[dict]` (`estado == "ok"` y `analisis is True`)

## `ia5.catalogo` (spec 03)
- `TIPOS_ERROR = ("RANGO_FECHAS","UNIDADES","VALOR_INEXISTENTE","TIPO_COLUMNA","CIFRAS")`
- `COLUMNAS_ERR = tuple(f"err_{t}" for t in TIPOS_ERROR)`

## `ia5.afirmaciones`
- `extraer_afirmaciones(texto: str, cfg_reglas: dict) -> list[dict]` cada una con `tipo` (`numero|fecha|valor_citado|unidad|tipo`), `texto`, `inicio`, `fin` y campos del diseño 03.

## `ia5.reglas`
- `evaluar_reglas(descripcion: str, perfil: dict, columna: str, unidad: dict|None, cfg_reglas: dict, plegar_enie: bool=False) -> list[dict]` (5 resultados mínimo, uno por tipo; esquema del diseño 03)
- `veredicto(resultados: list[dict]) -> str` (`con_error` si alguna `activada`)
- Salida CLI: `data/features/reglas.jsonl` con `{id_descripcion, resultados, veredicto}`

## `ia5.rasgos`
- `COLUMNAS_X: tuple[str, ...]` (orden fijo del diseño 03; `x_tipo_columna_<tipo>` en orden de `TIPOS_LOGICOS`)
- `COLUMNAS_META = ("id_descripcion","familia_id","columna_id","modelo_alias","datos_origen","sintetico")`
- `calcular_rasgos(descripcion: str, perfil: dict, columna: str, unidad: dict|None, cfg_reglas: dict) -> dict[str, float]` (solo `x_*`; llama a afirmaciones y reglas internamente)
- `columna_id = f"{familia_id}:{columna}"`

## `ia5.anotacion`
- `COLUMNAS_HOJA` (orden del diseño 03), `kappa_cohen(a: list[int], b: list[int]) -> float | None` (None = indefinido)
- `resumen_perfil_verdad(perfil: dict, columna: str) -> str` (lo usan hoja y API)
- `validar_fila(fila: dict) -> list[str]`; `guardar_fila_atomica(ruta_hoja: Path, fila: dict) -> None`

## `ia5.particion` / `ia5.entrenamiento` / `ia5.evaluacion` / `ia5.figuras` (spec 04)
- `cargar_conjunto(parcial: bool=False) -> pandas.DataFrame` (features ⋈ anotaciones_finales ⋈ reglas; guarda `datos_origen`)
- Etiqueta `y`: 1 = `con_error`.
- `models/metadatos.json`, `models/mejor_modelo.json`; `cargar_modelo(nombre) -> (pipeline, meta)` aborta si difiere `sklearn.__version__`.
- `reports/metrics.json` esquema del diseño 04.

## `ia5.prediccion` (spec 05)
- `verificar(perfil: dict, columna: str, descripcion: str, verificador: str = "mejor", unidad: dict|None = None) -> dict` con claves `etiqueta, probabilidad, umbral, verificador, reglas, features, advertencias, datos_origen`.

## Datos de prueba
- `tests/fixtures/FIXTURE_*`; todo registro de prueba lleva `datos_origen: "fixture"`.
- Ninguna prueba escribe en `reports/`, `models/` ni `data/annotations/` reales (usar `tmp_path`).
