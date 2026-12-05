# Spec 05: API e interfaz. Requisitos

Trazabilidad a la materia: MAT-10, MAT-09 (matriz en la interfaz), MAT-16 (demo), TEMA-3, TEMA-4. Rúbrica: V1 (demo), V3 (matriz), V4 (interfaz).

## Glosario

- **Descripción guardada**: línea real de `data/descriptions/descriptions.jsonl`.
- **Perfil subido**: perfil de verdad calculado al vuelo sobre un CSV que carga el usuario; vive en memoria.
- **Verificador**: modelo elegido (`mejor`, `arbol_decision`, `random_forest` o `reglas`).
- **Ejemplo de prueba**: dato con `datos_origen: fixture`.

## Historias de usuario

- **U1.** Como docente, quiero cargar un CSV o elegir una tabla del corpus, escribir una descripción y ver si el verificador detecta un error y dónde, para evaluar la propuesta en vivo.
- **U2.** Como docente, quiero ver la matriz de confusión absoluta y normalizada y las métricas en la misma interfaz.
- **U3.** Como anotador, quiero ver un ítem a la vez sin el modelo ni las reglas y guardar mi anotación.
- **U4.** Como presentador, quiero que la demo funcione sin claves ni red.

## Criterios de aceptación (EARS)

### API

- **INT-001.** THE SYSTEM SHALL exponer una API FastAPI en `127.0.0.1` con los endpoints del diseño bajo `/api` y `GET /api/salud` que indique versión, modelos disponibles, presencia de `metrics.json` y si hay claves de generación configuradas (sin mostrar las claves).
- **INT-002.** WHEN el usuario envía `POST /api/perfil` con un CSV, THE SYSTEM SHALL normalizar (formato de fecha y separador decimal indicados o por defecto `DD/MM/AAAA` y coma), excluir columnas con patrón de identificador personal, calcular el perfil de verdad sobre el archivo completo y devolver un `perfil_id` y el resumen. IF el archivo supera `tamano_max_mb` (configurable; valor POR DECIDIR), OR IF la codificación no se puede decodificar, OR IF los datos contradicen el formato de fecha, THEN THE SYSTEM SHALL responder 422 con el motivo.
- **INT-003.** WHEN el usuario pide `GET /api/corpus` o `GET /api/perfiles/{perfil_id}/columnas`, THE SYSTEM SHALL listar las tablas del corpus (de `data/profiles/`) o las columnas del perfil con `clave`, `tipo_logico`, `es_codigo`, `pct_nulos` y `n_unicos`, y SHALL indicar las columnas excluidas sin mostrar valores.
- **INT-004.** WHEN el usuario pide `POST /api/descripciones/generar` con una columna y un modelo, IF hay cliente y claves disponibles, THEN THE SYSTEM SHALL generar la descripción con el generador del spec 02 y devolverla con sus metadatos sin guardarla en `descriptions.jsonl`. IF faltan claves o el servicio no responde, THEN THE SYSTEM SHALL responder 503 con un mensaje en español que sugiera elegir una descripción guardada.
- **INT-005.** WHEN el usuario envía `POST /api/verificar` con una columna y una descripción, THE SYSTEM SHALL devolver `etiqueta`, `probabilidad` (null para `reglas`), `umbral`, `modelo` utilizado, las reglas activadas con el fragmento señalado (texto, inicio y fin), las reglas no evaluables y los features con los que decidió. THE SYSTEM SHALL usar el mismo código de `src/ia5/prediccion.py` que el comando `python -m ia5 predict`.
- **INT-006.** WHEN el usuario pide `GET /api/descripciones` para una tabla y columna, THE SYSTEM SHALL devolver las descripciones guardadas (de los tres modelos) sin requerir claves ni red. IF se trabaja con descripciones `fixture`, THEN THE SYSTEM SHALL rotularlas con `datos_origen: fixture`.
- **INT-007.** WHEN el usuario pide `GET /api/metricas`, THE SYSTEM SHALL devolver el contenido de `reports/metrics.json` con `datos_origen`. IF el archivo no existe, THEN THE SYSTEM SHALL responder 404 con un mensaje que indique el comando que lo genera, sin valores de relleno.
- **INT-008.** WHEN el usuario pide `GET /api/anotacion/siguiente?anotador=<id>`, THE SYSTEM SHALL devolver el siguiente ítem pendiente de la hoja de ese anotador con el progreso, sin modelo generador, condición, reglas ni features. WHEN envía `POST /api/anotacion`, THE SYSTEM SHALL validar los valores y la coherencia `etiqueta` frente a `err_*` y `otro_error`, y escribir la fila en la hoja de forma atómica. IF la hoja no existe, THEN THE SYSTEM SHALL responder 404 con el comando que la crea.

