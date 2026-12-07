# Declaración de uso de IA

Plantilla para el anexo del artículo y para la entrega del repositorio. Proyecto IA5, ICC604, Universidad del Azuay.

## Cómo se usa

1. Cada vez que una IA produce un artefacto del proyecto (código, documento, texto), se añade una entrada nueva con el modelo del bloque «Plantilla de entrada» al final de este documento.
2. La herramienta, el prompt y el resultado pueden registrarse por el agente o por la persona que hizo la consulta.
3. **La verificación por ejecución propia y el aporte del grupo los escribe siempre una persona.** Ningún agente llena esos dos campos. Mientras estén vacíos, la entrada se considera no verificada y el artefacto no se cita como resultado.
4. La verificación por ejecución propia indica qué comando o procedimiento se ejecutó, qué salió y quién lo hizo. «Lo leí» no es verificación.
5. El aporte del grupo describe qué decidió, corrigió, escribió o descartó el grupo.
6. Antes de entregar, se copia la tabla de entradas al anexo del artículo.

## Dos clases de uso de IA en este proyecto

| Clase | Qué es | Dónde se documenta |
|---|---|---|
| A. IA como asistente de desarrollo y redacción | Kiro u otra herramienta que escribe código, specs o documentos | **Este documento** |
| B. IA como objeto de estudio | Los tres modelos generadores de descripciones (Claude vía Claude Code, un modelo de OpenRouter y un modelo local de Ollama) | El artículo (método) y `data/descriptions/descriptions.jsonl`, que guarda prompt, modelo, versión, temperatura y fecha de cada descripción |

Ninguna IA actúa como juez ni como verificador de las descripciones. La verificación la hacen las reglas y el clasificador entrenado por el grupo, y la anotación es 100 % manual.

## Reglas vigentes

Estas reglas están en `.kiro/steering/integridad-academica.md`:

- Ningún agente inventa ni rellena etiquetas, métricas, resultados o referencias.
- La IA no genera la bibliografía.
- Los datos de prueba se rotulan como tales y nunca llegan a `reports/`.
- Todo número reportado sale de un comando ejecutable.

## Datos enviados a modelos externos

Antes de enviar muestras a un modelo externo se eliminan columnas con RUC, cédula, nombres o razón social. Se envían muestras de 20 filas de archivos de datos abiertos. Se excluyen el catastro RUC por provincia y el listado de empresas fantasmas. Detalle y verificación: spec 01 (DAT-005, DAT-006) y spec 02 (GEN-013).

## Índice de entradas

| ID | Fecha | Herramienta | Artefactos | Verificación llena | Aporte llenó |
|---|---|---|---|---|---|
| UIA-001 | (llenar) | Kiro IDE | Steering, specs y docs iniciales | No | No |
| UIA-002 | 2026-12-05 | Claude Code | Spec 01: plan, módulos, pruebas, configuración, perfiles y muestras | No | No |
| UIA-003 | 2026-12-06 | Claude Code | Spec 02: `docs/autoddg_interfaz.md` y código de generación, con `configs/prompts_es.yaml` | No | No |
| UIA-004 | 2026-12-06 | Claude Code (subagente Claude Sonnet) con skills de diseño | Spec 05, parte web: `web/`, `web/DESIGN.md`, pruebas Vitest y notas en `docs/trazabilidad.md` | No | No |
| UIA-005 | 2026-12-07 | Kiro IDE | Specs 04, 05 (API) y 06: partición, entrenamiento, evaluación, figuras, augment, API FastAPI, predict, reproduce, README y documentos de apoyo | No | No |

## Entradas

### UIA-001

| Campo | Contenido |
|---|---|
| Fecha | (llenar) |
| Herramienta | Kiro IDE. Modelo indicado por el contexto de la sesión: Claude Sonnet 5.5. Versión exacta del modelo: (confirmar en la interfaz) |
| Sesión | `sess_5e7f4f9f-5489-473f-a5e3-a402b4f35b16` |
| Rol | Asistente de desarrollo: redacción de documentos de especificación. No escribió código ni ejecutó comandos |
| Prompt | Mensaje inicial del grupo (rol de arquitecto de software y de experimentos de ML; proyecto, vertical, requisitos de la materia, base AutoDDG, datos, decisiones cerradas, contratos y entregables de ese turno). **Texto íntegro: pegar aquí el mensaje enviado en la sesión.** |
| Resultado | Se crearon: `.kiro/steering/{product,tech,structure,alcance,integridad-academica,experimento-ml,datos,frontend}.md`; `.kiro/specs/01-datos-y-perfil` a `06-reproducibilidad-entregables` (cada uno con `requirements.md`, `design.md` y `tasks.md`); `docs/guia_anotacion.md`; `docs/declaracion_uso_ia.md`; `docs/trazabilidad.md` |
| Verificación por ejecución propia | (vacío: lo llena el grupo) |
| Aporte del grupo | (vacío: lo llena el grupo) |

