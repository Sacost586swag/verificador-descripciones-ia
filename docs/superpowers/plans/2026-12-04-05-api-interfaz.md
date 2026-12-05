# Plan de implementación: Spec 05, API e interfaz

> Para quien ejecute: usar `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Cada tarea sigue TDD (`superpowers:test-driven-development`): prueba roja, código mínimo, prueba verde, commit. Al cerrar cada tarea se marca su casilla en `.kiro/specs/05-api-interfaz/tasks.md`.

**Goal:** API FastAPI local y web React con tres vistas (Verificar, Resultados, Anotar) que exponen el verificador del proyecto sin inventar números, sin claves ni red, con anotación ciega.

**Architecture:** La API es un envoltorio fino sobre `src/ia5/` (un archivo de rutas por grupo, esquemas pydantic, almacén en memoria con TTL). Toda la lógica de verificación vive en `ia5.prediccion.verificar`, compartida con `python -m ia5 predict`. La web (`web/`) consume `/api` con un cliente tipado; en desarrollo Vite hace de proxy, en la demo FastAPI sirve `web/dist`.

**Tech Stack:** Python 3.12, FastAPI, uvicorn, python-multipart, pydantic, pytest + `TestClient` (httpx). React, Vite, TypeScript estricto, Tailwind. Pruebas web: Vitest + Testing Library + jsdom (ver Global Constraints: requieren aprobación).

**Spec:** `.kiro/specs/05-api-interfaz/{requirements,design,tasks}.md`. Steering: `frontend.md`, `tech.md`, `integridad-academica.md`, `alcance.md`. Nombres obligatorios: `docs/superpowers/plans/00-contratos.md`.

## Global Constraints

1. **Dependencias fuera de `tech.md`.** Vitest, `@testing-library/react`, `@testing-library/user-event`, `@testing-library/jest-dom` y `jsdom` no figuran en `tech.md`. Antes de instalarlas, se pide aprobación explícita al usuario y se anota la decisión en `docs/trazabilidad.md` (T05-09 cierra el POR CONFIRMAR). Igual para cualquier librería de animación (GSAP, Framer Motion) o de gráficos: por defecto no se instala; la animación se hace con transiciones CSS de Tailwind. Si el usuario no aprueba, la tarea se detiene y se informa.
2. **Red y host.** La API escucha solo en `127.0.0.1`. CORS con lista exacta de orígenes de Vite (`http://127.0.0.1:5173`, `http://localhost:5173`), sin comodines ni regex. Sin autenticación.
3. **Nada sensible en respuestas.** Ninguna respuesta contiene claves, valores de `.env`, rutas absolutas ni trazas. Los 500 devuelven un mensaje genérico en español; el detalle va al log local.
4. **Integridad.** La API no escribe en `reports/`, `models/` ni `descriptions.jsonl`. Solo escribe la hoja del anotador. Ningún componente muestra números que no vengan de la API. Los datos `fixture` llevan el banner «EJEMPLO DE PRUEBA» y nunca aparecen en Resultados.
5. **CSV subidos** viven solo en memoria (TTL `ttl_perfil_min`), nunca en disco ni en `localStorage`, y nunca se envían a un modelo externo.
6. **Pruebas sin red ni claves.** Las pruebas Python usan `monkeypatch.chdir(tmp_path)` y fixtures `tests/fixtures/FIXTURE_*` con `datos_origen: "fixture"`. Las pruebas web simulan `fetch`; nunca usan datos de `reports/`.
7. **Código** en español, ASCII, `snake_case` en Python y `camelCase` en TS. Textos de interfaz en español. TS con `"strict": true` y `noUncheckedIndexedAccess`.
8. **Python** vía `.venv/Scripts/python`. Commits solo si el directorio es repositorio git; si no lo es, se omite el commit y se avisa.

## Review Focus

Cinco fallos que las pruebas del spec no cubren. Cada uno tiene su prueba en la tarea dueña.

1. **Recorrido de ruta con `anotador`.** `anotador` se usa para formar `data/annotations/hojas/<anotador>.csv`; un valor como `../../reports/x` escribiría fuera. Prueba en Task 7: `anotador` con `..`, `/`, `\` o vacío da 422 y no crea archivos (`^[a-z0-9_]{1,40}$`).
2. **Offsets Python frente a UTF-16.** Python cuenta puntos de código; `String.slice` de JS cuenta unidades UTF-16. Un carácter fuera del plano básico (p. ej. «𝟙» o un emoji) antes del fragmento desplaza el resaltado. Prueba en Task 12: `FragmentoResaltado` con un carácter astral antes del fragmento resalta el texto exacto (se indexa con `Array.from`).
3. **Fila normalizada `null` mostrada como 0 o `NaN`.** El esquema 04 informa `null` cuando una fila suma 0. Prueba en Task 13: la celda muestra «—» con `aria-label` «sin datos en esta fila», nunca «0» ni «NaN».
4. **Origen CORS parecido.** Un `allow_origin_regex` o un `startswith` aceptaría `http://localhost:5173.evil.test`. Prueba en Task 2: la petición con ese origen no recibe `access-control-allow-origin`.
5. **Perfiles expirados que no se liberan.** Un almacén que solo comprueba TTL al leer acumula CSV en memoria. Prueba en Task 3: con reloj inyectado, tras el TTL `purgar()` devuelve el número de perfiles borrados, `len(almacen) == 0` y la ruta da 404.

---

### Task 1: Núcleo de predicción y comando `predict` (T05-01)

**Files:** crear `src/ia5/prediccion.py`, `tests/test_prediccion.py`, `tests/fixtures/FIXTURE_modelo/` (pipeline mínimo entrenado en la prueba con `tmp_path`); modificar `src/ia5/cli.py`.

