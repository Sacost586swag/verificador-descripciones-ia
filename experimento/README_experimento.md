# Experimento IA5: cómo reproducir los resultados del artículo

Repositorio: <https://github.com/Sacost586swag/verificador-descripciones-ia> · Grupo 1: Sebastián Acosta, Joaquín Méndez y Juan Pesántez · Artículo: `IA_IA05_G01.pdf`.

Todo se ejecuta desde la raíz del repositorio, sin red y sin claves. Semilla 42 en todos los pasos aleatorios.

## 1. Instalación (Windows, Python 3.12 o 3.13)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -r experimento/requirements_experimento.txt
.\.venv\Scripts\python -m pip install -e . --no-deps
```

Versiones usadas (fijadas en `experimento/requirements_experimento.txt`): Python 3.13.5, scikit-learn 1.9.1, pandas 3.1.2, numpy 2.5.5, scipy 1.18.1, joblib 1.6.0, matplotlib 3.11.2, PyYAML 6.0.4 y streamlit 1.68.0. El `requirements.txt` de la raíz es el de la API y la web del repositorio; para reproducir el artículo se usa el del experimento.

Los archivos originales del SRI y del SERCOP no se incluyen por su tamaño (hasta 2,4 millones de filas): se descargan de las URL de `configs/sources.yaml` y se comprueban con su huella SHA-256. No hacen falta para reproducir el artículo, porque los perfiles de verdad (`data/profiles/`) y las muestras (`data/samples/`) ya están calculados.

## 2. Datos

| Archivo | Contenido |
|---|---|
| `data/profiles/<tabla>/*.json` | Perfil estadístico de verdad de cada tabla (calculado sobre el archivo oficial completo) |
| `data/samples/<tabla>/*_muestra.csv` | Muestra de 20 filas de cada tabla (los generadores vieron 12) |
| `configs/sources.yaml` | URL oficiales del SRI y del SERCOP y huellas SHA-256 de los archivos originales |
| `experimento/salidas/lote_generacion.json` | Las 79 columnas elegidas (paso 01) |
| `experimento/prompt_generacion.md` | Prompt idéntico para los tres modelos |
| `experimento/salidas/gen_{haiku,sonnet,opus}.jsonl` | Las 237 descripciones generadas |
| `experimento/anotaciones/anotaciones.csv` | Etiqueta, tipo de error, fragmento y duda de cada descripción |

Fuentes: <https://www.sri.gob.ec/datasets> (licencia CC BY) y <https://data.open-contracting.org/en/publication/110>.

## 3. Pasos

```powershell
.\.venv\Scripts\python experimento/01_seleccion_y_prompts.py   # elige las 79 columnas y arma la entrada de los generadores
# (la generación con los tres modelos no se reproduce: sus salidas están versionadas en experimento/salidas/)
.\.venv\Scripts\python experimento/02_experimento.py           # features, ejemplos controlados, partición, entrenamiento, métricas y figuras
.\.venv\Scripts\python experimento/03_diagrama.py              # figura del flujo
.\.venv\Scripts\python -m streamlit run experimento/app.py     # interfaz
```

`02_experimento.py` escribe en `experimento/resultados/`:

- `metricas.json`: todas las métricas (por clase, macro, IC 95 % bootstrap, variabilidad, tasas por modelo y por tipo).
- `figuras/matriz_random_forest_abs.png` y `figuras/matriz_random_forest_norm.png`: la matriz de confusión del artículo.
- `figuras/comparacion_modelos.png`, `figuras/importancia_features.png`, `figuras/tasa_error_modelo_tipo.png` y `figuras/arbol_decision.png`.
- `dataset_experimento.csv`: las 452 descripciones con sus features, etiqueta y veredicto de las reglas.
- `errores_mejor_modelo_test.csv`: falsos positivos y falsos negativos del mejor modelo.
- `modelo.joblib`: el random forest entrenado (lo usa la interfaz).

## 4. Decisiones

- Unidad de análisis: la descripción de una columna; etiqueta binaria `con_error` / `sin_error`.
- Partición por tabla completa: cierres, contribuyentes activos, mercados en línea y vehículos nuevos quedan para la prueba. Las eligió `elegir_test` con la semilla 42 y quedan fijas en `FAMILIAS_TEST`, para que corregir una anotación no cambie el conjunto de prueba.
- Ejemplos controlados (`aumento_controlado.py`): cada uno se crea dentro de la tabla de su descripción de origen, así que los de prueba nunca entran al entrenamiento.
- Hiperparámetros con `GridSearchCV` y `StratifiedGroupKFold` (5 pliegues agrupados por tabla), métrica F1 de `con_error`.
- Líneas base: clase mayoritaria y verificador por reglas (`src/ia5/reglas.py`).