Nota para quien llene esta entrada: los ejemplos de `docs/guia_anotacion.md` los escribió la IA como ilustraciones con valores inventados. La verificación debería incluir la lectura de la guía, la comprobación de que ningún ejemplo se confunde con datos reales y el registro de la versión congelada tras el piloto.

### UIA-002

| Campo | Contenido |
|---|---|
| Fecha | 2026-12-05 (fecha de registro de la entrada) |
| Herramienta | Claude Code. Modelo orquestador: Claude Opus 5.5. Implementación y revisión con subagentes Claude Sonnet. Skills usadas: superpowers (writing-plans, subagent-driven-development), ponytail y caveman (esta última solo en la conversación) |
| Sesión o enlace | (llenar) |
| Rol | Asistente de desarrollo: plan, código, pruebas y documentación del spec 01 |
| Prompt | El encargo del grupo pidió construir el repositorio según `.kiro/steering` y `.kiro/specs`. Para el spec 01 pidió descarga, normalización, exclusión de columnas sensibles, tipos, perfil de verdad, muestreo, diagnóstico H1 a H6, comando `profile` y resumen del corpus, con TDD, semilla 42 y sin inventar datos. Resumen fiel; el texto íntegro no está pegado aquí |
| Resultado | Plan `docs/superpowers/plans/2026-12-04-01-datos-y-perfil.md`. Módulos `src/ia5/{azar,config,descarga,normalizacion,exclusion,tipos,perfilado,muestreo,corpus,cli}.py`. Pruebas en `tests/` (192 pasan). `configs/sources.yaml` (borrador con URLs leídas de las páginas oficiales del SRI; licencias por verificar), `docs/hallazgos_datos.md`, `data/profiles/` (36 perfiles, `diagnostico.json`, `resumen_corpus.json` y manifiesto) y `data/samples/`. Commits del rango 242ecb5..c77c5c6 en la rama `construccion`. Ninguna anotación, métrica ni referencia fue generada |
| Verificación por ejecución propia | (vacío: lo llena el grupo) |
| Aporte del grupo | (vacío: lo llena el grupo) |

### UIA-003

| Campo | Contenido |
|---|---|
| Fecha | 2026-12-06 (fecha de registro de la entrada) |
| Herramienta | Claude Code. Orquestación: Claude Opus 5.5. Construcción del plan 02 y ola de arreglos: subagente Claude Sonnet 5.5. Los commits llevan `Co-Authored-By: Claude Opus 5.5` por instrucción del orquestador; la persona que llena la entrada confirma el modelo real |
| Sesión o enlace | (llenar) |
| Rol | Asistente de desarrollo del spec 02 (generación con AutoDDG) |
| Prompt | El encargo pidió ejecutar las tareas no humanas del plan `docs/superpowers/plans/2026-12-04-02-generacion-autoddg.md` con TDD, sin red, sin claves y sin llamadas reales a modelos. Tarea 1: leer el código instalado de AutoDDG (commit `f286ac6`) y documentar su interfaz con citas `archivo:línea`. Resumen fiel; el texto íntegro no está pegado aquí |
| Resultado | `docs/autoddg_interfaz.md` (BORRADOR; revisión humana T02-03 pendiente). Redacción de `configs/prompts_es.yaml`: traducción de los cinco segmentos y del mensaje de sistema de AutoDDG; revisión humana T02-05 pendiente. Ningún dato, etiqueta, métrica ni referencia fue generado. El DOI de AutoDDG viene del encargo y falta que una persona lo verifique |
| Verificación por ejecución propia | (vacío: lo llena el grupo) |
| Aporte del grupo | (vacío: lo llena el grupo) |

### UIA-004

