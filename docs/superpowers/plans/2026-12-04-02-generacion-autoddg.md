# Plan de implementación: Spec 02, generación con AutoDDG

> **Para agentes:** ejecutar con `superpowers:subagent-driven-development` o `superpowers:executing-plans`. Pasos con casillas `- [ ]`. TDD estricto: prueba roja, código mínimo, prueba verde, commit.

**Goal:** generar en español, con AutoDDG fijado y tres modelos, una descripción por columna descriptible y modelo, registrada en `data/descriptions/descriptions.jsonl` con todo lo necesario para auditarla, sin que salga ningún dato personal y sin llamadas masivas no confirmadas.

**Architecture:** `ia5 generate` (CLI) llama a `generacion.py`. Este carga `models.yaml` (`config.py`) y `prompts_es.yaml` (`prompts_es.py`). Construye las entradas: muestra de spec 01 y perfil de AutoDDG en caché. Revisa datos personales. Crea una instancia de `AutoDDG` por modelo con el cliente de `clientes.py`, reescribe `introduction` antes de cada llamada y añade una línea por intento final con `registro.py`. `piloto.py` elige las 20 columnas del piloto. AutoDDG se importa solo dentro de funciones.

**Tech Stack:** Python 3.12 (`.venv/Scripts/python`), AutoDDG en el commit fijado, `openai==1.61.0`, pandas, pyyaml, python-dotenv, pytest. Sin dependencias nuevas.

**Spec:** `.kiro/specs/02-generacion-autoddg/{requirements,design,tasks}.md`. Contratos: `docs/superpowers/plans/00-contratos.md`.

## Global Constraints

- Commit de AutoDDG: `f286ac697bdb0a199eac1ce0778401f30341b4bb`. Fuente de la verdad sobre su API: `docs/autoddg_interfaz.md` (Task 1). Si el código instalado contradice la spec o este plan, **detener y reportar**; no adaptar en silencio.
- Claves de `_prompt_segments`, exactamente: `introduction`, `profile_instruction`, `semantic_instruction`, `topic_instruction`, `closing_instruction`. Más `_system_message`.
- Semilla 42 (`ia5.azar.SEMILLA`). Muestra: 20 filas de `data/samples/<f>/<a>_muestra.csv`. Piloto: 20 columnas por 3 modelos = 60 descripciones. Umbral del piloto: 20 % `con_error`.
- `id_descripcion`: 16 hex de sha256 sobre `familia_id, archivo_id, columna, modelo_alias, condicion` (contrato).
- `estado` ∈ {`ok`, `fallo`, `fallo_idioma`, `omitido_datos_personales`}. `condicion` ∈ {`con_perfil`, `sin_perfil`}. `datos_origen` ∈ {`real`, `fixture`}.
- Alias de modelo: `claude` (`claude_code`), `openrouter` y `ollama` (`openai_compatible`). `model_id` de openrouter y ollama: `null` con comentario `# POR DECIDIR (T02-08)`.
- Variables de entorno: `OPENROUTER_API_KEY`, `OPENROUTER_BASE_URL`, `OLLAMA_BASE_URL`, `OLLAMA_API_KEY`. Los dos últimos nombres nuevos se añaden a `.env.example` (sin valores).
- `temperatura_efectiva: null` para `claude_code`. Para `openai_compatible`, la `temperatura` de `models.yaml`.
- Ninguna prueba usa red ni claves. El cliente falso vive en `tests/fixtures/FIXTURE_cliente_falso.py`. Toda línea escrita por pruebas lleva `datos_origen: "fixture"` y va a `tmp_path` (`monkeypatch.chdir`).
- Nunca se envía ni se escribe en `descriptions.jsonl` un valor con formato de cédula (10 dígitos), RUC (13 dígitos) o correo, ni una columna excluida. Detector: `ia5.exclusion.texto_tiene_dato_personal` (spec 01).
- Llamadas reales solo con `--si`. Sin `--si`, `generate` imprime `pendientes` y `llamadas_max = pendientes × (reintentos + 1)` y sale con código 0 sin llamar.
- Al terminar cada tarea: marcar su casilla en `.kiro/specs/02-generacion-autoddg/tasks.md`. Commits terminan con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Nombres nuevos (no están en el contrato), todos en módulos de esta spec: `prompts_es.*`, `clientes.*`, `generacion.*`, `piloto.*`, y en `registro`: `ErrorRegistro`, `CAMPOS_DESCRIPCION`, `validar_descripcion`, `ultimo_por_id`, `reescribir_descripciones`, `verificar_registro`. En `config`: `validar_models` (el contrato prevé que cada plan añada su validador). Flags nuevas de `generate`: `--columnas N`, `--si`, `--congelar COND`.

