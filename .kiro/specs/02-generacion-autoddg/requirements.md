# Spec 02: Generación con AutoDDG. Requisitos

Trazabilidad a la materia: TEMA-2, MAT-01 (genera los datos que el verificador aprende a juzgar), MAT-03, MAT-11.

## Glosario

- **Generador**: AutoDDG en el commit fijado, con un cliente de modelo.
- **Condición**: `con_perfil` (AutoDDG recibe su perfil) o `sin_perfil` (`use_profile=False`).
- **Piloto**: 60 descripciones (20 columnas por 3 modelos) que se anotan antes de la generación completa.
- **Perfil de AutoDDG**: texto que arma `profile_dataframe`. No es el perfil de verdad (spec 01).

## Historias de usuario

- **U1.** Como investigador, quiero generar descripciones en español de una columna con tres modelos distintos, para medir sus errores.
- **U2.** Como investigador, quiero guardar con cada descripción el prompt, el modelo, su versión, la temperatura y la fecha, para poder auditar y reproducir el análisis.
- **U3.** Como investigador, quiero un piloto de 60 descripciones antes de gastar la generación completa, para comprobar que el experimento produce suficientes errores.
- **U4.** Como investigador, quiero que ningún dato personal salga hacia un modelo externo.

## Criterios de aceptación (EARS)

### Dependencia fijada

- **GEN-001.** WHEN se ejecuta la suite de pruebas, THE SYSTEM SHALL comprobar que AutoDDG está instalado desde el commit `f286ac697bdb0a199eac1ce0778401f30341b4bb` y fallar si no coincide.
- **GEN-002.** WHEN se aplican los prompts en español, THE SYSTEM SHALL reemplazar `description_generator._prompt_segments` con las cinco claves `introduction`, `profile_instruction`, `semantic_instruction`, `topic_instruction`, `closing_instruction` y reemplazar `description_generator._system_message`, leyendo los textos de `configs/prompts_es.yaml`. IF el objeto de AutoDDG no tiene esos atributos o su conjunto de claves difiere del esperado, THEN THE SYSTEM SHALL fallar con un error que nombre lo que cambió, y la prueba de reemplazo SHALL fallar.
- **GEN-003.** WHEN se va a generar la descripción de una columna, THE SYSTEM SHALL reescribir el segmento `introduction` con el nombre de la columna objetivo antes de cada llamada, de modo que ninguna llamada reutilice la columna de la anterior.

### Entradas

- **GEN-004.** THE SYSTEM SHALL construir la entrada del generador con tres elementos: el nombre de la columna objetivo, la muestra de 20 filas de `data/samples/` y el perfil de AutoDDG calculado con `profile_dataframe` sobre la tabla normalizada y sin columnas excluidas.
- **GEN-005.** WHEN `profile_dataframe` se ejecuta sobre una tabla que AutoDDG muestrea internamente (trampa 3), THE SYSTEM SHALL registrar `autoddg_muestreo: true` en cada descripción de esa tabla. La forma de detectarlo es POR VERIFICAR (tarea T02-03).
- **GEN-013.** WHEN se prepara cualquier llamada a un modelo (externo o local), IF la muestra o el texto del perfil contiene una columna excluida o un valor con formato de cédula, RUC o correo, THEN THE SYSTEM SHALL abortar la llamada y registrar el motivo sin enviar nada.

### Modelos y clientes

- **GEN-006.** THE SYSTEM SHALL generar con tres modelos configurados en `configs/models.yaml`: Claude por `ClaudeCodeClient`, un modelo de OpenRouter y un modelo pequeño local de Ollama. Los identificadores de modelo SHALL residir solo en la configuración.
- **GEN-007.** THE SYSTEM SHALL construir los clientes de OpenRouter y Ollama con `openai.OpenAI(base_url, api_key)` y leer las claves y URLs solo desde variables de entorno (`.env`). IF falta una variable requerida, THEN THE SYSTEM SHALL omitir ese modelo con un mensaje claro y continuar con los demás.
- **GEN-010.** WHEN el cliente es `ClaudeCodeClient`, THE SYSTEM SHALL registrar `temperatura_efectiva: null` porque el cliente ignora la temperatura, y SHALL aplicar la misma `temperatura` solicitada a OpenRouter y Ollama.

### Registro

- **GEN-008.** WHEN termina una generación, THE SYSTEM SHALL añadir una línea a `data/descriptions/descriptions.jsonl` con los campos del diseño, incluidos prompt completo, mensaje de sistema, alias y identificador del modelo, versión, temperatura solicitada y efectiva, condición, fecha UTC, commit de AutoDDG, semilla de la muestra, `datos_origen` y `piloto`.
- **GEN-009.** WHEN el usuario ejecuta `python -m ia5 generate`, THE SYSTEM SHALL generar una descripción por cada combinación de columna descriptible y modelo configurado (unas 450 en total), SHALL omitir las combinaciones que ya tienen estado `ok` y SHALL poder reanudarse tras una interrupción sin duplicar líneas. El identificador `id_descripcion` SHALL derivarse de familia, archivo, columna, modelo y condición.
- **GEN-014.** IF el texto generado no está en español según una comprobación configurable (proporción de palabras vacías del español), THEN THE SYSTEM SHALL reintentar hasta `reintentos` veces y, si persiste, registrar `estado: fallo_idioma`.
- **GEN-015.** IF una llamada falla (tiempo agotado, límite de uso, respuesta vacía), THEN THE SYSTEM SHALL reintentar con espera creciente hasta `reintentos` veces y registrar `estado: fallo` con el mensaje. THE SYSTEM SHALL NOT descartar en silencio ninguna combinación.
- **GEN-016.** THE SYSTEM SHALL tratar `descriptions.jsonl` como archivo versionado de entrada para el resto del pipeline, y `reproduce` SHALL NOT invocar a `generate` ni requerir red o claves.

### Piloto y condición

- **GEN-011.** WHEN el usuario ejecuta `python -m ia5 generate --piloto`, THE SYSTEM SHALL elegir con semilla 42 20 columnas repartidas entre familias y tipos lógicos, guardarlas en `data/descriptions/piloto.json` y generar sus 60 descripciones con `piloto: true`.
- **GEN-012.** WHEN el piloto está anotado, IF menos del 20 % de las 60 descripciones tiene `con_error`, THEN THE SYSTEM SHALL permitir generar el piloto en condición `sin_perfil` para las mismas 20 columnas y 3 modelos y mostrar ambas tasas lado a lado. WHEN el grupo registra su decisión en `docs/decision_piloto.md`, THE SYSTEM SHALL fijar `condicion_generacion` y `congelado: true` en `configs/models.yaml` y SHALL rechazar `generate` con una condición distinta de la congelada.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea |
|---|---|
| Versión de Python compatible con el commit de AutoDDG | T02-01 |
| Firma real de `describe_dataset`, formato de `dataset_sample`, métodos del cliente OpenAI que AutoDDG usa, interfaz de `ClaudeCodeClient` | T02-03 |
| Cómo obtener la versión del modelo en Claude Code y en Ollama | T02-03, T02-09 |
| Umbral de muestreo interno de AutoDDG (trampa 3) y cómo detectarlo | T02-03 |
| Identificadores de los modelos de OpenRouter y de Ollama | T02-08 |
| Valores de `description_words` y `temperatura` | T02-14 (decididos con el piloto) |
| El piloto cuenta como parte de las 450 solo si la condición no cambia | T02-17 |
| Criterio exacto para elegir entre `con_perfil` y `sin_perfil`: lo fija el grupo por escrito antes de ver la tasa `sin_perfil` | T02-17 |
