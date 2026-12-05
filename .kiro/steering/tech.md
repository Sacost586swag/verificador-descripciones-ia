---
inclusion: always
---

# Tecnología

## Stack

- Python 3.11 o 3.12 (versión exacta: POR VERIFICAR contra los requisitos de AutoDDG; tarea T02-01).
- pandas, scikit-learn, joblib, matplotlib, FastAPI. Web: React, Vite, TypeScript, Tailwind.
- Versiones fijadas: `openai==1.61.0` y `scikit-learn==1.6.1` (las fija AutoDDG). El resto de versiones: POR VERIFICAR; se fijan con el entorno real en T06-01.
- Dependencias derivadas que habrá que confirmar: uvicorn, python-multipart, pydantic, pyyaml, python-dotenv, openpyxl (diccionarios XLSX), charset-normalizer, pytest, httpx.
- Sin base de datos, sin login, sin despliegue en la nube. Todo corre en local.

## AutoDDG (generador y primer perfilador)

- Instalar desde git en el commit fijado: `autoddg @ git+https://github.com/VIDA-NYU/AutoDDG@f286ac697bdb0a199eac1ce0778401f30341b4bb`. La versión 0.1.2 de PyPI no sirve.
- No depender del PR #15 (verificador de números), no fusionado.
- API: `AutoDDG(client, model_name, description_temperature, description_words)`; `profile_dataframe(df)` devuelve `(texto_perfil, notas_semanticas)`, con la cobertura temporal en las notas; `describe_dataset(dataset_sample, dataset_profile, use_profile=True)` devuelve `(prompt, descripcion)`.
- Clientes: `openai.OpenAI(base_url=..., api_key=...)` para OpenRouter y Ollama; `ClaudeCodeClient()` para Claude Code (ignora la temperatura).
- Los prompts de AutoDDG están en inglés. Para generar en español se reemplazan `description_generator._prompt_segments` (claves `introduction`, `profile_instruction`, `semantic_instruction`, `topic_instruction`, `closing_instruction`) y `description_generator._system_message`. Son atributos privados: debe existir una prueba que falle si cambian. La línea «Target length: approximately N words.» queda en inglés.
- AutoDDG describe datasets completos. El segmento `introduction` nombra la columna objetivo y se reescribe antes de cada llamada. No compartir una instancia entre hilos.

## Trampas de AutoDDG (se tratan en `normalize` y `profile`)

1. Lee `01/03/2023` como mes/día. Normalizar fechas a ISO antes de perfilar.
2. Trata `1234,50` como texto. Normalizar decimales antes de perfilar.
3. Si el dataframe supera unos 5 MB, perfila una muestra. La VERDAD de referencia se calcula con código propio sobre el archivo completo.
4. Calcula media y desviación de códigos numéricos (cantón, categoría). No se corrige en el generador porque es una fuente real de errores de tipo. El perfil de verdad marca la columna como código.

## Reglas de implementación

- Identificadores del código en español, ASCII, `snake_case`. Los nombres de los comandos del CLI son los fijados en el contrato.
- Semilla global 42 en muestreo, partición, validación cruzada, modelos, bootstrap, aumento y barajado de la hoja de anotación.
- Claves solo en `.env` (se versiona `.env.example`). Nunca en código, logs ni respuestas de la API.
- Pruebas con `pytest`, sin red y sin claves. Los datos de pruebas unitarias viven en `tests/fixtures/` con el prefijo `FIXTURE_`.
- Los módulos de AutoDDG se importan de forma diferida (dentro de las funciones de generación) para que `reproduce` funcione sin AutoDDG instalado.
- Los modelos entrenados se guardan con `joblib` y llevan metadatos con la versión de scikit-learn. Cargar con otra versión produce un error explícito.

## Comandos (contrato)

`python -m ia5 <download|normalize|profile|generate|rules|annotation-sheet|merge-annotations|features|split|augment|train|evaluate|figures|predict|reproduce>`

`reproduce` regenera métricas y figuras desde los archivos versionados, sin red ni claves.

## API y entorno

Variables en `.env` (nombres propuestos): `OPENROUTER_API_KEY`, `OLLAMA_BASE_URL`. Claude Code usa su propia sesión local. La API escucha solo en `127.0.0.1`.