**Interfaces:**
- `VERIFICADORES: tuple[str, ...] = ("mejor", "arbol_decision", "random_forest", "reglas")`
- `class ErrorModeloAusente(Exception)` (mensaje: «Entrene los modelos con `python -m ia5 train`»).
- `class ErrorVersionModelo(Exception)` (envuelve el aborto de `cargar_modelo` por versión de scikit-learn).
- `verificar(perfil: dict, columna: str, descripcion: str, verificador: str = "mejor", unidad: dict | None = None) -> dict` con claves exactas `etiqueta, probabilidad, umbral, verificador, reglas, features, advertencias, datos_origen` (contrato). `reglas` = salida de `ia5.reglas.evaluar_reglas`; `features` = `ia5.rasgos.calcular_rasgos`; `verificador` devuelve el nombre resuelto (`mejor` se resuelve con `models/mejor_modelo.json`). Con `reglas`: `probabilidad = None`, `umbral = None`, `etiqueta = veredicto(...)`. Con modelo: probabilidad de `con_error` y `etiqueta = con_error` si `probabilidad >= umbral` (umbral de `models/metadatos.json`). `unidad is None` y regla UNIDADES no evaluable añade «unidad no confirmada» a `advertencias`. `datos_origen = "fixture"` si el perfil o los metadatos del modelo lo son; si no, `"real"`.
- CLI: `python -m ia5 predict --familia F [--archivo A] --columna C (--descripcion TEXTO | --id-descripcion ID) [--verificador mejor]` imprime `dumps_determinista(verificar(...))`; salida 1 en error de datos.

**Pasos:**
- [ ] Prueba roja: `verificar` con perfil y descripción `FIXTURE_` y `verificador="reglas"` devuelve las 8 claves, `probabilidad is None`, y `etiqueta == veredicto(reglas)`.
- [ ] Prueba roja: con un modelo entrenado en `tmp_path` (y `models/metadatos.json` de prueba), la etiqueta respeta el umbral en ambos lados (probabilidad justo bajo y justo sobre).
- [ ] Prueba roja: sin `models/` lanza `ErrorModeloAusente`; verificador desconocido lanza `ValueError`.
- [ ] Prueba roja: `predict` por CLI produce exactamente el mismo JSON que `verificar` (comparación de dict).
- [ ] Implementar reutilizando `evaluar_reglas`, `veredicto`, `calcular_rasgos`, `cargar_modelo`, `cargar_reglas`, `unidad_confirmada`. Sin lógica de reglas nueva.
- [ ] Verde: `.venv/Scripts/python -m pytest tests/test_prediccion.py -q`
- [ ] Marcar T05-01 en `tasks.md`. Commit: `feat(prediccion): nucleo verificar compartido y comando predict`.

### Task 2: Aplicación FastAPI, salud, CORS y errores (T05-02)

**Files:** crear `src/ia5/api/__init__.py`, `src/ia5/api/app.py`, `src/ia5/api/__main__.py`, `src/ia5/api/errores.py`, `configs/api.yaml`, `tests/api/conftest.py`, `tests/api/test_seguridad.py`; modificar `src/ia5/config.py`.

**Interfaces:**
- `ia5.config.cargar_api(ruta: Path = Path("configs/api.yaml")) -> dict` con `puerto: int`, `tamano_max_mb: float`, `ttl_perfil_min: float`, `origenes_cors: list[str]`; valida que cada origen sea `http://127.0.0.1:<p>` o `http://localhost:<p>`.
- `crear_app(cfg: dict | None = None, reloj: Callable[[], float] = time.monotonic) -> FastAPI` (inyecta `AlmacenPerfiles` en `app.state.almacen`).
- `class ErrorApi(Exception): __init__(self, estado: int, mensaje: str)`; manejadores devuelven `{"detalle": str}` para `ErrorApi`, `RequestValidationError` (422, campo en español) y `Exception` (500 «Error interno; revise el log local»).
- `GET /api/salud` → `{version, modelos, hay_metricas, generacion_disponible, datos_origen}`; `generacion_disponible` es bool calculado sin devolver la clave.
- `python -m ia5.api` → `uvicorn.run(crear_app(), host="127.0.0.1", port=cfg["puerto"])`; host no configurable.
- Fixture de pruebas `cliente(tmp_path, monkeypatch) -> TestClient` con `chdir(tmp_path)` y `OPENROUTER_API_KEY` borrada.

