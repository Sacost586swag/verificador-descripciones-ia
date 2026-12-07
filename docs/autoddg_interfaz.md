# Interfaz de AutoDDG en el commit fijado

> **BORRADOR redactado por un agente; revisión por pares pendiente (T02-03, humana).**

Fuente única: el código instalado en `.venv/Lib/site-packages/autoddg/` (distribución `autoddg 0.1.2`, commit `f286ac697bdb0a199eac1ce0778401f30341b4bb` según `autoddg-0.1.2.dist-info/direct_url.json`). No se usó la documentación de GitHub ni la memoria. Las rutas `archivo.py:línea` son relativas a `autoddg/`.

## 1. `AutoDDG.__init__`

`autoddg.py:101-115`. Parámetros en orden:

| Posición | Nombre | Defecto |
|---|---|---|
| 1 | `client: Any \| None` | `None` |
| 2 | `model_name: str` | `"gpt-4o"` |
| solo con nombre (`*`) | `use_local_llm: bool` | `False` |
| | `local_llm_device: str \| None` | `None` |
| | `local_llm_dtype: str \| None` | `None` |
| | `description_temperature: float` | `0.0` |
| | `description_words: int` | `100` |
| | `search_model_name: str \| None` | `None` |
| | `semantic_model_name: str \| None` | `None` |
| | `topic_temperature: float` | `0.0` |
| | `evaluator: BaseEvaluator \| None` | `None` |

Todo lo posterior a `model_name` se pasa por nombre. La clase lleva `@beartype` (`autoddg.py:15`): un argumento con tipo distinto del anotado lanza error al llamar. Si `client` es un `LLMClient` se usa tal cual (`autoddg.py:128`); si es otro objeto no nulo se envuelve en `OpenAICompatibleClient(client)` (`autoddg.py:130-131`); sin cliente ni `use_local_llm` lanza `ValueError` (`autoddg.py:132-135`). `description_temperature` y `description_words` llegan a `DatasetDescriptionGenerator` (`autoddg.py:139-144`).

## 2. `profile_dataframe(df)`

`autoddg.py:196-209`. Devuelve `tuple[str, str]` = `(profile_text, semantic_notes)` llamando a `profile_dataset(dataframe)` (`profiling/summary.py:28-41`), que es `summarize(profile_metadata(df))`.

- `profile_text` (`profiling/summary.py:141-198`): cabecera `Rows: N (all rows profiled|profiled a random sample of K). Columns: M.` y una línea por columna con tipo, tipos semánticos, valores únicos, porcentaje de faltantes, media y desviación, mínimo y máximo, y «Main value ranges».
- `semantic_notes` (`profiling/summary.py:200-230`): contiene la cobertura temporal («**Temporal coverage** for columns ... from AAAA-MM-DD to AAAA-MM-DD») y la espacial. Es la cadena vacía si no hay ninguna.
- Fechas en UTC con formato `%Y-%m-%d` (`profiling/summary.py:124-126`).

## 3. `describe_dataset(...)`

`autoddg.py:160-194`. Firma exacta:

```python
describe_dataset(self, dataset_sample: str, dataset_profile: str | None = None,
                 use_profile: bool = False, semantic_profile: str | None = None,
                 use_semantic_profile: bool = False, data_topic: str | None = None,
                 use_topic: bool = False) -> tuple[str, str]
```

Devuelve `(prompt, description)` (`description/generator.py:84-130`). `use_profile` es un interruptor: el segmento `profile_instruction` se añade solo si `use_profile and dataset_profile` (`description/generator.py:61-64`). `use_profile=False` o un perfil vacío lo omiten. Lo mismo para semántica (`:66-71`) y tema (`:73-74`). El defecto de `use_profile` es `False`, no `True`: el orquestador debe pasarlo siempre explícito.

## 4. Formato de `dataset_sample`

Es `str` (anotación `str`, `autoddg.py:161`, validada por `@beartype`): un `DataFrame` falla. El ejemplo de la propia clase pasa `df.to_csv(index=False)` (`autoddg.py:55-58, 87-88`). No hay truncado ni límite: el texto se inserta entero con `str.format(dataset_sample=...)` (`description/generator.py:55`). Consecuencia: la muestra se serializa con `to_csv(index=False)` fuera de AutoDDG.

## 5. Prompts: `_prompt_segments` y `_system_message`