## Review Focus

Cinco fallos que la spec implica y que ninguna prueba de la spec cubre. Cada uno tiene su prueba en la tarea dueña.

1. **Segmentos compartidos entre instancias.** Si `_prompt_segments` es un dict de clase o de módulo, `aplicar_prompts` sobre la instancia de un modelo cambia la columna de otro. Prueba `test_instancias_no_comparten_segmentos` (Task 4).
2. **Fuga de datos personales al registro.** Una línea `omitido_datos_personales` que guarda el `prompt` con la cédula filtra el dato a git, aunque no salga hacia el modelo. Además, la revisión debe hacerse sobre el texto final enviado (muestra + perfil + segmentos), no solo sobre la muestra. Prueba `test_omitido_no_guarda_dato_personal` (Task 8).
3. **Reintento tras reanudar.** Una combinación en `fallo` se reintenta al reanudar y añade una segunda línea con el mismo `id_descripcion`. Si `verificar` o `descripciones_analisis` cuentan ambas, hay duplicados. Regla: gana la última línea por id. Prueba `test_ultima_linea_gana` (Task 5) y `test_reanudar_fallo_no_duplica_ok` (Task 9).
4. **Secretos en `mensaje_error`.** Una excepción del cliente puede citar la clave o la URL. Prueba `test_mensaje_error_sin_secretos` (Task 6).
5. **Caché del perfil obsoleta.** Si cambian las columnas excluidas o la tabla normalizada, la caché de `profile_dataframe` sigue con la columna vieja y el perfil la manda al modelo. La clave de caché incluye el sha256 de la tabla procesada y la lista ordenada de columnas retenidas. Prueba `test_cache_perfil_invalida_si_cambian_columnas` (Task 7).

---

### Task 1: Documentar la interfaz real de AutoDDG (T02-03, borrador; apoya T02-01)

**Files:** crear `docs/autoddg_interfaz.md`. Leer `.venv/Lib/site-packages/autoddg/**` y `.venv/Lib/site-packages/autoddg-*.dist-info/{METADATA,direct_url.json,LICENSE*}`.

**Interfaces:** ninguna de código.

- [ ] Comprobar la instalación: `.venv/Scripts/python -c "import autoddg, sys; print(autoddg.__file__, sys.version)"`. Si falla, detener y reportar (F1 debió instalarlo).
- [ ] Leer el código instalado. No usar la documentación de GitHub ni la memoria. Escribir `docs/autoddg_interfaz.md` con una sección por punto. Cada afirmación cita `archivo.py:línea`:
  1. Firma de `AutoDDG.__init__`: nombre y orden de parámetros, valores por defecto.
  2. `profile_dataframe(df)`: qué devuelve y dónde están la cobertura temporal y las notas.
  3. `describe_dataset(...)`: firma exacta y qué devuelve. Cómo usa `use_profile`.
  4. Formato que espera `dataset_sample`: str, DataFrame o CSV, y si se trunca.
  5. Ruta del atributo `description_generator`, tipo y ámbito (instancia o clase) de `_prompt_segments` y `_system_message`. Cómo se arma el prompt. Dónde se inserta «Target length».
  6. Temperatura: si `description_temperature` llega a la llamada del cliente y con qué nombre de argumento.
  7. Métodos del cliente OpenAI que AutoDDG invoca (p. ej. `chat.completions.create`), argumentos que pasa y campos de la respuesta que lee.
  8. `ClaudeCodeClient`: módulo, constructor, métodos, si ignora la temperatura y si expone el modelo o la versión.
  9. Muestreo interno (trampa 3): umbral exacto, condición (bytes, filas, `memory_usage`), y si deja algún rastro detectable. Proponer la función de detección: replicar la condición sobre el mismo df antes de llamar.
  10. Versión del modelo: campo `model` de la respuesta OpenAI (OpenRouter, Ollama). Para Claude Code: lo que exista en el código; si no hay nada, `POR VERIFICAR (T02-09)`.
  11. Versión de Python declarada (`Requires-Python`) y la del `.venv`. Marcar «confirma una persona (T02-01)».
  12. Atribución: licencia Apache-2.0 (copiar el aviso de su `LICENSE`), cita DOI `10.1145/3786626` con la nota «DOI a verificar por una persona (integridad académica, regla 3)».
  13. Sección «Diferencias con la spec»: lista de lo que contradice `tech.md` o `design.md` de la spec 02. Si no está vacía, detener tras el commit y reportar.