| Campo | Contenido |
|---|---|
| Fecha | 2026-12-06 (fecha de registro de la entrada) |
| Herramienta | Claude Code. Construcción por subagente Claude Sonnet 5.5, orquestado por Claude Opus 5.5. Skills de diseño invocadas: `ui-ux-pro-max` (búsqueda de sistema de diseño y dominios `ux`, `chart` y `gsap`), `impeccable` (modo Operate, `context`, `craft-floor`, capturas con `shot` y `detect`) y `design-taste-frontend` (solo reglas anti-plantilla). No hay skill GSAP independiente ni MCP ReactBits conectado, y no se sustituyeron |
| Sesión o enlace | (llenar) |
| Rol | Asistente de desarrollo de la parte web del spec 05 (tareas T05-09 a T05-15) y de la dirección de diseño de la interfaz |
| Prompt | El encargo pidió construir `web/` (Vite, React, TypeScript estricto, Tailwind y Vitest) según el plan `docs/superpowers/plans/2026-12-04-05-api-interfaz.md`, tareas 9 a 16: andamiaje, cliente tipado, dirección de diseño, vistas Verificar, Resultados y Anotar, banner de ejemplo y pruebas sin red. Pidió aplicar las skills de diseño, sin librerías de animación ni de gráficos, sin inventar números y con la vista Anotar ciega. Después pidió una ola de arreglos tras la revisión (perfil del corpus, bloqueo de datos distintos de `real`, validación del formato de métricas, `ic95` anidado y límite de errores). Resumen fiel; el texto íntegro no está pegado aquí |
| Resultado | `web/` con las tres vistas, los componentes `MatrizConfusion`, `FragmentoResaltado`, `TablaMetricas`, `BannerEjemplo` y `EstadoVacio`, cliente tipado, `web/DESIGN.md` con tokens y pares de contraste, y 83 pruebas Vitest sin red (datos de prueba rotulados `FIXTURE_`, nunca de `reports/`). Aprobación de dependencias web y dependencias de infraestructura en `docs/trazabilidad.md`, sección 6. Ningún dato, etiqueta, métrica ni referencia fue generado. Falta probar contra la API real, a 375 px y con lector de pantalla |
| Verificación por ejecución propia | (vacío: lo llena el grupo) |
| Aporte del grupo | (vacío: lo llena el grupo) |

### UIA-005

| Campo | Contenido |
|---|---|
| Fecha | 2026-12-07 (fecha de registro de la entrada) |
| Herramienta | Kiro IDE. Modelo indicado por el contexto de la sesión: Claude Sonnet 5.5. Versión exacta del modelo: (confirmar en la interfaz) |
| Sesión o enlace | (llenar) |
| Rol | Asistente de desarrollo: continuación de la construcción del proyecto (tareas de agente de los specs 04, 05 y 06) |
| Prompt | El grupo pidió terminar la construcción respetando las decisiones ya tomadas, saltando las tareas que requieren una persona, y después subir el repositorio a GitHub sin archivos sensibles ni credenciales. Resumen fiel; el texto íntegro no está pegado aquí |
| Resultado | Spec 04: configs/entrenamiento.yaml, src/ia5/{particion,entrenamiento,evaluacion,aumento,figuras}.py, comandos split, 	rain, evaluate, ugment y igures, y sus pruebas. Spec 05: src/ia5/{prediccion,perfil_subido}.py, paquete src/ia5/api/ y comando predict. Spec 06: src/ia5/{reproducir,fuentes}.py, comandos eproduce y eproduce --check, README.md, docs/{guion_demo,mapa_numeros_articulo,medidas_interfaz}.md y pruebas de semillas y de secretos. Todos los datos de las pruebas son FIXTURE_ y viven en directorios temporales. Ningún dato, etiqueta, métrica ni referencia fue generado: eports/, models/, data/annotations/ y data/descriptions/ siguen sin contenido real |
| Verificación por ejecución propia | (vacío: lo llena el grupo) |
| Aporte del grupo | (vacío: lo llena el grupo) |
## Plantilla de entrada

Copiar este bloque, cambiar el ID y llenar.

### UIA-NNN

| Campo | Contenido |
|---|---|
| Fecha | AAAA-MM-DD |
| Herramienta | Nombre, versión y modelo |
| Sesión o enlace | Identificador o ruta del historial |
| Rol | Qué se le pidió (código, prueba, texto, revisión) |
| Prompt | Texto íntegro o ruta del archivo que lo contiene |
| Resultado | Qué entregó y en qué archivos quedó |
| Verificación por ejecución propia | (vacío hasta que una persona ejecute y anote: comando, resultado, quién, fecha) |
| Aporte del grupo | (vacío hasta que el grupo lo escriba: qué decidió, corrigió, escribió o descartó) |
