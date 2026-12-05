# Spec 02: Generación con AutoDDG. Diseño

## Arquitectura

```mermaid
sequenceDiagram
  participant CLI as ia5 generate
  participant G as generacion.py
  participant E as entradas (muestra + df normalizado)
  participant A as AutoDDG (commit fijado)
  participant P as prompts_es.py
  participant C as cliente (Claude Code / OpenRouter / Ollama)
  participant R as registro.py (descriptions.jsonl)
  CLI->>G: familias, modelos, condicion, piloto?
  G->>R: leer ids con estado ok
  loop por archivo principal
    G->>E: cargar processed sin columnas excluidas
    G->>A: profile_dataframe(df) (con caché)
    A-->>G: texto_perfil, notas
  end
  loop por columna descriptible y modelo
    G->>G: verificación de datos personales
    G->>P: aplicar_prompts(columna)
    G->>A: describe_dataset(muestra, perfil, use_profile)
    A->>C: llamada con el prompt en español
    C-->>A: texto
    A-->>G: prompt, descripcion
    G->>G: comprobar idioma, reintentos
    G->>R: añadir línea (ok o fallo)
  end
```

El generador no escribe etiquetas ni invoca a las reglas. La salida de esta etapa es solo texto más metadatos.

## Módulos (`src/ia5/`)

| Módulo | Responsabilidad |
|---|---|
| `prompts_es.py` | Lee `prompts_es.yaml`, valida las claves esperadas, reemplaza los atributos privados de AutoDDG y reescribe `introduction` por columna |
| `clientes.py` | Fábrica de clientes a partir de `models.yaml` y variables de entorno; adaptadores con interfaz común |
| `generacion.py` | Orquestación, caché del perfil de AutoDDG, reintentos, comprobación de idioma y de datos personales |
| `registro.py` | Lectura, escritura atómica (añadir línea, `fsync`) y validación del esquema de `descriptions.jsonl` |
| `piloto.py` | Selección de las 20 columnas del piloto y resumen de tasas con y sin perfil |

Importaciones de AutoDDG diferidas dentro de funciones, para que el resto del paquete funcione sin AutoDDG instalado.

## Esquemas de archivos

### `configs/models.yaml`

| Campo | Tipo | Notas |
|---|---|---|
| `condicion_generacion` | enum `con_perfil`, `sin_perfil` | |
| `congelado` | bool | `true` tras la decisión del piloto |
| `semilla_muestra` | int | 42 |
| `description_words` | int | POR DECIDIR en el piloto |
| `temperatura` | float | La misma para OpenRouter y Ollama |
| `reintentos` | int | |
| `espera_base_s` | float | Espera creciente entre reintentos |
| `tiempo_limite_s` | float | |
| `umbral_idioma` | float | Proporción mínima de palabras vacías del español |
| `modelos` | lista | Elementos abajo |

Elemento de `modelos`: `alias` (str: `claude`, `openrouter`, `ollama`), `cliente` (enum `claude_code`, `openai_compatible`), `model_id` (str o null, POR DECIDIR para openrouter y ollama), `base_url_env` (str o null), `api_key_env` (str o null), `version` (str o null), `temperatura_aplica` (bool).

### `configs/prompts_es.yaml`

`version` (int), `segmentos` (mapa con las cinco claves de AutoDDG, cada una str), `system_message` (str), `marcador_columna` (str, p. ej. el marcador que contiene `introduction`), `nota_longitud` (str, aviso de que «Target length» queda en inglés).

### `data/descriptions/descriptions.jsonl`

Una línea JSON por descripción.

| Campo | Tipo |
|---|---|
| `id_descripcion` | str (16 hex, derivado de familia, archivo, columna, modelo y condición) |
| `familia_id`, `archivo_id`, `columna` (clave canónica), `nombre_original` | str |
| `modelo_alias`, `modelo_id`, `modelo_version`, `proveedor` | str o null |
| `temperatura_solicitada` | float o null |
| `temperatura_efectiva` | float o null |
| `condicion` | enum `con_perfil`, `sin_perfil` |
| `description_words` | int |
| `prompt`, `system_message` | str |
| `descripcion` | str |
| `estado` | enum `ok`, `fallo`, `fallo_idioma`, `omitido_datos_personales` |
| `mensaje_error` | str o null |
| `intentos` | int |
| `fecha_utc` | str (ISO 8601) |
| `autoddg_commit` | str |
| `autoddg_muestreo` | bool o null (POR VERIFICAR) |
| `semilla_muestra` | int |
| `piloto` | bool |
| `analisis` | bool (false para piloto descartado por cambio de condición) |
| `datos_origen` | enum `real`, `fixture` |

