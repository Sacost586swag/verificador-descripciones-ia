---
inclusion: always
---

# Alcance de la vertical

## Regla de entrada

Toda tarea debe trazar a un requisito de la materia (ID `MAT-xx` o `TEMA-x` en `docs/trazabilidad.md`). Lo que no trace, no entra. Antes de añadir una función, nombra el requisito que cubre. Si no hay ninguno, pregunta al grupo.

## Dentro

- Descripciones en español de columnas de datasets tabulares de datos abiertos del Ecuador.
- Perfil estadístico de verdad calculado con código propio.
- Reglas de verificación (línea base) y un clasificador propio entrenado por nosotros.
- Anotación manual, evaluación, interfaz de demostración y reproducibilidad.

## Fuera

Chatbots, búsqueda de datasets, RAG, fine-tuning de LLM, usar un LLM como juez o como verificador, login, usuarios, base de datos, pagos, despliegue en la nube y otros idiomas.

## Casos frecuentes de desvío

| Idea | Decisión |
|---|---|
| Un LLM que revise las descripciones | Fuera. Solo prompting no cumple la materia y está excluido |
| Cuentas de usuario para anotar | Fuera. El anotador se identifica con un campo de texto |
| Guardar subidas en una base de datos | Fuera. Las subidas viven en memoria o en un directorio temporal |
| Verificar descripciones en inglés | Fuera |
| Elegir hiperparámetros viendo el test | Prohibido (ver `experimento-ml.md`) |
| Gráficos extra sin uso en el artículo | No se hacen. Las figuras listadas en el spec 04 son las únicas |
| Pipeline de despliegue o CI en la nube | Fuera |

## Cambios de alcance

Un cambio de alcance se propone por escrito con el requisito de la materia que lo justifica, se registra en `docs/trazabilidad.md` y lo aprueba el grupo. Un agente no amplía el alcance por su cuenta ni empieza refactors o revisiones que nadie pidió.

## Datos

Meta: 15 o más familias de esquema distinto y 150 o más columnas. Varios años de un mismo dataset, o archivos con cabeceras casi iguales, son UNA familia. Si no se alcanza la meta, se reporta lo alcanzado. No se rellena con datos inventados.