- Ruta: `AutoDDG.description_generator` (`autoddg.py:139`) es un `DatasetDescriptionGenerator` (`description/generator.py:16`).
- `_prompt_segments`: `dict[str, str]` de **instancia** (`description/generator.py:35-41`), cinco claves exactas: `introduction`, `profile_instruction`, `semantic_instruction`, `topic_instruction`, `closing_instruction`. Se cargan de `autoddg/configurations/prompts.yaml` (`utils/prompts.py`) cada vez que se crea la instancia; el caché del YAML es global, pero el `dict` es nuevo por instancia.
- `_system_message`: `str` de instancia (`description/generator.py:42`), con `.strip()`.
- Armado (`_generate_prompt`, `description/generator.py:44-82`): `introduction.format(dataset_sample=...)`, luego opcionalmente `profile_instruction.format(dataset_profile=...)`, `semantic_instruction.format(semantic_profile=...)`, `topic_instruction.format(data_topic=...)`, luego `closing_instruction` (sin `format`) y la línea `f"Target length: approximately {self.description_words} words."` (`:79`), unidas con `"\n"`.
- Restricción: `introduction` y `profile_instruction` pasan por `str.format`. Deben conservar `{dataset_sample}` y `{dataset_profile}`, y cualquier llave literal debe duplicarse (`{{`, `}}`). Un nombre de columna con llaves rompe el `format`.
- «Target length» queda en inglés y no se puede reemplazar sin tocar el código de AutoDDG (se acepta, ver `tech.md`).

## 6. Temperatura

`description_temperature` → `DatasetDescriptionGenerator.temperature` (`description/generator.py:32`, `float(temperature)`) → `llm_client.chat_completions_create(..., temperature=self.temperature)` (`:120-127`). El argumento se llama `temperature`. El envoltorio OpenAI lo reenvía como `temperature=temperature` a `client.chat.completions.create` (`llm/openai_compat.py:42-46`).

## 7. Métodos del cliente OpenAI que AutoDDG invoca

Solo uno, en `llm/openai_compat.py:42-46`:

```python
self.client.chat.completions.create(model=model, messages=messages, temperature=temperature, **kwargs)
```

`messages` es `[{"role": "system", "content": _system_message}, {"role": "user", "content": prompt}]` (`description/generator.py:121-125`). **Campos de la respuesta que lee**: `response.choices[0].message.role`, `response.choices[0].message.content` (`llm/openai_compat.py:54-55`) y, si existe, `response.usage.prompt_tokens/completion_tokens/total_tokens` (`:61-65`). **No lee `response.model`**: el diccionario que devuelve al generador no lo incluye (`:50-67`). Por eso la versión del modelo solo se puede capturar envolviendo el cliente OpenAI antes de dárselo a AutoDDG (ver §10).

Para `describe_dataset` el generador toma `response["choices"][0]["message"]["content"]` (`description/generator.py:129`).

## 8. `ClaudeCodeClient`

- Módulo: `llm/cli.py:112`, exportado como `autoddg.ClaudeCodeClient` (`__init__.py`, `llm/__init__.py`). Subclase de `LLMClient` (`llm/base.py:10`), por lo que AutoDDG lo usa sin envoltorio (`autoddg.py:128`).
- Constructor (`llm/cli.py:126-143`): `ClaudeCodeClient(executable="claude", *, effort=None, timeout=600.0, extra_args=None, env=None)`. Lanza `FileNotFoundError` si `claude` no está en el `PATH` (`llm/cli.py:70-72`).
- Método: `chat_completions_create(model, messages, temperature=0.0, **kwargs)` (`llm/cli.py:146-210`). Ejecuta `claude -p --output-format json --tools "" --safe-mode --no-session-persistence --system-prompt-file <tmp>` en un directorio temporal vacío (`:172-183`), más `--model <model>` si `model` no es vacío (`:184-185`). Un `model` vacío mantiene el modelo por defecto del CLI.
- Temperatura: **ignorada**. Si `temperature != 0.0` emite `warnings.warn(...)` (`llm/cli.py:103-108, 167`). Para evitar el aviso se pasa `description_temperature=0.0`.
- Versión del modelo: **no expuesta**. Lee del evento `result` solo `result`, `usage`, `is_error` y `subtype` (`:190-210`) y devuelve el diccionario sin campo `model`. La fiabilidad de las banderas (`--safe-mode`, `--tools`) depende de la versión del CLI `claude` local: POR VERIFICAR (T02-08/T02-09).

## 9. Muestreo interno (trampa 3)

`profiling/summary.py:70-84` (`profile_metadata`):

