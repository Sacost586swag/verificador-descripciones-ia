# Guion de la demostración en vivo

Objetivo: demo en vivo de 5 minutos o menos, sin red y sin claves, con subtítulos. Este documento es una lista de pasos para ensayar. No es la narración del video: el grupo la escribe y la graba (T06-17).

## Antes de grabar (preparación, fuera del tiempo del video)

1. Entorno: `python -m pip install -r requirements.txt` y `npm --prefix web ci`.
2. Construir la interfaz: `npm --prefix web run build`.
3. Comprobar que el repositorio está completo: `python -m ia5 reproduce --check` (todo en `OK`, sin `FALTA`).
4. Comprobar que se reproduce: `python -m ia5 reproduce` (resultado `OK`).
5. Desactivar la red y quitar las claves del entorno para confirmar que la demo no las necesita.
6. Arrancar: `python -m ia5.api` y abrir `http://127.0.0.1:8000`.
7. Tener a mano un CSV propio pequeño con una columna de fechas `DD/MM/AAAA` y una de importes con coma decimal.

## Orden sugerido y tiempo objetivo

| Minuto | Vista | Qué mostrar |
|---|---|---|
| 0:00 a 0:30 | Presentación | Tema IA5, qué se verifica (cinco tipos de error) y la regla de que ningún LLM etiqueta ni verifica |
| 0:30 a 2:00 | **Verificar** | Elegir una tabla del corpus y una columna. Elegir una descripción guardada de cada uno de los tres modelos. Ejecutar con «reglas» y con el mejor modelo. Señalar el fragmento resaltado, la regla activada, el valor citado y el esperado, la probabilidad y el umbral, y la tabla de features |
| 2:00 a 2:45 | **Verificar** con CSV propio | Subir el CSV, mostrar que se normalizan fechas y decimales y que las columnas con datos personales se excluyen sin mostrar valores. Escribir a mano una descripción con un error evidente y verificarla |
| 2:45 a 4:15 | **Resultados** | Matriz de confusión absoluta y normalizada con ejes rotulados, métricas por clase y macro con intervalos, comparación con la clase mayoritaria y con las reglas, tasas de error por modelo y por tipo |
| 4:15 a 4:45 | **Anotar** | Un ítem: se ve la descripción y el perfil de verdad, nunca el modelo ni el veredicto de las reglas |
| 4:45 a 5:00 | Cierre | Qué dicen los resultados, incluida cualquier limitación: si el clasificador no supera a las reglas, se dice |

## Qué columnas mostrar

Elegirlas con los resultados ya anotados a la vista, y escribir aquí cuáles (campo para el grupo):

- Una columna con error de tipo CIFRAS detectado por las reglas: (llenar)
- Una columna con un error que las reglas no ven y el clasificador sí, si existe: (llenar)
- Una columna correcta (`sin_error`) para mostrar que no hay falsa alarma: (llenar)

No se muestran ni se inventan ejemplos que no estén en `data/descriptions/descriptions.jsonl`. Un texto escrito a mano en vivo se presenta como texto de la demostración, no como descripción de un modelo.

## Comprobaciones de la demo

- Sin red ni claves la generación está deshabilitada y la interfaz lo explica. La demo no depende de ella.
- El aviso «EJEMPLO DE PRUEBA» no debe aparecer. Si aparece, se están mostrando datos de prueba y no se graba.
- Medida de la latencia con los modelos entrenados (pendiente en `docs/medidas_interfaz.md`): ejecutar la verificación tres veces con el mejor modelo y anotar los tiempos.

## Video

- Duración total: 5 minutos o menos.
- Subtítulos obligatorios (español). Revisarlos contra lo que se dice.
- Grabar la pantalla real, sin cortes que oculten fallos.