- [ ] Cabecera del documento: «BORRADOR redactado por un agente; revisión por pares pendiente (T02-03, humana)».
- [ ] Registrar el uso de IA en `docs/declaracion_uso_ia.md` (herramienta, prompt, resultado; sin llenar los campos humanos).
- [ ] No marcar T02-03 en `tasks.md`: la revisión es humana.
- [ ] Commit: `docs(autoddg): borrador de interfaz del commit fijado`.

Las Tasks 2 a 12 citan este documento como «§N». Si una firma de este plan difiere de §N, manda §N y la diferencia se reporta.

### Task 2: Prueba del commit fijado (T02-02)

**Files:** crear `tests/test_autoddg_pin.py`.

**Interfaces:** `ia5.generacion.commit_autoddg() -> str | None` (lee `importlib.metadata.distribution("autoddg").read_text("direct_url.json")` y devuelve `vcs_info.commit_id`; `None` si no hay metadatos). Se crea aquí con un `generacion.py` mínimo.

- [ ] Prueba `test_commit_instalado_es_el_fijado`: lee `direct_url.json` de la distribución instalada; asserts `vcs_info.vcs == "git"`, `commit_id == "f286ac697bdb0a199eac1ce0778401f30341b4bb"`, `"VIDA-NYU/AutoDDG" in url`. Prueba `test_commit_autoddg_coincide` sobre `commit_autoddg()`.
- [ ] `.venv/Scripts/python -m pytest tests/test_autoddg_pin.py -q`. Esperado: FAIL por `ImportError` de `commit_autoddg`.
- [ ] Implementar `commit_autoddg`.
- [ ] Mismo comando: PASS. Si falla por otro commit, detener y reportar.
- [ ] Marcar T02-02. Commit: `test(autoddg): fija el commit instalado`.

### Task 3: `configs/models.yaml` y su validador (T02-07)

**Files:** crear `configs/models.yaml`, `tests/test_models_config.py`. Modificar `src/ia5/config.py`, `.env.example`.

**Interfaces:** `ia5.config.validar_models(cfg: dict) -> list[str]`; `ia5.config.cargar_models(ruta=Path("configs/models.yaml")) -> dict` (lanza `ErrorConfig`).

- [ ] Pruebas:
  - `test_models_real_valido`: `validar_models(cargar_yaml("configs/models.yaml")) == []`. Alias exactos `{"claude","openrouter","ollama"}`.
  - `test_model_id_por_decidir_es_null`: `model_id is None` para openrouter y ollama.
  - `test_errores_con_ruta`: `condicion_generacion: "x"` da un error que contiene `condicion_generacion`; `modelos[1].cliente: "otro"` da un error con `modelos[1].cliente`.
  - `test_claude_no_aplica_temperatura`: `cliente == "claude_code"` con `temperatura_aplica: true` es error.
  - `test_sin_secretos`: ningún valor de texto del YAML parece clave (`sk-`, `://...@`). Solo nombres en `*_env`.
- [ ] `pytest tests/test_models_config.py -q`: FAIL.
- [ ] Escribir `models.yaml` con los campos del diseño. Valores iniciales: `condicion_generacion: con_perfil`, `congelado: false`, `semilla_muestra: 42`. `description_words` y `temperatura` llevan un valor inicial marcado `# POR DECIDIR en el piloto (T02-17)`. `reintentos: 3`, `espera_base_s: 2.0`, `tiempo_limite_s: 120`, `umbral_idioma: 0.15` (`# POR DECIDIR`). `claude` sin `*_env`. Implementar el validador. Añadir los nombres de variables a `.env.example`.
- [ ] Verde. Marcar T02-07. Commit: `feat(config): models.yaml y validador`.

### Task 4: Prompts en español y su reemplazo (T02-04, T02-06)

**Files:** crear `configs/prompts_es.yaml`, `src/ia5/prompts_es.py`, `tests/test_prompts_es.py`, `tests/fixtures/FIXTURE_cliente_falso.py`.

**Interfaces:**
- `CLAVES_SEGMENTOS: tuple[str, ...]` (las cinco, en el orden de Global Constraints).
- `class PromptsIncompatibles(Exception)` (mensaje con claves sobrantes, claves faltantes o atributo ausente).
- `cargar_prompts(ruta=Path("configs/prompts_es.yaml")) -> dict` (valida `version`, `segmentos`, `system_message`, `marcador_columna`, `nota_longitud`).
- `validar_generador(autoddg) -> None` (lanza `PromptsIncompatibles`).
- `aplicar_prompts(autoddg, prompts: dict, columna: str) -> None` (valida, asigna **copias** de los segmentos a la instancia, y pone en `introduction` el marcador sustituido por `columna`).
- Fixture: `ClienteFalso(respuestas: list[str | Exception], modelo: str = "fixture-modelo")` con `.llamadas: list[dict]` (kwargs recibidos) y la superficie de métodos de §7. Devuelve un objeto con los campos que lee AutoDDG y `model`. Las respuestas por defecto son textos en español rotulados `FIXTURE`.