**Pasos:**
- [ ] Prueba roja: `salud` responde las 5 claves; con `OPENROUTER_API_KEY=sk-FIXTURE-secreto` el texto de la respuesta no contiene `sk-FIXTURE`.
- [ ] Prueba roja: CORS permite `http://localhost:5173` y no devuelve cabecera para `http://evil.test` ni para `http://localhost:5173.evil.test` (Review Focus 4).
- [ ] Prueba roja: una ruta de prueba que lanza `RuntimeError("C:\\Users\\x\\secreto")` da 500 con mensaje genérico, sin `C:\` ni `Traceback`.
- [ ] Prueba roja: `__main__` llama a uvicorn con `host="127.0.0.1"` (monkeypatch de `uvicorn.run`).
- [ ] Implementar con `CORSMiddleware(allow_origins=cfg["origenes_cors"])`, sin `allow_origin_regex`.
- [ ] Verde: `.venv/Scripts/python -m pytest tests/api/test_seguridad.py -q`
- [ ] Marcar T05-02. Commit: `feat(api): app local con salud, CORS restringido y errores en espanol`.

### Task 3: Perfil subido, corpus, columnas y almacén con TTL (T05-03)

**Files:** crear `src/ia5/api/almacen.py`, `src/ia5/api/esquemas.py`, `src/ia5/api/rutas/perfil.py`, `src/ia5/api/rutas/corpus.py`, `tests/api/test_perfil.py`, `tests/fixtures/FIXTURE_subida.csv`.

**Interfaces:**
- `class AlmacenPerfiles: __init__(self, ttl_s: float, reloj: Callable[[], float])`; `guardar(self, perfil: dict) -> str` (`secrets.token_hex(16)`); `obtener(self, perfil_id: str) -> dict` (lanza `KeyError`; purga antes); `purgar(self) -> int`; `__len__`.
- `perfil_subido(contenido: bytes, formato_fecha: str = "DD/MM/AAAA", separador_decimal: str = ",", columna_temporal: str | None = None) -> dict` en `rutas/perfil.py`: decodifica (charset-normalizer), `leer_csv`, `columnas_a_excluir` con `PATRONES_NOMBRE_DEFECTO`, `normalizar_tabla`, `perfilar(..., units={}, ...)` sobre el archivo completo. `datos_origen = "real"` salvo que el nombre empiece por `FIXTURE_`.
- `resolver_perfil(app, perfil_id: str | None, familia_id: str | None, archivo_id: str | None = None) -> dict` (compartida por verificar, generar y columnas; `perfil_id` con prefijo `corpus:` carga `cargar_perfil`).
- Esquemas: `ColumnaResumen{clave, nombre_original, tipo_logico, es_codigo, pct_nulos, n_unicos}`, `RespuestaPerfil{perfil_id, n_filas, n_columnas, columnas: list[ColumnaResumen], excluidas: list[{nombre_original, motivo}]}`, `TablaCorpus{familia_id, archivo_id, n_filas, n_columnas}`.
- `POST /api/perfil` (multipart `archivo`, `formato_fecha?`, `separador_decimal?`, `columna_temporal?`); `GET /api/corpus`; `GET /api/perfiles/{perfil_id}/columnas`.

**Pasos:**
- [ ] Pedir al usuario los valores de `tamano_max_mb` y `ttl_perfil_min` (propuesta para confirmar: 20 MB y 30 min). Escribirlos en `configs/api.yaml`. Mientras no haya respuesta: «POR DECIDIR» y la prueba usa valores pequeños inyectados.
- [ ] Prueba roja: subida válida devuelve `perfil_id`, conteos y columnas; columna `CEDULA` aparece en `excluidas` con motivo y sin valores.
- [ ] Prueba roja: fecha `31/12/2023` con `formato_fecha="MM/DD/AAAA"` da 422 con motivo y ejemplo; bytes no decodificables dan 422.
- [ ] Prueba roja: archivo mayor que el límite da 413 con el límite en el mensaje; la lectura se corta en `límite + 1` bytes.
- [ ] Prueba roja (Review Focus 5): reloj falso; tras el TTL, `purgar()` devuelve 1, `len == 0` y `/columnas` da 404 «El perfil expiró; vuelva a subir el archivo».
- [ ] Prueba roja: ningún archivo nuevo en `tmp_path` tras la subida (no se guarda en disco).
- [ ] Prueba roja: `GET /api/corpus` lista los perfiles de `data/profiles/` de prueba; `columna_temporal` inválida da 422.
- [ ] Implementar. La inferencia de columna temporal: si el usuario no la indica, se usa la primera columna `fecha` del perfil y se informa en la respuesta (cierra el POR VERIFICAR del spec).
- [ ] Verde: `.venv/Scripts/python -m pytest tests/api/test_perfil.py -q`
- [ ] Marcar T05-03. Commit: `feat(api): perfil subido en memoria con TTL, corpus y columnas`.

### Task 4: `POST /api/verificar` (T05-04)

**Files:** crear `src/ia5/api/rutas/verificar.py`, `tests/api/test_verificar.py`; modificar `src/ia5/api/esquemas.py`.

**Interfaces:**
- `PeticionVerificar{perfil_id: str | None, familia_id: str | None, archivo_id: str | None, columna: str, descripcion: str (1..5000), verificador: Literal["mejor","arbol_decision","random_forest","reglas"] = "mejor", unidad: str | None}`; exactamente uno de `perfil_id` / `familia_id` (422 si no).
- `Fragmento{texto, inicio, fin}`, `ResultadoRegla{tipo, regla_id, activada, evaluable, fragmentos, valor_citado, valor_esperado, explicacion}`, `RespuestaVerificar` con las 8 claves del contrato.
- La ruta solo llama a `resolver_perfil` y `ia5.prediccion.verificar`. `ErrorModeloAusente` → 503; `ErrorVersionModelo` → 500 con mensaje claro; columna inexistente → 404.

**Pasos:**
- [ ] Prueba roja: respuesta valida contra `RespuestaVerificar`; para cada fragmento `descripcion[inicio:fin] == texto`, incluida una descripción con tildes y dobles espacios (sin normalizar).
- [ ] Prueba roja: `reglas` da `probabilidad: null` y `umbral: null`; con perfil subido la regla UNIDADES es no evaluable y aparece «unidad no confirmada».
- [ ] Prueba roja: la respuesta es igual a `verificar(...)` llamada en Python y a la salida de `python -m ia5 predict` para el mismo caso.
- [ ] Prueba roja: sin modelos y `verificador="mejor"` da 503 con «python -m ia5 train».
- [ ] Implementar. Verde: `.venv/Scripts/python -m pytest tests/api/test_verificar.py -q`
- [ ] Marcar T05-04. Commit: `feat(api): endpoint verificar sobre prediccion compartida`.

### Task 5: Descripciones guardadas y generación (T05-05)

**Files:** crear `src/ia5/api/rutas/descripciones.py`, `tests/api/test_descripciones.py`, `tests/fixtures/FIXTURE_descriptions.jsonl`.

**Interfaces:**
- `GET /api/descripciones?familia_id=&columna=` → `list[{id_descripcion, modelo_alias, descripcion, datos_origen}]` desde `leer_descripciones()` filtrado por `estado == "ok"`; 404 si no hay ninguna.
- `PeticionGenerar{perfil_id | familia_id, columna, modelo_alias}` → `{descripcion, modelo_alias, modelo_id, fecha_utc, datos_origen}`. Usa el generador del spec 02 con importación diferida; nunca llama a `anadir_descripcion`.

**Pasos:**
- [ ] Prueba roja: con `FIXTURE_descriptions.jsonl` y sin claves, devuelve las tres descripciones con `datos_origen: "fixture"`.
- [ ] Prueba roja: generar sin claves da 503 con texto que sugiere «elija una descripción guardada»; el generador simulado que lanza error de red también da 503.
- [ ] Prueba roja: generar con cliente simulado no modifica `descriptions.jsonl` (hash antes y después).
- [ ] Prueba roja: generar con `perfil_id` de un CSV subido da 422 «solo con tablas del corpus» (ver duda D1).
- [ ] Implementar. Verde: `.venv/Scripts/python -m pytest tests/api/test_descripciones.py -q`
- [ ] Marcar T05-05. Commit: `feat(api): descripciones guardadas y generacion con 503 sin claves`.

### Task 6: `GET /api/metricas` (T05-06)

**Files:** crear `src/ia5/api/rutas/metricas.py`, `tests/api/test_metricas.py`.

**Interfaces:** `GET /api/metricas` → contenido de `reports/metrics.json` más `datos_origen` (`"real"` salvo que el archivo diga otra cosa). 404 `{"detalle": "Aún no hay métricas. Genérelas con: python -m ia5 evaluate"}`. Cualquier ruta dentro del JSON se devuelve relativa (`analisis_errores.ruta`).

**Pasos:**
- [ ] Prueba roja: sin archivo, 404 con el comando y sin números.
- [ ] Prueba roja: con un `metrics.json` de prueba escrito en `tmp_path/reports/`, la respuesta lo contiene y añade `datos_origen`; una ruta absoluta en `analisis_errores` sale relativa.
- [ ] Prueba roja: un archivo con `datos_origen: "fixture"` se devuelve rotulado como tal (la web lo bloquea en Task 15).
- [ ] Implementar. Verde: `.venv/Scripts/python -m pytest tests/api/test_metricas.py -q`
- [ ] Marcar T05-06. Commit: `feat(api): metricas con 404 informativo`.

### Task 7: Anotación ciega (T05-07)

**Files:** crear `src/ia5/api/rutas/anotacion.py`, `tests/api/test_anotacion.py`; modificar `src/ia5/api/esquemas.py`.

**Interfaces:**
- `CLAVES_ITEM_ANOTACION: frozenset[str] = frozenset({"id_item", "familia_id", "columna", "descripcion", "perfil_verdad", "progreso"})`.
- `ItemAnotacion` (pydantic, `extra="forbid"`) con esas claves; `perfil_verdad` = `resumen_perfil_verdad(perfil, columna)`; `progreso{hechos, total}`. Fin: `{terminado: true, progreso}`.
- `PeticionAnotacion{anotador, id_item, err_RANGO_FECHAS, err_UNIDADES, err_VALOR_INEXISTENTE, err_TIPO_COLUMNA, err_CIFRAS, otro_error: bool, fragmento_error: str, etiqueta: Literal["sin_error","con_error"], no_verificable: bool, duda: bool, notas: str}`.
- `ruta_hoja(anotador: str) -> Path` valida `^[a-z0-9_]{1,40}$` (422 si no) y devuelve `data/annotations/hojas/<anotador>.csv`.
- `POST /api/anotacion` → `validar_fila` (422 con el campo en conflicto) y `guardar_fila_atomica`; responde `{guardado: true, progreso}`.

**Pasos:**
- [ ] Prueba roja: las claves de `siguiente` son exactamente `CLAVES_ITEM_ANOTACION`; ninguna contiene `modelo`, `condicion`, `regla`, `feature` ni `x_`.
- [ ] Prueba roja: `etiqueta: sin_error` con `err_CIFRAS: true` da 422 que nombra el campo.
- [ ] Prueba roja: escritura atómica (falla simulada de `os.replace` deja la hoja original intacta); tras guardar, `siguiente` avanza y al final responde `terminado`.
- [ ] Prueba roja: hoja ausente da 404 con «python -m ia5 annotation-sheet».
- [ ] Prueba roja (Review Focus 1): `anotador` en `["../x", "a/b", "a\\b", "", "A B"]` da 422 y no crea archivos fuera de `hojas/`.
- [ ] Prueba roja: `id_item` inexistente en la hoja da 404 y no añade filas.
- [ ] Implementar. Verde: `.venv/Scripts/python -m pytest tests/api/test_anotacion.py -q`
- [ ] Marcar T05-07. Commit: `feat(api): anotacion ciega con escritura atomica`.

### Task 8: Revisión del conjunto de pruebas de la API (T05-08)

**Files:** modificar `tests/api/conftest.py`, `tests/api/test_seguridad.py`.

**Pasos:**
- [ ] Añadir en `conftest.py` un fixture `autouse` que bloquea sockets salientes (monkeypatch de `socket.socket.connect` que lanza error) y borra variables de claves.
- [ ] Prueba roja: recorrer todas las rutas de `app.routes` con peticiones válidas e inválidas de prueba y comprobar que ningún cuerpo contiene `sk-`, el valor de una clave simulada, `[A-Za-z]:[\\/]`, `/home/`, `/Users/` ni `Traceback`.
- [ ] Verde: `.venv/Scripts/python -m pytest tests/api -q`
- [ ] Marcar T05-08. Commit: `test(api): todo el conjunto sin red ni claves`.

### Task 9: Andamiaje web (T05-09)

**Files:** crear `web/package.json`, `web/vite.config.ts`, `web/tailwind.config.js`, `web/postcss.config.js`, `web/tsconfig.json`, `web/index.html`, `web/src/main.tsx`, `web/src/App.tsx`, `web/src/index.css`, `web/tests/setup.ts`, `web/tests/App.test.tsx`.

**Interfaces:** scripts npm `dev`, `build` (`tsc -b && vite build`), `typecheck` (`tsc --noEmit`), `test` (`vitest run`). `vite.config.ts`: `server.host = "127.0.0.1"`, `server.port = 5173`, `strictPort: true`, proxy `/api` → `http://127.0.0.1:8000`; bloque `test` con `environment: "jsdom"`. `App` con navegación de tres pestañas (Verificar, Resultados, Anotar) por `hash` (`#/verificar`…), sin router externo.

