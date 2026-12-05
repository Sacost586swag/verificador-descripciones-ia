---
inclusion: fileMatch
fileMatchPattern: "src/**/*.py"
---

# Reglas del experimento de ML (decisiones cerradas)

Estas decisiones no se cambian sin acuerdo del grupo y registro en `docs/`.

## Unidad y etiqueta

- Unidad: la descripción de UNA columna. Etiqueta binaria `con_error` / `sin_error`. La clase positiva es `con_error` (codificada 1).
- Tipos de error: `RANGO_FECHAS`, `UNIDADES`, `VALOR_INEXISTENTE`, `TIPO_COLUMNA`, `CIFRAS` (máximo, conteo o porcentaje de nulos falso). Una descripción puede tener varios.
- La etiqueta se define contra el perfil de VERDAD (código propio, archivo completo). No se define contra el perfil que recibió el generador.

## Modelos y líneas base

- Líneas base: clase mayoritaria y verificador de reglas.
- Modelos propios: árbol de decisión y random forest de scikit-learn, con `GridSearchCV`.
- Métrica de selección: F1 de la clase `con_error`. El falso negativo es el error más caro.
- Si el aprendizaje automático no supera a las reglas, se reporta así.

## Features (columnas `x_` de `data/features/features.csv`)

Cifras sin respaldo en el perfil, cifras que pertenecen a otra columna, desviación relativa del rango, fechas fuera de rango, valores citados inexistentes, desajuste de unidad, desajuste de tipo, `es_codigo`, tipo de columna, longitud, porcentaje de nulos y cardinalidad. **El nombre del modelo generador NO es feature** y ninguna columna `x_` puede derivarse de él.

## Partición sin fuga

- Test retenido de unas 4 familias (cerca del 25 % de las descripciones), elegido por script con semilla 42 y congelado en `configs/split.yaml`.
- En el resto, `StratifiedGroupKFold` de 5 particiones con grupo = familia. Los pliegues se calculan una vez y se guardan.
- Ninguna familia aparece a la vez en entrenamiento y en test. Esto se prueba en `tests/`.
- Umbrales (de clasificación y de tolerancia de las reglas) e hiperparámetros se eligen solo con validación, nunca con el test.
- Las descripciones de la misma columna (3 modelos) y todos los años de un dataset comparten familia, por tanto comparten lado de la partición.
- El código de `train` no recibe los índices de test.

## Evaluación (solo en test)

Accuracy, precision, recall y F1 por clase y macro. Matriz de confusión absoluta y normalizada por fila, con ejes rotulados («Etiqueta real (anotación manual)», «Etiqueta predicha»). Intervalos bootstrap del 95 % remuestreando por columna, con semilla fija. Diferencia contra las reglas. Importancia por permutación. Tasa de error por modelo y por tipo. Precisión y recall de las reglas por tipo. Análisis de errores que las reglas no ven.

## Experimento secundario

Inyección de errores sintéticos SOLO en los folds de entrenamiento. Los sintéticos se rotulan `sintetico=1`, heredan la familia de su origen, nunca entran a validación ni a test, y se comparan sobre el mismo test real.

## Anti-patrones que se rechazan

- Calcular estadísticos de escalado, umbrales o selección de features con el test.
- Usar `random_state=None` o semillas distintas de la configurada.
- Reportar métricas de validación como si fueran de test.
- Reportar cualquier métrica con datos `fixture`.
- Dividir filas al azar en lugar de familias.
- Usar el alias del modelo generador, la condición de generación o la fecha como feature.
- Dejar que `reproduce` llame a la red o a una clave.
- Ocultar una división por cero: se registra como `indefinida` con `zero_division` explícito.

## Reproducibilidad

Todo lo aleatorio recibe la semilla de `configs/entrenamiento.yaml` (valor 42). Los modelos guardados incluyen versión de scikit-learn, semilla, lista de features, umbral y hash del conjunto de entrenamiento.