- Mide el tamaño del texto del dataframe: suma de `len(str(celda))` de todas las celdas más `text.size` (una unidad por celda, por trozos de 100 000 filas, tras `astype(object).fillna("").astype(str)`) (`:74-76`).
- Condición: `size > MAX_SIZE and len(data_frame) > 1` (`:77`). `MAX_SIZE = 5000000` se importa de `datamart_profiler.core` (`summary.py:12`; valor en `datamart_profiler/core.py:35`, «5 MB»).
- Si se cumple, conserva `ceil(MAX_SIZE / size * filas)` filas elegidas con `random.Random(RANDOM_SEED)` (`RANDOM_SEED = 89`, `datamart_profiler/core.py:33`) (`:78-79`).
- Rastro detectable: el texto del perfil dice `profiled a random sample of K` en lugar de `all rows profiled` (`summary.py:186-192`); `metadata["sampled"]` también existe (`:87`) pero `profile_dataframe` solo devuelve texto.

**Función de detección propuesta** (`generacion.detectar_muestreo`): replicar la condición de `:74-77` sobre el mismo dataframe antes de llamar a `profile_dataframe` (import diferido de `MAX_SIZE`), y usar la frase de `:189` solo como comprobación cruzada. La réplica atribuye su origen a AutoDDG (Apache-2.0).

## 10. Versión del modelo

- OpenRouter y Ollama (`openai.OpenAI`): la respuesta de la API trae `response.model`, pero AutoDDG la descarta (§7). Se captura con un envoltorio del cliente OpenAI (`ClienteRegistrador`) que guarda `response.model` y los `kwargs` de cada llamada, y se pasa a `AutoDDG(client=registrador, ...)`. AutoDDG lo envuelve en `OpenAICompatibleClient` porque no es un `LLMClient`.
- Claude Code: **no hay nada en el código** (§8). `modelo_version` queda `null`; POR VERIFICAR (T02-09).

## 11. Python

- `Requires-Python: >=3.10` (`autoddg-0.1.2.dist-info/METADATA:216`).
- Intérprete del `.venv`: `3.12.10` (salida de `sys.version`).
- `tech.md` pide 3.11 o 3.12. Confirma una persona (T02-01).

## 12. Atribución

- Licencia: Apache License 2.0 (`autoddg-0.1.2.dist-info/licenses/LICENSE`). Aviso estándar que debe acompañar a cualquier código copiado:

  > Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except in compliance with the License. You may obtain a copy of the License at http://www.apache.org/licenses/LICENSE-2.0. Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the specific language governing permissions and limitations under the License.

  El `LICENSE` instalado no nombra titular (el campo `[name of copyright owner]` está sin llenar) y no hay archivo `NOTICE`. Autores según `METADATA`: Haoxiang Zhang, Yurong Liu, Aécio Santos, Wei-Lun (Allen) Hung, Juliana Freire.
- Cita: AutoDDG, DOI `10.1145/3786626`. **DOI a verificar por una persona (integridad académica, regla 3).**
- Este repositorio no copia código de AutoDDG. Reimplementa la condición de muestreo de `profiling/summary.py:74-77` (§9) y la cita aquí.

## 13. Diferencias con la spec

Comparación con `.kiro/steering/tech.md` y `.kiro/specs/02-generacion-autoddg/design.md`.

**Contradicciones: ninguna.** La API descrita en `tech.md` coincide con el código: `AutoDDG(client, model_name, description_temperature, description_words)`, `profile_dataframe` devuelve `(texto, notas)` con la cobertura temporal en las notas, `describe_dataset(dataset_sample, dataset_profile, use_profile)` devuelve `(prompt, descripcion)`, las cinco claves y `_system_message` existen como atributos de instancia de `description_generator`.

Precisiones que el plan debe respetar (no cambian la spec):

1. `describe_dataset` tiene `use_profile=False` por defecto; `tech.md` lo muestra con `True`. El orquestador lo pasa siempre explícito.
2. `dataset_sample` es `str` (CSV), no `DataFrame` (§4).
3. `introduction` y `profile_instruction` pasan por `str.format`: conservan `{dataset_sample}` y `{dataset_profile}`, y toda llave literal se duplica (§5).
4. AutoDDG descarta `response.model`: la versión del modelo solo se captura envolviendo el cliente OpenAI (§7, §10). Para Claude Code no existe: `modelo_version: null`, POR VERIFICAR (T02-09).
5. `ClaudeCodeClient` no ignora la temperatura en silencio: emite un aviso si es distinta de 0.0 (§8). Se le pasa 0.0.
6. El muestreo interno (GEN-005) tiene condición exacta y rastro textual (§9); deja de ser POR VERIFICAR.
7. `datos.md` no da el identificador de modelo de Claude; el ejemplo de la documentación de `ClaudeCodeClient` usa `"claude-sonnet-5-5"` (`llm/cli.py:123`) y `""` mantiene el modelo por defecto del CLI. Decisión del grupo (T02-08).