**Pasos:**
- [ ] Pedir aprobación al usuario para Vitest, Testing Library y jsdom (Global Constraints 1). Registrar la respuesta en `docs/trazabilidad.md` y quitar el POR CONFIRMAR de `tasks.md`.
- [ ] Prueba roja: `App` renderiza tres enlaces de navegación accesibles por rol `link` y cambia de vista con el hash.
- [ ] Implementar el andamiaje. Verde: `npm --prefix web test` y `npm --prefix web run build`.
- [ ] Marcar T05-09. Commit: `chore(web): andamiaje Vite React TS Tailwind con Vitest`.

### Task 10: Cliente API tipado y tipos (T05-10)

**Files:** crear `web/src/tipos/api.ts`, `web/src/api/cliente.ts`, `web/tests/cliente.test.ts`, `web/tests/tipos.test-d.ts`.

**Interfaces (`web/src/tipos/api.ts`):**
- `type Etiqueta = "sin_error" | "con_error"`; `type DatosOrigen = "real" | "fixture"`; `type Verificador = "mejor" | "arbol_decision" | "random_forest" | "reglas"`; `type TipoError = "RANGO_FECHAS" | "UNIDADES" | "VALOR_INEXISTENTE" | "TIPO_COLUMNA" | "CIFRAS"`.
- `interface Salud { version: string; modelos: Verificador[]; hay_metricas: boolean; generacion_disponible: boolean; datos_origen: DatosOrigen }`
- `interface ColumnaResumen { clave: string; nombre_original: string; tipo_logico: string; es_codigo: boolean; pct_nulos: number; n_unicos: number }`
- `interface RespuestaPerfil { perfil_id: string; n_filas: number; n_columnas: number; columnas: ColumnaResumen[]; excluidas: { nombre_original: string; motivo: string }[] }`
- `interface TablaCorpus { familia_id: string; archivo_id: string; n_filas: number; n_columnas: number }`
- `interface DescripcionGuardada { id_descripcion: string; modelo_alias: string; descripcion: string; datos_origen: DatosOrigen }`
- `interface Fragmento { texto: string; inicio: number; fin: number }`
- `interface ResultadoRegla { tipo: TipoError; regla_id: string; activada: boolean; evaluable: boolean; fragmentos: Fragmento[]; valor_citado: string | null; valor_esperado: string | null; explicacion: string }`
- `interface RespuestaVerificar { etiqueta: Etiqueta; probabilidad: number | null; umbral: number | null; verificador: string; reglas: ResultadoRegla[]; features: Record<string, number>; advertencias: string[]; datos_origen: DatosOrigen }`
- `interface Progreso { hechos: number; total: number }`; `interface ItemAnotacion { id_item: string; familia_id: string; columna: string; descripcion: string; perfil_verdad: string; progreso: Progreso }`; `type SiguienteAnotacion = ItemAnotacion | { terminado: true; progreso: Progreso }`; `const CLAVES_ITEM_ANOTACION = ["id_item","familia_id","columna","descripcion","perfil_verdad","progreso"] as const`.
- `interface PeticionAnotacion` con los campos del esquema Python (booleanos `err_*`, `otro_error`, `no_verificable`, `duda`; `fragmento_error`, `notas`, `anotador`, `id_item`: string; `etiqueta: Etiqueta`).
- `interface MatrizConfusion { etiquetas: [ "sin_error", "con_error" ]; absoluta: number[][]; normalizada: (number | null)[][] }`; `interface MetricasModelo { accuracy: number | null; por_clase: Record<Etiqueta, { precision: number | null; recall: number | null; f1: number | null; soporte: number }>; macro: { precision: number | null; recall: number | null; f1: number | null }; matriz: MatrizConfusion; ic95: Record<string, [number, number] | null>; indefinidas: string[] }`; `interface Metricas { meta: { parcial: boolean; generado_utc: string; cobertura_anotacion: number | null }; test: Record<string, MetricasModelo>; comparacion: Record<string, unknown> & { ml_supera_reglas?: boolean; ic_excluye_cero?: boolean }; tasas_error: Record<string, unknown>; reglas_por_tipo: Record<string, unknown>; datos_origen: DatosOrigen }` (los campos `unknown` se estrechan en Task 13 con guardas, nunca con `as`).