- [ ] Pruebas (usan `AutoDDG` real con `ClienteFalso`, sin red):
  - `test_claves_de_autoddg_no_cambiaron`: `set(gen._prompt_segments) == set(CLAVES_SEGMENTOS)` y `hasattr(gen, "_system_message")`. Debe fallar si AutoDDG cambia.
  - `test_yaml_tiene_las_cinco_claves`: `set(cargar_prompts()["segmentos"]) == set(CLAVES_SEGMENTOS)`. `marcador_columna` aparece en `introduction`.
  - `test_atributo_ausente_lanza`: sobre un objeto sin `_prompt_segments`, `PromptsIncompatibles`, y el mensaje nombra `_prompt_segments`. Con una clave extra, el mensaje nombra la clave.
  - `test_prompt_enviado_en_espanol_con_columna`: tras `aplicar_prompts(a, p, "MARCA")` y `describe_dataset`, el texto de `ClienteFalso.llamadas[-1]` contiene `MARCA` y una frase fija del YAML. El mensaje de sistema es el del YAML.
  - `test_dos_columnas_seguidas`: llamada 1 con `MARCA` y llamada 2 con `MODELO`. La segunda contiene `MODELO` y no contiene `MARCA` en `introduction`.
  - `test_sin_perfil_omite_segmento_perfil`: con `use_profile=False`, el texto de `profile_instruction` no aparece.
  - `test_instancias_no_comparten_segmentos` (Review Focus 1): dos instancias, columnas distintas. Cada prompt lleva solo su columna.
- [ ] `pytest tests/test_prompts_es.py -q`: FAIL.
- [ ] Redactar `prompts_es.yaml` (T02-04). Traducir la función de cada segmento original (§5) al español. `introduction` pide describir solo la columna objetivo. Sin pistas sobre tipos de error. `nota_longitud` explica que «Target length» queda en inglés. Implementar `prompts_es.py`.
- [ ] Verde. Registrar el uso de IA en `docs/declaracion_uso_ia.md` (redacción de prompts). Marcar T02-04 y T02-06. T02-05 queda humana.
- [ ] Commit: `feat(prompts): prompts en español y reemplazo en AutoDDG`.

### Task 5: Registro `descriptions.jsonl` (T02-12)

**Files:** crear `src/ia5/registro.py`, `tests/test_registro.py`.

**Interfaces:** las del contrato (`RUTA_DESCRIPCIONES`, `id_descripcion`, `leer_descripciones`, `anadir_descripcion`, `descripciones_analisis`), más:
- `class ErrorRegistro(Exception)` con atributo `linea: int`.
- `CAMPOS_DESCRIPCION: tuple[str, ...]` (campos del diseño, en orden).
- `validar_descripcion(reg: dict) -> list[str]`.
- `ultimo_por_id(regs: list[dict]) -> dict[str, dict]` (gana la última línea).
- `reescribir_descripciones(regs: list[dict], ruta=RUTA_DESCRIPCIONES) -> None` (archivo temporal + `os.replace`).

`anadir_descripcion` valida antes de escribir y lanza `ErrorRegistro(0)` si hay errores. `descripciones_analisis` aplica `ultimo_por_id` y luego filtra `estado == "ok"` y `analisis is True`.

- [ ] Pruebas:
  - `test_id_estable`: mismo id con los mismos argumentos; `len == 16` y hex. Cambia si cambia `condicion`.
  - `test_esquema`: un registro sin `prompt` o con `estado: "raro"` da errores que nombran el campo.
  - `test_anadir_y_leer`: dos líneas, `leer_descripciones` devuelve 2 dicts iguales. El archivo termina en `\n`.
  - `test_linea_corrupta`: con la línea 2 truncada, `ErrorRegistro` y `.linea == 2`.
  - `test_ultima_linea_gana` (Review Focus 3): `fallo` y luego `ok` con el mismo id. `ultimo_por_id` da `ok`. `descripciones_analisis` devuelve 1.
  - `test_reescribir_atomico`: si falla durante la escritura (monkeypatch de `os.replace`), el original no cambia.
- [ ] Rojo, implementar, verde. Marcar T02-12. Commit: `feat(registro): descriptions.jsonl con escritura atómica`.

### Task 6: Clientes y adaptadores (T02-09)