### `data/descriptions/piloto.json`

`semilla` (int), `fecha_utc` (str), `columnas` (lista de `{familia_id, columna, tipo_logico}`).

## Prompts en español

Los cinco segmentos y el mensaje de sistema se redactan en español en `prompts_es.yaml` (tarea T02-04) y los revisa una persona (T02-05). Requisitos de contenido: el segmento `introduction` nombra la columna objetivo y pide describir solo esa columna; los demás conservan la función del original (instrucciones sobre el perfil, notas semánticas y tema). Para `sin_perfil` el segmento `profile_instruction` no se usa. «Target length: approximately N words.» queda en inglés porque se genera dentro de AutoDDG.

## Estado compartido y concurrencia

`aplicar_prompts` modifica atributos de una instancia. Cada modelo usa su propia instancia de `AutoDDG` y las llamadas son secuenciales por instancia. No se usan hilos sobre una misma instancia.

## Manejo de errores

| Situación | Comportamiento |
|---|---|
| Atributo privado ausente o claves distintas | `PromptsIncompatibles` con la diferencia; `generate` no empieza |
| Commit distinto del fijado | La prueba `test_autoddg_pin` falla; `generate` advierte |
| Falta variable de entorno de un modelo | Se omite ese modelo, se informa, los demás continúan |
| Llamada con error o respuesta vacía | Reintentos con espera creciente; luego `estado: fallo` |
| Texto no en español | Reintento; luego `fallo_idioma` |
| Dato personal en la entrada | `omitido_datos_personales`, nada sale de la máquina |
| Interrupción | Reanudación por `id_descripcion`; sin duplicados |
| `congelado: true` y condición distinta | `generate` aborta con mensaje |
| `descriptions.jsonl` con líneas corruptas | `registro` informa el número de línea y no continúa |

## Estrategia de pruebas

Cliente falso en `tests/fixtures/FIXTURE_cliente_falso.py` (rotulado como fixture, devuelve texto fijo y guarda los mensajes recibidos). Ninguna prueba usa red ni claves.

| Archivo | Prueba obligatoria |
|---|---|
| `test_prompts_es.py` | Falla si las claves de `_prompt_segments` difieren de las cinco esperadas o falta `_system_message`. Tras `aplicar_prompts`, el prompt enviado contiene el texto en español y el nombre de la columna. Dos llamadas seguidas con columnas distintas no reutilizan la anterior. Con `sin_perfil` no aparece el segmento de perfil |
| `test_autoddg_pin.py` | El commit instalado coincide con el fijado |
| `test_generacion.py` | Reanudación sin duplicados; estado `fallo` tras agotar reintentos; `fallo_idioma`; `temperatura_efectiva` nula con Claude Code; modelo omitido sin clave |
| `test_datos_personales.py` | Una columna excluida o un valor con formato de cédula detiene la llamada |
| `test_registro.py` | Esquema, escritura atómica, `id_descripcion` estable |
| `test_piloto.py` | Mismo piloto con semilla 42; 20 columnas; cobertura de familias |

## Decisiones y supuestos

- La etiqueta de error siempre se juzga contra el perfil de verdad, no contra el perfil que recibió el modelo. Si el modelo copia un número del perfil de AutoDDG que difiere del archivo completo (por muestreo), la descripción tiene error CIFRAS. `autoddg_muestreo` permite analizar ese caso.
- El perfil de AutoDDG se calcula una vez por archivo y se guarda en caché local (`data/processed/`, fuera de git). El prompt completo queda en `descriptions.jsonl`.
- Las descripciones del piloto con condición distinta de la congelada se conservan y se marcan `analisis: false`.
- La generación no es reproducible (los modelos no son deterministas). Por eso `descriptions.jsonl` se versiona y es la entrada de todo lo demás.