**Interfaces (`web/src/api/cliente.ts`):** `class ErrorApi extends Error { estado: number }`; `obtenerSalud(): Promise<Salud>`; `subirPerfil(archivo: File, opciones: { formatoFecha?: string; separadorDecimal?: string; columnaTemporal?: string }): Promise<RespuestaPerfil>`; `listarCorpus(): Promise<TablaCorpus[]>`; `listarColumnas(perfilId: string): Promise<ColumnaResumen[]>`; `listarDescripciones(familiaId: string, columna: string): Promise<DescripcionGuardada[]>`; `generarDescripcion(p: { perfil_id?: string; familia_id?: string; columna: string; modelo_alias: string }): Promise<{ descripcion: string; modelo_alias: string; modelo_id: string; fecha_utc: string; datos_origen: DatosOrigen }>`; `verificar(p: PeticionVerificar, senal?: AbortSignal): Promise<RespuestaVerificar>`; `obtenerMetricas(): Promise<{ tipo: "ok"; datos: Metricas } | { tipo: "vacio"; mensaje: string }>`; `siguienteAnotacion(anotador: string): Promise<SiguienteAnotacion>`; `guardarAnotacion(p: PeticionAnotacion): Promise<{ guardado: true; progreso: Progreso }>`.

**Pasos:**
- [ ] Prueba roja: con `fetch` simulado que responde 503 `{detalle: "..."}`, `verificar` lanza `ErrorApi` con ese texto y `estado 503`; una respuesta sin JSON da «No se pudo contactar con la API local».
- [ ] Prueba roja: `obtenerMetricas` con 404 devuelve `{tipo: "vacio", mensaje}` con el texto del servidor.
- [ ] Prueba de tipos (`expectTypeOf`): `keyof ItemAnotacion` es exactamente la unión de `CLAVES_ITEM_ANOTACION`.
- [ ] Implementar. Verde: `npm --prefix web run typecheck` y `npm --prefix web test -- cliente`.
- [ ] Marcar T05-10. Commit: `feat(web): cliente API tipado con errores en espanol`.

