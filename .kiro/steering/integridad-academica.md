---
inclusion: always
---

# Integridad académica

Estas reglas obligan a todo agente que trabaje en este repositorio.

## Reglas

1. **Etiquetas.** Ningún agente inventa, rellena, infiere ni «corrige» etiquetas de anotación. Un ítem sin anotación humana queda sin etiqueta. Las reglas y el clasificador no escriben en `data/annotations/`.
2. **Métricas y resultados.** Ningún agente inventa ni estima métricas, tasas, intervalos o resultados. Solo existen los que produce `python -m ia5 evaluate`. Sin datos reales anotados, `reports/metrics.json` no existe.
3. **Referencias.** La IA no genera la bibliografía. Ningún agente escribe, completa ni «recuerda» referencias, DOI o ISBN. La lista de referencias la arma y verifica una persona. El DOI de AutoDDG (10.1145/3786626) viene del encargo y también lo comprueba una persona.
4. **Origen de cada número.** Todo número reportado sale de un comando ejecutable del repositorio. En el artículo, cada cifra se asocia con su comando y su archivo en `docs/mapa_numeros_articulo.md`.
5. **Datos de prueba.** Los datos de prueba (fixtures de `pytest`, ejemplos de la interfaz) se rotulan como tales (prefijo `FIXTURE_`, campo `datos_origen: fixture`) y nunca llegan a `reports/`. Aquí «datos de prueba» significa datos de juguete para pruebas unitarias. No significa el conjunto de test del experimento.
6. **Guardas.** `evaluate` aborta si encuentra una sola fila con `datos_origen` distinto de `real`. La interfaz muestra un aviso visible cuando trabaja con datos de prueba y nunca los presenta en la vista Resultados.
7. **Declaración de uso de IA.** Todo uso de IA para producir artefactos del proyecto se registra en `docs/declaracion_uso_ia.md` con herramienta, prompt y resultado. Los campos «verificación por ejecución propia» y «aporte del grupo» los llena una persona. Ningún agente los llena.
8. **Test retenido.** El test retenido se evalúa después de congelar modelo, umbral e hiperparámetros. Nadie ajusta nada tras ver el test. Cada ejecución de `evaluate` queda en `reports/evaluaciones.log`.
9. **Resultados negativos.** Si el clasificador no supera a las reglas, o el kappa es bajo, o los datos no alcanzan la meta, se reporta tal cual.
10. **Sin fabricación de evidencia en la demo.** La demo usa descripciones reales guardadas. Hasta que existan, la interfaz muestra ejemplos rotulados «EJEMPLO DE PRUEBA».
11. **Privacidad.** Antes de enviar muestras a un modelo externo se eliminan columnas con RUC, cédula, nombres o razón social. Se excluyen el catastro RUC por provincia y el listado de empresas fantasmas.
12. **Atribución.** AutoDDG se cita (DOI 10.1145/3786626) y se conserva su licencia Apache-2.0 en cualquier código copiado.

## Qué hace un agente cuando duda

Escribe «POR VERIFICAR» junto a la tarea que lo comprueba y sigue con el resto. No completa el dato por memoria ni por plausibilidad.

## Qué queda siempre en manos humanas

Claves y cuentas, descargas manuales, anotación, resolución de desacuerdos, confirmación de unidades y licencias, verificación de referencias, redacción del artículo, grabación del video y llenado de la declaración de uso de IA.