### Interfaz

- **INT-009.** THE SYSTEM SHALL ofrecer la vista **Verificar** con: subir un CSV o elegir una tabla del corpus, elegir columna, ingresar una descripción, elegir una guardada o generar una nueva, elegir verificador y ejecutar. La respuesta SHALL mostrar etiqueta, probabilidad, umbral, fragmento resaltado dentro de la descripción por cada regla activada y la tabla de features.
- **INT-010.** THE SYSTEM SHALL ofrecer la vista **Resultados** con la matriz de confusión absoluta y la normalizada del modelo elegido y de las líneas base, métricas por clase y macro con intervalos, comparación contra las reglas, tasas de error por modelo y por tipo, y precisión y recall de las reglas por tipo, todo tomado de `GET /api/metricas`. Los ejes SHALL rotularse «Etiqueta real (anotación manual)» y «Etiqueta predicha» y cada celda SHALL mostrar su valor numérico.
- **INT-011.** THE SYSTEM SHALL ofrecer la vista **Anotar** con el ítem actual, el resumen del perfil de verdad, casillas para los cinco tipos y `otro_error`, fragmento, etiqueta derivada de las casillas, `no_verificable`, `duda`, notas y un campo de texto para el nombre del anotador.
- **INT-012.** IF algún dato mostrado tiene `datos_origen: fixture`, THEN THE SYSTEM SHALL mostrar de forma visible «EJEMPLO DE PRUEBA» y SHALL NOT presentar esos datos en la vista Resultados.
- **INT-013.** IF una llamada a la API falla, THEN THE SYSTEM SHALL mostrar el mensaje del servidor en español, sin cerrar la vista y sin valores de relleno.
- **INT-016.** THE SYSTEM SHALL asociar cada control con su etiqueta, permitir la navegación con teclado, usar un contraste legible y mostrar en la matriz los números en las celdas y no solo el color.

### Operación

- **INT-014.** THE SYSTEM SHALL escuchar solo en `127.0.0.1`, permitir CORS únicamente para el origen local de Vite, no exigir autenticación, no guardar en disco los CSV subidos (memoria con tiempo de vida `ttl_perfil_min`) y no devolver claves ni rutas absolutas en ninguna respuesta.
- **INT-015.** THE SYSTEM SHALL incluir pruebas de la API (`pytest` con `TestClient`) y de componentes web, que no usen red ni claves.
- **INT-017.** WHEN el usuario verifica una descripción de una columna del corpus, THE SYSTEM SHALL responder en 3 segundos o menos en el equipo de desarrollo. Esta meta es propuesta y se mide en T05-17.
- **INT-018.** WHEN existe `web/dist/`, THE SYSTEM SHALL servir la interfaz desde la misma aplicación FastAPI con un solo comando de arranque, y en desarrollo SHALL permitir Vite con proxy a la API.

## Riesgos y puntos POR VERIFICAR

| Punto | Tarea |
|---|---|
| Valores de `tamano_max_mb` y `ttl_perfil_min` | T05-03 |
| Con CSV subidos la regla UNIDADES no es evaluable salvo que el usuario indique la unidad | T05-04 |
| La columna temporal principal de un CSV subido se infiere o la elige el usuario | T05-03 |
| Hasta que existan descripciones reales anotadas, la demo solo puede usar ejemplos rotulados | T05-18 |
| Vitest y React Testing Library como herramientas de prueba web: POR CONFIRMAR | T05-09 |