### Task 11: Dirección de diseño (T05-09a, previa a la UI; sin casilla propia en `tasks.md`)

Traza: INT-016, INT-009, MAT-16 (demo grabada). Solo produce `web/DESIGN.md` y los tokens; no construye vistas.

**Files:** crear `web/DESIGN.md`; modificar `web/tailwind.config.js`, `web/src/index.css` (variables CSS de tokens).

**Pasos:**
- [ ] Invocar la skill `ui-ux-pro-max` (herramienta Skill) con búsqueda `--design-system` para «herramienta de verificación de datos, panel analítico, español», y `--domain ux`, `--domain chart`, `--domain gsap` para accesibilidad, matriz y movimiento. Tomar solo lo verificado.
- [ ] Invocar la skill `impeccable` (modo Operate): ejecutar su `scripts/impeccable context`, leer `reference/craft-floor.md` y usar su formato de `DESIGN.md`. Si el lanzador falla, seguir su instrucción de lectura directa.
- [ ] Invocar la skill `design-taste-frontend` solo para sus reglas anti-plantilla y su comprobación en navegador. Sus reglas de sitios de marketing (una sección por pantalla, fotografías) no aplican a una herramienta; se anota en `DESIGN.md`.
- [ ] Buscar una skill GSAP y el MCP ReactBits. A la fecha del plan no hay skill GSAP independiente (solo presets dentro de `ui-ux-pro-max`) ni MCP ReactBits conectado: avisar al usuario y no sustituirlos por otra fuente. Cualquier librería de animación requiere su aprobación.
- [ ] Escribir `web/DESIGN.md` con: tokens de color (fondo, superficie, texto, acento, `con_error`, `sin_error`, foco) con pares de contraste AA medidos; escala tipográfica (cuerpo ≥ 16 px, números tabulares, legible en grabación 1080p); escala de espaciado; radios y bordes; estados de carga, vacío y error por vista; foco visible y orden de tabulación; regla de movimiento: solo la aparición del veredicto y el resaltado del fragmento, 150–250 ms, desactivado con `prefers-reduced-motion`. Paleta propia, sin copiar colores de mindcorpus.org; el listón de calidad es ese nivel premium.
- [ ] Llevar los tokens a `tailwind.config.js` y a variables CSS. Ningún componente usa hex directo.
- [ ] Prueba: script de comprobación de contraste (Vitest) que calcula la razón WCAG de cada par declarado en `DESIGN.md` y exige ≥ 4,5:1 (texto) y ≥ 3:1 (bordes y foco).
- [ ] Verde: `npm --prefix web test -- contraste`. Commit: `docs(web): direccion de diseno y tokens`.

### Task 12: Vista Verificar (T05-11)

**Files:** crear `web/src/vistas/Verificar.tsx`, `web/src/componentes/SelectorTabla.tsx`, `web/src/componentes/FragmentoResaltado.tsx`, `web/src/componentes/TablaFeatures.tsx`, `web/src/componentes/EstadoVacio.tsx`, `web/src/componentes/MensajeError.tsx`, `web/tests/FragmentoResaltado.test.tsx`, `web/tests/Verificar.test.tsx`.

**Interfaces:**
- `FragmentoResaltado(props: { descripcion: string; fragmentos: (Fragmento & { tipo: TipoError })[] }): JSX.Element` — indexa con `Array.from(descripcion)` (puntos de código, como Python); `<mark>` con texto del tipo legible por lector de pantalla; fragmentos solapados se unen; offsets fuera de rango se ignoran con aviso visible.
- `SelectorTabla(props: { onPerfil: (s: { perfilId: string; familiaId: string | null; columnas: ColumnaResumen[] }) => void }): JSX.Element` — pestañas «Subir CSV» (input `file`, formato de fecha, separador decimal) y «Tabla del corpus»; muestra columnas excluidas por nombre.
- `EstadoVacio(props: { titulo: string; mensaje: string; comando?: string })`; `MensajeError(props: { error: ErrorApi })` con `role="alert"`.
- `Verificar(): JSX.Element` — flujo del diseño: fuente, columna (tipo lógico y marca de código), descripción (textarea, guardadas de tres modelos, «Generar» deshabilitado con el motivo si `generacion_disponible` es falso), verificador, resultado (etiqueta, probabilidad, umbral, fragmentos, reglas activadas con valor citado y esperado, no evaluables, advertencias, features).