**Files:** crear `src/ia5/clientes.py`, `tests/test_clientes.py`.

**Interfaces:**
- `class ClienteNoDisponible(Exception)` (mensaje con la variable que falta, nunca su valor).
- `crear_cliente(modelo: dict, entorno: Mapping[str, str] = os.environ)` → `openai.OpenAI(base_url=..., api_key=..., timeout=...)` o `ClaudeCodeClient()` (§8). Import diferido.
- `comprobar_clientes(cfg_models: dict, entorno=os.environ) -> list[dict]` → `{alias, disponible: bool, falta: list[str]}`. Cuenta `model_id is None` como `falta: ["model_id (POR DECIDIR, T02-08)"]`. No llama a la red.
- `class ClienteRegistrador` (envuelve un cliente, reenvía el método de §7 y guarda `ultima_respuesta_modelo` y `ultimos_kwargs`). Constructor `ClienteRegistrador(cliente)`.
- `temperatura_efectiva(modelo: dict, temperatura: float) -> float | None`.
- `version_modelo(modelo: dict, registrador: ClienteRegistrador) -> str | None` (fuente según §10).
- `ocultar_secretos(texto: str, entorno: Mapping[str, str], nombres: Iterable[str]) -> str` (reemplaza cada valor no vacío por `***`).

- [ ] Pruebas (entorno como dict; ninguna toca `os.environ` real ni la red):
  - `test_falta_clave_no_disponible`: sin `OPENROUTER_API_KEY`, `disponible is False` y `falta` contiene el nombre. Claude sigue disponible.
  - `test_model_id_null_informado`: openrouter con `model_id: None` aparece en `falta`.
  - `test_temperatura_claude_nula`: `temperatura_efectiva(claude, 0.7) is None`; para openrouter, `0.7`.
  - `test_registrador_captura_version_y_temperatura`: con `ClienteFalso(modelo="m-1")`, tras una llamada, `version_modelo(...) == "m-1"` y `ultimos_kwargs["temperature"] == 0.7` (nombre según §6).
  - `test_mensaje_error_sin_secretos` (Review Focus 4): `ocultar_secretos("401 key=abc123 url=http://h", {"OPENROUTER_API_KEY": "abc123"}, ["OPENROUTER_API_KEY"])` no contiene `abc123`.
- [ ] Rojo, implementar, verde. Marcar T02-09. Commit: `feat(clientes): fábrica, registrador y ocultación de secretos`.

### Task 7: Entradas del generador (T02-10)

**Files:** modificar `src/ia5/generacion.py`. Crear `tests/test_entradas.py` y fixtures `tests/fixtures/FIXTURE_processed.csv`, `FIXTURE_muestra.csv` y `FIXTURE_perfil.json` (o reutilizar los de spec 01 si existen).

**Interfaces:**
- `ruta_cache_perfil(familia_id: str, archivo_id: str) -> Path` = `data/processed/<f>/<a>_perfil_autoddg.json`.
- `perfil_autoddg(autoddg, df: pandas.DataFrame, familia_id: str, archivo_id: str) -> dict` → `{texto_perfil, notas, muestreo: bool | None, clave_cache}`. La clave es el sha256 del CSV procesado más las columnas retenidas ordenadas.
- `detectar_muestreo(df: pandas.DataFrame) -> bool | None` (regla de §9; `None` si §9 dice POR VERIFICAR).
- `muestra_como_entrada(muestra: pandas.DataFrame)` (formato de §4).
- `construir_entradas(familia_id: str, archivo_id: str, autoddg) -> dict` → `{muestra, texto_muestra, texto_perfil, notas, muestreo, columnas}`. Lee `data/processed/...` y `data/samples/...` y quita las columnas que no están en el perfil de verdad (`cargar_perfil`).

- [ ] Pruebas (AutoDDG real si §2 lo permite sin red; si no, un doble con `profile_dataframe` contado):
  - `test_entradas_sin_excluidas`: una columna `RUC` en el CSV procesado de fixture no aparece en `columnas`, ni en `texto_muestra`, ni en el df perfilado.
  - `test_muestra_20_filas`: `len(muestra) == 20`.
  - `test_cache_reutiliza`: dos llamadas, `profile_dataframe` se invoca una vez.
  - `test_cache_perfil_invalida_si_cambian_columnas` (Review Focus 5): si se quita una columna del perfil de verdad, se recalcula y `clave_cache` cambia.
  - `test_muestreo_marcado`: un df que cumple la condición de §9 da `muestreo is True`; uno pequeño da `False`.
- [ ] Rojo, implementar, verde. Marcar T02-10. Commit: `feat(generacion): entradas y caché del perfil de AutoDDG`.

