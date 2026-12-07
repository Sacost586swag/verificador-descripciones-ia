# Medidas de la interfaz (T05-17, INT-017)

Meta propuesta: verificar una descripción de una columna del corpus en 3 segundos o menos.

## Cómo se midió

Cliente de pruebas de FastAPI en el mismo proceso (sin red), sobre el perfil de verdad real de `vehiculos_nuevos` (archivo `vehiculos_nuevos_2025`, 20 columnas), con `POST /api/verificar` y el verificador `reglas`. Equipo de desarrollo: Windows, Python 3.12.10, sin GPU. Tres repeticiones consecutivas, medidas con `time.perf_counter`.

| Operación | Tiempo medido |
|---|---|
| `GET /api/corpus` (36 tablas) | 0,111 s |
| `POST /api/verificar`, columna `ANO_MODELO`, repetición 1 | 0,029 s |
| `POST /api/verificar`, repetición 2 | 0,027 s |
| `POST /api/verificar`, repetición 3 | 0,026 s |

## Alcance de la medida

- Se midió con el verificador `reglas`, porque todavía no hay modelos entrenados con datos reales anotados. Los verificadores `arbol_decision`, `random_forest` y `mejor` añaden un `predict_proba` sobre una sola fila. Hay que repetir la medida cuando existan los modelos: tres peticiones consecutivas a `POST /api/verificar` con `"verificador": "mejor"`, anotando los tiempos aquí.
- No incluye la red entre el navegador y la API ni el dibujo de la página.
- La descripción usada para medir es un texto de prueba escrito para este fin. No es una descripción generada por un modelo ni forma parte de ningún resultado del experimento.

## Conclusión

Con el verificador de reglas la meta de 3 segundos se cumple con un margen de dos órdenes de magnitud. La medida con los modelos entrenados queda pendiente hasta que existan.