**Pasos:**
- [ ] Prueba roja: varios fragmentos y tildes resaltan el texto exacto; Review Focus 2: con «𝟙» antes del fragmento, el `<mark>` contiene exactamente `texto`.
- [ ] Prueba roja: con `generacion_disponible: false` el botón «Generar» está deshabilitado y el motivo es visible y asociado por `aria-describedby`.
- [ ] Prueba roja: 503 al generar muestra el mensaje del servidor y la vista sigue usable; 404 de perfil expirado muestra el mensaje y no borra la descripción escrita.
- [ ] Prueba roja: si se cambia de columna con una verificación en curso, la respuesta vieja no se muestra (`AbortController`).
- [ ] Prueba roja: `probabilidad: null` muestra «no aplica (reglas)», nunca «0»; `datos_origen: "fixture"` muestra `BannerEjemplo`.
- [ ] Prueba roja: todos los controles tienen `label` y se recorren con Tab.
- [ ] Implementar con los tokens de `DESIGN.md`; estado de carga en el botón y en el resultado.
- [ ] Verde: `npm --prefix web test -- FragmentoResaltado Verificar`.
- [ ] Marcar T05-11. Commit: `feat(web): vista Verificar con fragmentos resaltados`.

### Task 13: Vista Resultados (T05-12)

**Files:** crear `web/src/vistas/Resultados.tsx`, `web/src/componentes/MatrizConfusion.tsx`, `web/src/componentes/TablaMetricas.tsx`, `web/src/componentes/BarrasTasa.tsx`, `web/tests/MatrizConfusion.test.tsx`, `web/tests/Resultados.test.tsx`.

**Interfaces:**
- `MatrizConfusion(props: { matriz: MatrizConfusion; modo: "absoluta" | "normalizada" | "ambas"; titulo: string })` — `<table>` con `<caption>`, eje vertical «Etiqueta real (anotación manual)», eje horizontal «Etiqueta predicha», orden `sin_error`, `con_error`; número en cada celda; intensidad de color como canal secundario.
- `TablaMetricas(props: { modelos: Record<string, MetricasModelo> })` — por clase y macro, IC «[a; b]», `null` como «indefinida».
- `BarrasTasa(props: { titulo: string; datos: { etiqueta: string; valor: number; ic: [number, number] | null }[] })` — SVG simple, valor escrito junto a cada barra.
- `Resultados()` — selector de modelo, matriz (conmutador; ambas visibles desde `lg`), métricas, comparación contra mayoritaria y reglas con `ml_supera_reglas` e `ic_excluye_cero`, tasas por modelo y tipo, precisión y recall de reglas por tipo, aviso si `meta.parcial`.

**Pasos:**
- [ ] Prueba roja: ejes con los textos exactos; celdas absolutas y normalizadas con su número; orden de clases.
- [ ] Prueba roja (Review Focus 3): fila normalizada `null` muestra «—» con `aria-label` «sin datos en esta fila».
- [ ] Prueba roja: respuesta 404 muestra `EstadoVacio` con «python -m ia5 evaluate» y ninguna cifra (ningún dígito en la región principal salvo el comando).
- [ ] Prueba roja: la vista no importa ningún archivo de fixtures (prueba que inspecciona el código fuente de `Resultados.tsx` y sus componentes en busca de `FIXTURE` o `tests/`).
- [ ] Implementar. Verde: `npm --prefix web test -- MatrizConfusion Resultados`.
- [ ] Marcar T05-12. Commit: `feat(web): vista Resultados con matriz rotulada`.

### Task 14: Vista Anotar ciega (T05-13)

**Files:** crear `web/src/vistas/Anotar.tsx`, `web/src/componentes/FormularioAnotacion.tsx`, `web/tests/Anotar.test.tsx`.

**Interfaces:**
- `derivarEtiqueta(c: { err: Record<TipoError, boolean>; otro_error: boolean }): Etiqueta` — `con_error` si alguna casilla está marcada.
- `FormularioAnotacion(props: { item: ItemAnotacion; anotador: string; onGuardado: (p: Progreso) => void })` — casillas de los cinco tipos y `otro_error`, fragmento, etiqueta derivada de solo lectura, `no_verificable`, `duda`, notas, «Guardar y siguiente».
- `Anotar()` — campo de anotador (patrón `^[a-z0-9_]{1,40}$`, guardado en `localStorage` solo el nombre), tarjeta del ítem con `perfil_verdad`, barra de progreso con `role="progressbar"` y valores.

**Pasos:**
- [ ] Prueba roja: marcar `err_UNIDADES` cambia la etiqueta a `con_error`; desmarcar vuelve a `sin_error`; la etiqueta no es editable.
- [ ] Prueba roja: si la API (simulada) devolviera claves extra como `modelo_alias` o `reglas`, la vista no las muestra (solo renderiza `CLAVES_ITEM_ANOTACION`).
- [ ] Prueba roja: 422 al guardar muestra el campo en conflicto y conserva lo marcado; `terminado` muestra el estado final.
- [ ] Implementar. Verde: `npm --prefix web test -- Anotar`.
- [ ] Marcar T05-13. Commit: `feat(web): vista Anotar ciega con etiqueta derivada`.

### Task 15: Banner de ejemplo y bloqueo de `fixture` (T05-14)

**Files:** crear `web/src/componentes/BannerEjemplo.tsx`; modificar `web/src/App.tsx`, `web/src/vistas/Resultados.tsx`, `web/tests/Resultados.test.tsx`.

**Interfaces:** `BannerEjemplo(): JSX.Element` con el texto «EJEMPLO DE PRUEBA», `role="status"`, fijo y visible en 375 px. `App` lo muestra si `salud.datos_origen` o cualquier respuesta en pantalla es `fixture`.