### Task 8: Verificación de datos personales (T02-11)

**Files:** modificar `src/ia5/generacion.py` (y `src/ia5/exclusion.py` solo si `texto_tiene_dato_personal` no existe; en ese caso, detener y reportar, porque es de spec 01). Crear `tests/test_datos_personales.py`.

**Interfaces:** `revisar_datos_personales(texto: str, columnas_excluidas: list[str]) -> str | None` (motivo: `"columna_excluida:<nombre>"` o `"patron:cedula|ruc|correo"`; nunca el valor).

Regla de llamada: se revisa el prompt final completo (segmentos + muestra + perfil) antes de llamar al cliente. Si hay motivo, no se llama. Se registra `estado: omitido_datos_personales`, `mensaje_error = motivo`, `prompt = ""` y `descripcion = ""`.

- [ ] Pruebas:
  - `test_cedula_detiene`: un texto con `0102030405` devuelve un motivo `patron:...`.
  - `test_columna_excluida_detiene`: un texto con la cabecera `RAZON_SOCIAL` (excluida) devuelve `columna_excluida:RAZON_SOCIAL`.
  - `test_texto_limpio`: devuelve `None`.
  - `test_omitido_no_guarda_dato_personal` (Review Focus 2): el perfil de AutoDDG de fixture lleva `1790012345001` y la muestra está limpia. Asserts: `ClienteFalso.llamadas == []`, una línea `omitido_datos_personales`, y `"1790012345001" not in` el texto del jsonl.
- [ ] Rojo, implementar, verde. Marcar T02-11. Commit: `feat(generacion): bloqueo de datos personales antes de llamar`.

### Task 9: Orquestador `generate` (T02-13)

**Files:** modificar `src/ia5/generacion.py`, `src/ia5/cli.py`. Crear `tests/test_generacion.py`.

**Interfaces:**
- `PALABRAS_VACIAS_ES: frozenset[str]`; `es_espanol(texto: str, umbral: float) -> bool`.
- `class GeneracionAbortada(Exception)`.
- `combinaciones(cfg_models: dict, condicion: str, columnas: list[dict], modelos_disponibles: list[str]) -> list[dict]` (cada una con `id_descripcion`).
- `pendientes(combos: list[dict], ruta=RUTA_DESCRIPCIONES) -> list[dict]` (excluye las de `ultimo_por_id` en `ok`).
- `generar(cfg_models: dict, prompts: dict, condicion: str, *, piloto: bool = False, columnas_limite: int | None = None, confirmar: bool = False, entorno=os.environ, fabrica_autoddg=None, dormir=time.sleep, datos_origen: str = "real") -> dict` → `{pendientes, llamadas_max, ok, fallo, fallo_idioma, omitido_datos_personales, modelos_omitidos}`. `fabrica_autoddg(cliente, modelo) -> AutoDDG` permite inyectar `ClienteFalso` en pruebas.
- CLI `generate`: `--piloto`, `--condicion {con_perfil,sin_perfil}` (por defecto la de `models.yaml`), `--columnas N`, `--si`, `--comprobar-clientes`, `--verificar` (Task 12), `--congelar COND` y `--forzar` (Task 11).

Comportamiento:
- Una instancia de `AutoDDG` por modelo, secuencial.
- `aplicar_prompts` antes de cada llamada.
- Reintentos con espera `espera_base_s * 2**intento` ante excepción o respuesta vacía. Luego `fallo` con `mensaje_error` pasado por `ocultar_secretos`.
- `fallo_idioma` si el texto no pasa `es_espanol` tras `reintentos`.
- `intentos` registra el total de intentos.
- Si falta una variable, se omite el modelo con un mensaje y se sigue con los demás.
- Sin `confirmar`, imprime `pendientes` y `llamadas_max` y no llama.
- Rellena todos los campos de `CAMPOS_DESCRIPCION`, incluidos `autoddg_commit = commit_autoddg()`, `semilla_muestra`, `analisis: True`, `piloto` y `fecha_utc` en ISO 8601 UTC.

