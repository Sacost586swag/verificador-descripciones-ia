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