**Pasos:**
- [ ] Prueba roja: `obtenerMetricas` con `datos_origen: "fixture"` hace que Resultados muestre `EstadoVacio` («Las métricas son de prueba y no se muestran») y ninguna matriz.
- [ ] Prueba roja: una descripción guardada `fixture` elegida en Verificar muestra el banner.
- [ ] Implementar. Verde: `npm --prefix web test -- Resultados`.
- [ ] Marcar T05-14. Commit: `feat(web): banner EJEMPLO DE PRUEBA y bloqueo en Resultados`.

### Task 16: Pruebas web restantes (T05-15)

**Files:** modificar `web/tests/`, `web/package.json`.

**Pasos:**
- [ ] Prueba roja: `fetch` real bloqueado en `setup.ts` (cualquier llamada no simulada falla la prueba).
- [ ] Completar pruebas de `EstadoVacio`, `MensajeError` y navegación por teclado entre pestañas.
- [ ] Verde: `npm --prefix web test` y `npm --prefix web run typecheck`.
- [ ] Marcar T05-15. Commit: `test(web): conjunto completo sin red`.

### Task 17: Servir `web/dist` y arranque único (T05-16)

**Files:** modificar `src/ia5/api/app.py`, `README.md`; crear `tests/api/test_estaticos.py`.

**Interfaces:** si existe `web/dist/index.html`, `crear_app` monta `StaticFiles(directory="web/dist", html=True)` en `/` después de las rutas `/api`; si no existe, `/` responde 404 con «Construya la interfaz: npm --prefix web run build». Las rutas `/api/*` desconocidas siguen dando 404 JSON, no `index.html`.

**Pasos:**
- [ ] Prueba roja: con un `web/dist/index.html` de prueba en `tmp_path`, `/` devuelve HTML y `/api/salud` sigue en JSON; `/api/noexiste` da 404 JSON.
- [ ] Implementar y documentar en `README.md` (`npm --prefix web run build`, luego `python -m ia5.api`).
- [ ] Verde: `.venv/Scripts/python -m pytest tests/api/test_estaticos.py -q`, `npm --prefix web run build`, arrancar y abrir `http://127.0.0.1:8000`.
- [ ] La casilla T05-16 se marca solo después de la Task 19. Commit: `feat(api): servir web/dist con arranque unico`.

### Task 18: Medir tiempo de verificación (T05-17)

**Files:** crear `docs/medidas_interfaz.md`.

**Pasos:**
- [ ] Con la API arrancada y una columna del corpus real, ejecutar tres veces `POST /api/verificar` (con `curl -w "%{time_total}"`) para `reglas` y para `mejor` si hay modelos.
- [ ] Registrar fecha, equipo, comando, columna y los tres tiempos medidos. Si no hay modelos o corpus, escribir «POR VERIFICAR» con la causa; no estimar.
- [ ] Marcar T05-17. Commit: `docs: medidas de tiempo de la interfaz`.

### Task 19: Revisión en navegador (cierre de T05-16)

**Files:** crear `docs/capturas_interfaz/` (capturas), modificar `web/` solo para corregir lo hallado.

**Pasos:**
- [ ] Cargar las herramientas de Claude in Chrome en una sola llamada ToolSearch (`tabs_context_mcp`, `tabs_create_mcp`, `navigate`, `computer`, `read_page`, `resize_window`, `read_console_messages`). Si el navegador no está conectado, avisar al usuario y no marcar T05-16.
- [ ] Abrir `http://127.0.0.1:8000` a 1440×900 y a 375×812. En cada ancho capturar: Verificar (vacía, cargando, resultado con fragmentos), Resultados (estado vacío o métricas reales), Anotar, y un error de API.
- [ ] Comprobar: sin desbordamiento horizontal en 375 px; foco visible al recorrer con Tab; banner visible si hay `fixture`; consola sin errores; textos legibles en una captura reducida a 1080p; movimiento solo en veredicto y resaltado.
- [ ] Corregir, repetir capturas, guardar en `docs/capturas_interfaz/` con nombre `<vista>_<ancho>.png`.
- [ ] Marcar T05-16 en `tasks.md`. Commit: `fix(web): ajustes de la revision en navegador`.

---

## Tareas [HUMANO]

### T05-18: Ensayo de la demo sin claves ni red

Lo hace una persona; ningún agente lo marca.

- [ ] Desactivar la red y vaciar las claves de `.env`.
- [ ] Subir un CSV, verificar una columna del corpus con una descripción real guardada, ver Resultados (o su estado vacío) y anotar un ítem.
- [ ] Anotar fallos y el guion en `docs/guion_demo.md`. Si aún no hay descripciones reales, la demo usa ejemplos con el banner «EJEMPLO DE PRUEBA».
- [ ] Confirmar o corregir los valores de `tamano_max_mb` y `ttl_perfil_min`.

## Dudas y contradicciones abiertas

- **D1.** El diseño dice «Los CSV subidos nunca llegan a un modelo externo» y a la vez «Generar solo opera con tablas del corpus o con un perfil subido tras la exclusión». El plan toma la opción más segura (solo corpus, 422 con perfil subido). Confirmar con el usuario.
- **D2.** INT-002 pide 422 para el tamaño; el diseño pide 413. El plan usa 413 (más específico).
- **D3.** No existe endpoint de columnas para tablas del corpus. El plan reutiliza `GET /api/perfiles/{perfil_id}/columnas` con `perfil_id = corpus:<familia_id>:<archivo_id>`, sin endpoint nuevo.
- **D4.** Las Tasks 11 y 19 no tienen casilla en `tasks.md`; añadirlas cambia el spec y lo aprueba el grupo (`alcance.md`).
- **D5.** El directorio no es repositorio git a la fecha del plan; los pasos de commit dependen de que se inicialice.