- [ ] Pruebas (todas con `ClienteFalso`, `dormir` falso, `datos_origen="fixture"`, `tmp_path`):
  - `test_sin_confirmar_no_llama`: `confirmar=False` da `llamadas == []`, `pendientes == N` y `llamadas_max == N*(reintentos+1)`. CLI sin `--si`: código de salida 0 y la salida contiene `--si`.
  - `test_reanudacion_sin_duplicados`: se interrumpe con una excepción tras 2 de 4 combinaciones y se reanuda. El jsonl tiene 4 ids `ok` únicos y el cliente recibe 4 llamadas en total.
  - `test_reanudar_fallo_no_duplica_ok` (Review Focus 3): primero `fallo`, luego `ok`. `ultimo_por_id` da 1 `ok`. Una tercera ejecución no llama.
  - `test_fallo_tras_reintentos`: con 4 excepciones, `estado == "fallo"`, `intentos == reintentos + 1` y esperas crecientes en `dormir`.
  - `test_fallo_idioma`: con respuestas en inglés, `fallo_idioma`.
  - `test_temperatura_efectiva_nula_claude`: la línea de `claude` tiene `temperatura_efectiva is None`; la de openrouter tiene `== temperatura`.
  - `test_modelo_omitido_sin_clave`: sin `OPENROUTER_API_KEY`, no hay líneas de openrouter, `"openrouter" in modelos_omitidos` y las demás se generan.
  - `test_columnas_limite`: `columnas_limite=1` con 3 modelos da 3 llamadas.
  - `test_campos_completos`: cada línea pasa `validar_descripcion` y tiene `prompt`, `system_message` y `modelo_id` no vacíos.
- [ ] Rojo, implementar, verde. `.venv/Scripts/python -m pytest -q` completo en verde.
- [ ] Marcar T02-13. Commit: `feat(generate): orquestador con reanudación, reintentos y confirmación`.

### Task 10: Piloto (T02-14)

**Files:** crear `src/ia5/piloto.py`, `tests/test_piloto.py`. Modificar `src/ia5/cli.py` y `generacion.py` (filtro por piloto).

**Interfaces:**
- `RUTA_PILOTO = Path("data/descriptions/piloto.json")`.
- `seleccionar_piloto(perfiles: list[dict], n: int = 20, semilla: int = SEMILLA) -> list[dict]` → `[{familia_id, columna, tipo_logico}]`. Reparto por turnos entre familias. Dentro de cada familia, se priorizan tipos lógicos aún no cubiertos. Los empates se resuelven con `rng(semilla)`.
- `guardar_piloto(columnas: list[dict], ruta=RUTA_PILOTO) -> None` (`semilla`, `fecha_utc`, `columnas`).
- `cargar_piloto(ruta=RUTA_PILOTO) -> dict`.
- `generate --piloto`: usa `piloto.json` si existe; si no, lo crea. Genera con `piloto: True`. Combinado con `--condicion sin_perfil`, usa las mismas 20 columnas.

- [ ] Pruebas con 5 perfiles de fixture y 40 columnas:
  - `test_mismo_piloto_semilla_42`: dos llamadas dan listas iguales.
  - `test_veinte_columnas`: `len == 20` y sin repetidas.
  - `test_cobertura_familias`: todas las familias presentes (si hay 20 o menos familias) y más de un `tipo_logico`.
  - `test_piloto_reutiliza_json`: con `piloto.json` existente, `generate --piloto --condicion sin_perfil` usa sus columnas. Con `ClienteFalso` da 60 líneas `piloto: true`.
- [ ] Rojo, implementar, verde. Marcar T02-14. Commit: `feat(piloto): selección de 20 columnas con semilla 42`.

### Task 11: Guarda de congelado (T02-18)

**Files:** modificar `src/ia5/generacion.py`, `src/ia5/cli.py`. Crear `tests/test_congelado.py`.

**Interfaces:**
- `comprobar_congelado(cfg_models: dict, condicion: str) -> None` (lanza `GeneracionAbortada` si `congelado` y la condición difiere).
- `congelar(condicion: str, *, forzar: bool = False, ruta_models=Path("configs/models.yaml"), ruta_decision=Path("docs/decision_piloto.md"), ruta_desc=RUTA_DESCRIPCIONES) -> int`. Exige que exista `docs/decision_piloto.md`. Si ya hay `congelado: true`, rechaza salvo `forzar`. Reescribe solo las líneas `condicion_generacion` y `congelado` (conserva comentarios). Marca `analisis: False` en las líneas piloto con otra condición mediante `reescribir_descripciones`. Devuelve cuántas marcó.
- CLI: `generate --congelar COND [--forzar]`.

- [ ] Pruebas:
  - `test_rechaza_condicion_distinta`: con `congelado: true` y `con_perfil`, `generar(..., "sin_perfil")` lanza el error y el cliente no recibe llamadas. CLI con código 1.
  - `test_congelar_sin_decision_falla`: sin `docs/decision_piloto.md`, error y `models.yaml` sin cambios.
  - `test_no_recongela_sin_forzar`: el segundo `congelar` lanza el error; con `forzar=True` pasa.
  - `test_piloto_otra_condicion_analisis_false`: 2 líneas piloto `sin_perfil`, 2 `con_perfil` y congelado `con_perfil`. Devuelve 2. `descripciones_analisis` excluye las `sin_perfil`. El número de líneas no cambia.
  - `test_comentarios_conservados`: `# POR DECIDIR` sigue en el YAML.
- [ ] Rojo, implementar, verde. Marcar T02-18. Commit: `feat(generate): congelado de la condición`.

### Task 12: Integridad del registro (T02-20)

**Files:** modificar `src/ia5/registro.py`, `src/ia5/cli.py`. Ampliar `tests/test_registro.py`.

**Interfaces:** `verificar_registro(ruta=RUTA_DESCRIPCIONES, piloto: dict | None = None) -> dict` → `{n_lineas, n_ids, por_modelo, por_familia, por_estado, duplicados_ok, no_ok: list[id], errores_esquema: list[str], piloto_completo: bool | None}`. `generate --verificar` lo imprime. Sale con 1 si hay `ErrorRegistro`, `duplicados_ok > 0` o errores de esquema.

- [ ] Pruebas:
  - `test_verificar_conteos`: con un jsonl de fixture, los conteos por modelo, familia y estado coinciden con lo construido.
  - `test_duplicado_ok_detectado`: dos líneas `ok` con el mismo id dan `duplicados_ok == 1` y código 1.
  - `test_linea_corrupta_codigo_1`: `generate --verificar` sale con 1 y el mensaje contiene el número de línea.
  - `test_piloto_completo`: 60 ids `piloto` `ok` para las 20 columnas de `piloto.json` dan `True`.
- [ ] Rojo, implementar, verde. Ejecutar toda la suite en verde. Marcar T02-20. Commit: `feat(registro): verificación de integridad`.

---

## Tareas humanas

Las hace una persona. El agente deja preparado lo indicado y no marca estas casillas.

| Tarea | Qué hace la persona | Qué deja preparado el agente |
|---|---|---|
| **T02-01** | Confirma la versión de Python que funciona y la anota en `docs/autoddg_interfaz.md` §11. AutoDDG ya está instalado (F1). | §11 con `Requires-Python` y la versión del `.venv`; prueba de commit (Task 2). |
| **T02-03** (revisión) | Revisión por pares del borrador; quita la marca BORRADOR. | `docs/autoddg_interfaz.md` con citas `archivo:línea` y la sección «Diferencias con la spec». |
| **T02-05** | Revisa `prompts_es.yaml`: fidelidad, una sola columna, sin pistas de error. Registra el visto bueno en `docs/declaracion_uso_ia.md`. | YAML redactado, `test_prompts_es.py` en verde y entrada de uso de IA sin campos humanos. |
| **T02-08** | Elige los modelos de OpenRouter y Ollama, instala Ollama y descarga el modelo. Inicia sesión en Claude Code. Crea la cuenta de OpenRouter, llena `.env` y reemplaza los `null` de `model_id`. | `models.yaml` con `null # POR DECIDIR`; `.env.example`; `generate --comprobar-clientes`, que lista lo que falta por modelo. |
| **Prueba piloto mínima** (antes de T02-15) | `python -m ia5 generate --columnas 1`, lee el conteo y repite con `--si`: son 3 llamadas, 1 por modelo. Revisa las 3 líneas. | Conteo de llamadas antes de llamar y guarda `--si`. |
| **T02-15** | `python -m ia5 generate --piloto` (lee 60 llamadas, máx. 60×(reintentos+1)), luego `--piloto --si` y después `generate --verificar`. | `piloto.json` reproducible y `--verificar` con `piloto_completo`. |
| **T02-16** | Depende de la anotación humana del piloto (T03-16) y de `merge-annotations --piloto` (T03-17, spec 03). Ningún agente anota ni estima la tasa. | Las 60 líneas piloto con ids estables para la hoja de spec 03. |
| **T02-17** | Si la tasa es menor que 20 %: escribe el criterio en `docs/decision_piloto.md` antes de ver la tasa `sin_perfil`. Luego `generate --piloto --condicion sin_perfil --si`, decide una vez y ejecuta `generate --congelar <cond>`. Registra `description_words`, `temperatura` y si el piloto cuenta en las 450. | `--congelar`, marcado `analisis: false` y la regla de que las líneas piloto con la condición congelada comparten id con la generación completa y no se repiten. |
| **T02-19** | `python -m ia5 generate` (lee unas 450 pendientes), luego `--si`. Vigila los límites de uso, reanuda si se corta y cierra con `--verificar`. | Reanudación, reintentos y estados; nada se descarta en silencio. |
