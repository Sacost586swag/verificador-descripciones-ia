# Spec 04 Entrenamiento y evaluación: plan de implementación

> **Para agentes:** SUB-SKILL REQUERIDA: `superpowers:subagent-driven-development` (o `superpowers:executing-plans`). Pasos con casillas `- [ ]`. TDD estricto: prueba roja, código mínimo, prueba verde, commit.

**Goal:** Partición por familias sin fuga, entrenamiento de árbol y random forest con `GridSearchCV` sobre pliegues congelados, umbral OOF, evaluación única sobre el test retenido contra clase mayoritaria y reglas, con IC bootstrap por columna, tasas del tema, análisis de errores y las diez figuras.

**Architecture:** Cinco módulos en `src/ia5/` (`particion`, `entrenamiento`, `aumento`, `evaluacion`, `figuras`) más validadores en `config.py` y subcomandos en `cli.py`. Cada módulo separa funciones puras (reciben `DataFrame`/`dict`, devuelven `dict`/arreglos) de un `comando_*` que lee y escribe archivos relativos a `Path.cwd()`. El test solo entra en `comando_evaluate`. `entrenar` recibe un `DataFrame` ya filtrado a familias de entrenamiento.

**Tech Stack:** Python 3.12, `scikit-learn==1.6.1`, pandas, numpy, joblib, matplotlib (backend `Agg`), pyyaml, pytest. Intérprete `.venv/Scripts/python`.

**Spec:** `.kiro/specs/04-entrenamiento-evaluacion/{requirements,design,tasks}.md`. Contratos: `docs/superpowers/plans/00-contratos.md`. Dependencias: specs 01 a 03 (`ia5.azar`, `ia5.config`, `ia5.registro`, `ia5.catalogo`, `ia5.rasgos`, `ia5.reglas`).

## Global Constraints

1. **Datos de prueba.** Todo dato de las pruebas es `FIXTURE_*` con `datos_origen: "fixture"`. Las pruebas hacen `monkeypatch.chdir(tmp_path)`; ninguna escribe en `reports/`, `models/`, `configs/split.yaml` ni `data/annotations/` del repositorio. Una prueba de sesión en `tests/conftest.py` compara el `mtime` y la lista de archivos de esas rutas reales antes y después de la suite.
2. **Métricas reales solo con anotaciones humanas.** `comando_evaluate` y `comando_figures` abortan (código 1, sin crear ni modificar nada en `reports/`) si una sola fila tiene `datos_origen` distinto de `"real"`, incluido vacío o NaN. No existe opción para saltar la guarda.
3. **Semilla 42.** Todo lo aleatorio usa `ia5.azar.SEMILLA` o la semilla de `entrenamiento.yaml` (validada igual a 42). Cada estimador, `StratifiedGroupKFold`, `permutation_importance` y bootstrap lleva `random_state` explícito. `n_jobs=1`.
4. **Sin test en decisiones.** Hiperparámetros, umbral y mejor modelo se eligen solo con OOF de entrenamiento. Desempate de umbral: el menor. Mejor modelo: mayor F1 OOF de `con_error`; empate, `arbol_decision`.
5. **Indefinidos.** Métrica con división por cero: `null` y su ruta en `indefinidas` (`zero_division=np.nan` y conversión a `None`). Fila de la matriz normalizada con suma 0: `null`.
6. **Etiquetas.** `y = 1` es `con_error`. Orden de clases en matrices y figuras: `["sin_error", "con_error"]`. Ejes: «Etiqueta real (anotación manual)» y «Etiqueta predicha».
7. **Features.** `X` es exactamente `ia5.rasgos.COLUMNAS_X` en ese orden. Nunca entran `modelo_alias`, `familia_id`, `columna_id`, `id_descripcion`, `datos_origen`, `sintetico`, `etiqueta`, `y`, `err_*` ni el veredicto de reglas.
8. **Integridad.** Ningún agente escribe en `data/annotations/` ni inventa números. Valores de `configs/entrenamiento.yaml` propuestos por el agente quedan `revision.estado: "POR REVISAR"` hasta que una persona los revise antes de ver el test.
9. **Cierre de cada tarea.** Suite completa verde (`.venv/Scripts/python -m pytest -q`), marcar `[x]` en la casilla correspondiente de `.kiro/specs/04-entrenamiento-evaluacion/tasks.md`, commit.

Adición a esquemas (en este módulo, sin tocar contratos): `meta.datos_origen` en `metrics.json` y `datos_origen` por modelo en `models/metadatos.json`; `revision` en `entrenamiento.yaml`.

## Review Focus

Cinco fallos que las pruebas del diseño no cubren. Cada uno tiene su prueba en la tarea dueña.

| # | Fallo | Prueba | Tarea |
|---|---|---|---|
| RF-1 | Umbral calculado con probabilidades de un modelo que vio la fila (refit global o `cross_val_predict` con otro `cv`) | `test_oof_cada_prob_viene_de_modelo_sin_su_familia`: estimador espía registra las familias de cada `fit`; cada probabilidad OOF proviene de un ajuste cuyo conjunto excluye la familia de esa fila | Task 6 (T04-07) |
| RF-2 | Desalineación de índices: pliegues construidos con posiciones de un `DataFrame` reordenado tras el `merge` | `test_pliegues_estables_ante_reorden`: barajar filas del fixture; las familias de cada validación siguen siendo las de `split.yaml` y los índices apuntan a filas de esas familias | Task 5 (T04-06) |
| RF-3 | Columna de metadato o de etiqueta filtrada en `X` (p. ej. `modelo_alias`, `err_CIFRAS`, veredicto de reglas) | `test_x_es_exactamente_columnas_x`: `DataFrame` con columnas extra y una `x_` desconocida; `matriz_x` devuelve solo `COLUMNAS_X` y aborta si falta o sobra alguna `x_*` | Task 3 (T04-04) |
| RF-4 | Sintético cuya `familia_origen` está en la validación de un pliegue entra en el entrenamiento de ese pliegue | `test_sinteticos_de_familia_validacion_excluidos_del_pliegue` | Task 16 (T04-17) |
| RF-5 | Evaluar modelos viejos o de otra partición (split regenerado o datos cambiados tras entrenar) | `test_evaluate_aborta_si_hash_no_coincide`: alterar `hash_descripciones` de `split.yaml` o `hash_entrenamiento` de `metadatos.json`; `evaluate` sale 1 sin escribir | Task 14 (T04-15) |

## Fixture compartido (lo crea Task 2, lo usan todas)

En `tests/conftest.py`: `escenario_04(tmp_path, monkeypatch, n_familias=15, n_por_familia=12) -> Path`. Escribe con `datos_origen="fixture"`, familias `FIXTURE_F01`…`FIXTURE_F15`, tres `modelo_alias` `FIXTURE_M1..3`, columnas `FIXTURE_C*`: `data/descriptions/descriptions.jsonl`, `data/annotations/anotaciones_finales.csv`, `data/features/features.csv` (valores `x_*` con señal simple correlacionada con `y`), `data/features/reglas.jsonl`, `configs/entrenamiento.yaml` de prueba (rejillas de 2 valores, `B=50`, `n_repeats=2`) y perfiles de verdad de juguete. Hace `monkeypatch.chdir(tmp_path)`. Las pruebas que necesitan filas `"real"` (guardas) no existen: el camino feliz de escritura se prueba llamando a las funciones puras con `raiz=tmp_path`.

---

### Task 1: Configuración de entrenamiento (T04-01)

**Files:** crear `configs/entrenamiento.yaml`; modificar `src/ia5/config.py`; crear `tests/test_entrenamiento_config.py`.

**Interfaces:**
- `cargar_entrenamiento(ruta: Path = Path("configs/entrenamiento.yaml")) -> dict` (lanza `ErrorConfig`)
- `validar_entrenamiento(cfg: dict) -> list[str]`

Valores propuestos por el agente (modestos, CPU en minutos), todos marcados `# PROPUESTA DEL AGENTE: revisar antes de mirar el test`: `semilla: 42`; `scoring: {metrica: f1, pos_label: con_error}`; `arbol_decision`: `criterion [gini, entropy]`, `max_depth [2, 3, 4, 6, null]`, `min_samples_leaf [1, 3, 5, 10]`, `min_samples_split [2, 10]`, `class_weight [null, balanced]`, `ccp_alpha [0.0, 0.01]`; `random_forest`: `n_estimators [100, 300]`, `max_depth [3, 6, null]`, `min_samples_leaf [1, 3, 5]`, `max_features [sqrt, 0.5]`, `class_weight [null, balanced, balanced_subsample]`; `bootstrap: {B: 2000, nivel: 0.95, semilla: 42}`; `permutacion: {n_repeats: 20, semilla: 42}`; `aumento: {proporciones: [0.5, 1.0], tipos: <TIPOS_ERROR>, semilla: 42}`; `revision: {estado: "POR REVISAR", revisado_por: null, fecha: null}`.

- [ ] Prueba `test_cargar_valido`: el YAML del repo carga; `cfg["semilla"] == 42`; claves de ambas rejillas son las del diseño.
- [ ] Prueba `test_semilla_distinta_rechazada`: `semilla: 7` produce error con ruta `semilla`; idem `bootstrap.semilla` y `permutacion.semilla`.
- [ ] Prueba `test_rejilla_vacia_o_clave_desconocida`: lista vacía y clave fuera del diseño producen error con la ruta (`arbol_decision.max_depth`).
- [ ] Prueba `test_B_y_n_repeats_positivos`: `B: 0` y `n_repeats: 0` rechazados; `nivel` en (0, 1).
- [ ] Prueba `test_revision_por_defecto`: `revision.estado == "POR REVISAR"` en el archivo del repo.
- [ ] Implementar validador y cargador. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_entrenamiento_config.py -q`
**Firma:** marcar T04-01 en `tasks.md`.
**Commit:** `feat(04): configs/entrenamiento.yaml y validador (T04-01)`

---

### Task 2: Partición por familias, pliegues y `split.yaml` (T04-02)

**Files:** crear `src/ia5/particion.py`, `tests/test_particion.py`; modificar `src/ia5/config.py`, `src/ia5/cli.py`, `tests/conftest.py`.

**Interfaces:**
- `class ErrorParticion(Exception)` con atributos `motivo: str`, `mejor_candidato: list[str] | None`
- `cargar_etiquetas_familias() -> DataFrame` (columnas `id_descripcion, familia_id, y`; une `descripciones_analisis()` con `anotaciones_finales.csv`; solo conteos y etiquetas)
- `resumen_familias(df) -> dict[str, dict]` (`{n, con_error, sin_error}`)
- `elegir_test(conteos: dict, criterios: dict, semilla: int = SEMILLA) -> list[str]`
- `calcular_pliegues(df_train, min_por_clase: int, semilla: int = SEMILLA, n_splits: int = 5) -> list[dict]` (`{pliegue, familias_validacion}`)
- `proponer_particion(df, criterios: dict) -> dict` (esquema de `split.yaml`, `congelado: False`)
- `validar_sin_fuga(split: dict) -> list[str]`
- `hash_ids(ids) -> str` (SHA-256 de ids ordenados unidos por `\n`)
- `escribir_split(split, ruta=Path("configs/split.yaml"), congelar=False, forzar=False, motivo=None) -> None`
- `config.cargar_split(ruta=Path("configs/split.yaml")) -> dict`
- `comando_split(args) -> int`; CLI `split [--congelar] [--forzar --motivo TEXTO] [--tolerancia F] [--n-familias-test N]`

Algoritmo: pasos 1 a 7 del diseño, en ese orden. Candidatos con `itertools.combinations(sorted(familias))`, barajado con `numpy.random.default_rng(semilla).permutation`; primero que cumple. `StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)`.

- [ ] Crear `escenario_04` en `tests/conftest.py` y la prueba de sesión de rutas reales intactas (Global Constraint 1).
- [ ] **Prueba obligatoria** `test_ninguna_familia_en_train_y_test`: `set(familias_test) & set(familias_train) == set()` y su unión es el total.
- [ ] **Prueba obligatoria** `test_ninguna_familia_en_train_y_validacion_por_pliegue`: para cada pliegue, `familias_validacion ⊆ familias_train`, ninguna validación comparte familia con el entrenamiento del pliegue (= `familias_train − familias_validacion`), y la unión de validaciones es `familias_train` sin repeticiones.
- [ ] Prueba `test_validar_sin_fuga_detecta_cruce`: `split` manipulado con una familia en test y train; `validar_sin_fuga` no vacía y `escribir_split` lanza `ErrorParticion`.
- [ ] Prueba `test_determinista_semilla_42`: dos llamadas a `proponer_particion` dan el mismo dict salvo `fecha_utc`.
- [ ] Prueba `test_peso_test_en_tolerancia`: `abs(proporcion_test_real − 0.25) <= tolerancia` y `len(familias_test) == 4`.
- [ ] Prueba `test_familias_no_test_respetadas`: con `familias_no_test=["FIXTURE_F01"]`, nunca está en test.
- [ ] Prueba `test_aborta_clases_insuficientes`: escenario con positivos en una sola familia; `ErrorParticion` con motivo y `mejor_candidato`; no se escribe archivo.
- [ ] Prueba `test_aborta_menos_de_5_familias_train`.
- [ ] Prueba `test_validacion_sin_clase_aborta`: `min_por_clase` alto; motivo nombra el pliegue.
- [ ] Prueba `test_congelado_rechaza_sin_forzar`: segundo `escribir_split` sobre `congelado: true` lanza; con `forzar=True, motivo="x"` añade a `historial` `{fecha_utc, motivo, usuario}`; sin motivo, lanza.
- [ ] Prueba `test_split_no_usa_features_ni_modelos`: `proponer_particion` funciona sin `data/features/` ni `models/` en `tmp_path`.
- [ ] Prueba `test_hash_descripciones`: igual a `hash_ids` de los `id_descripcion` con `analisis: true`.
- [ ] Prueba CLI `test_cli_split_congelar`: `python -m ia5 split --congelar` vía `main([...])` devuelve 0 y escribe `congelado: true` en `tmp_path/configs/`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_particion.py -q`
**Firma:** marcar T04-02.
**Commit:** `feat(04): particion por familias y pliegues congelables (T04-02)`

---

### Task 3: Carga unida con guardas y sección `datos` (T04-04)

**Files:** modificar `src/ia5/entrenamiento.py`, `src/ia5/evaluacion.py`; crear `tests/test_guardas.py`.

**Interfaces:**
- `class ErrorDatos(Exception)`
- `cargar_conjunto(parcial: bool = False) -> DataFrame` (contrato; une `features.csv` ⋈ `anotaciones_finales.csv` ⋈ `reglas.jsonl` por `id_descripcion`; añade `y`, `veredicto_reglas`, `resultados_reglas`, `err_*`, `otro_error`, `fragmento_error_final`; atributo `df.attrs["parcial"]`)
- `exigir_datos_reales(df) -> None` (lanza `ErrorDatos` con el conteo por valor de `datos_origen`, NaN incluido)
- `matriz_x(df) -> numpy.ndarray`
- `evaluacion.resumen_datos(df, operaciones_limpieza: list[str]) -> dict` (ENT-002)

- [ ] Prueba `test_fixture_aborta_guarda`: conjunto del escenario; `exigir_datos_reales` lanza y el mensaje cita `fixture`.
- [ ] Prueba `test_una_sola_fila_no_real_aborta`: todas `"real"` salvo una con NaN; lanza.
- [ ] Prueba `test_sin_etiqueta_aborta_y_parcial_continua`: 3 filas sin `etiqueta_final`; sin `parcial` lanza con «3»; con `parcial=True` devuelve sin esas filas y `attrs["parcial"] is True`.
- [ ] Prueba `test_id_duplicado_aborta`: `id_descripcion` repetido en cualquiera de las tres fuentes aborta (evita explosión del join).
- [ ] Prueba `test_familia_duplicada_aborta`: `FIXTURE_F01` y `fixture_f01` (misma clave tras `casefold`) aborta.
- [ ] Prueba `test_x_es_exactamente_columnas_x` (RF-3).
- [ ] Prueba `test_resumen_datos`: conteos totales, por familia, por modelo y por tipo coinciden con un caso pequeño hecho a mano; incluye `operaciones_limpieza`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_guardas.py -q`
**Firma:** marcar T04-04.
**Commit:** `feat(04): carga unida con guardas fixture y parcial (T04-04)`

---

### Task 4: Líneas base (T04-05)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_baselines.py`.

**Interfaces:**
- `predecir_mayoritaria(y_train: ndarray, n: int) -> ndarray` (empate: `1`, la clase positiva; documentar)
- `predecir_reglas(df) -> ndarray` (`veredicto_reglas == "con_error"`)

- [ ] Prueba `test_mayoritaria_usa_solo_y_train`: `y_train` con mayoría 0 y `y_test` con mayoría 1; predice todo 0.
- [ ] Prueba `test_reglas_desde_veredicto`: vector esperado a mano.
- [ ] Prueba `test_firma_mayoritaria_no_recibe_test`: `inspect.signature` solo `y_train, n`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_baselines.py -q`
**Firma:** marcar T04-05.
**Commit:** `feat(04): lineas base mayoritaria y reglas (T04-05)`

---

### Task 5: `GridSearchCV` con pliegues precalculados (T04-06)

**Files:** modificar `src/ia5/entrenamiento.py`, `src/ia5/cli.py`; crear `tests/test_entrenamiento.py`.

**Interfaces:**
- `filas_entrenamiento(df, split: dict) -> DataFrame` (solo `familias_train`; lanza si queda alguna de test)
- `pliegues_indices(df_train, split: dict, sinteticos: DataFrame | None = None) -> list[tuple[ndarray, ndarray]]` (índices posicionales sobre `pd.concat([df_train, sinteticos])` con `reset_index(drop=True)`, calculados desde `familia_id`)
- `construir_pipeline(nombre: str, semilla: int) -> Pipeline` (`ColumnTransformer` passthrough de `COLUMNAS_X` + estimador con `random_state=semilla`)
- `buscar(nombre, df_train, pliegues, cfg) -> GridSearchCV` (`scoring=make_scorer(f1_score, pos_label=1, zero_division=0)`, `refit=True`, `n_jobs=1`)
- `entrenar(df_train, split, cfg, sinteticos=None, variante="base") -> dict` (por modelo: `busqueda`, `cv_results` serializable, `mejores`, `pipeline`, `prob_oof`, `umbral`, `f1_oof`)
- `comando_train(args) -> int`; CLI `train [--con-aumento] [--parcial]`

- [ ] Prueba `test_pliegues_coinciden_con_split`: para cada pliegue, `set(df.familia_id[val]) == familias_validacion`.
- [ ] Prueba `test_pliegues_estables_ante_reorden` (RF-2).
- [ ] Prueba `test_gridsearch_usa_pliegues_precalculados`: espía sobre `GridSearchCV.__init__` recibe `cv` igual (lista) a `pliegues_indices`, no un entero ni un objeto `KFold`.
- [ ] **Prueba obligatoria ENT-010** `test_train_no_recibe_test_espia`: `monkeypatch` de `entrenamiento.entrenar` por un espía; `comando_train` con el escenario; el `df_train` recibido no contiene ningún `id_descripcion` ni `familia_id` de test, y ningún otro argumento contiene índices de test (recorrer args buscando `familias_test`).
- [ ] Prueba `test_filas_entrenamiento_rechaza_test`.
- [ ] Prueba `test_semilla_mismo_modelo`: dos `entrenar` producen `best_params_` iguales y `predict_proba` idéntico.
- [ ] Prueba `test_random_state_explicito`: `get_params()["…random_state"] == 42` en ambos estimadores.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_entrenamiento.py -q`
**Firma:** marcar T04-06.
**Commit:** `feat(04): GridSearchCV con pliegues de split.yaml (T04-06)`

---

### Task 6: Umbral OOF (T04-07)

**Files:** modificar `src/ia5/entrenamiento.py`; crear `tests/test_umbral.py`.

**Interfaces:**
- `probabilidades_oof(pipeline_base, df_total, pliegues) -> ndarray` (clona con `best_params_`, ajusta por pliegue, predice validación; filas sin validación quedan NaN)
- `elegir_umbral(y: ndarray, p: ndarray) -> tuple[float, float]` (barre `np.unique(p)` sin NaN; predicción `p >= u`; máximo F1 de clase 1; empate, menor `u`)

- [ ] Prueba `test_umbral_caso_mano`: `y=[0,0,1,1]`, `p=[.1,.4,.35,.8]`, umbral y F1 esperados calculados a mano.
- [ ] Prueba `test_desempate_menor_umbral`: dos umbrales con igual F1; devuelve el menor.
- [ ] Prueba `test_umbral_sin_positivos`: F1 indefinido en todos; devuelve el mínimo y lo marca (no lanza).
- [ ] Prueba `test_oof_cada_prob_viene_de_modelo_sin_su_familia` (RF-1).
- [ ] Prueba `test_umbral_no_ve_test`: el escenario con la probabilidad de test alterada no cambia el umbral.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_umbral.py -q`
**Firma:** marcar T04-07.
**Commit:** `feat(04): umbral por F1 OOF con desempate al menor (T04-07)`

---

### Task 7: Persistencia y mejor modelo (T04-08)

**Files:** modificar `src/ia5/entrenamiento.py`; crear `tests/test_persistencia.py`.

**Interfaces:**
- `hash_entrenamiento(df_train) -> str` (SHA-256 de `id_descripcion` ordenados + `COLUMNAS_X`)
- `guardar_modelos(resultados: dict, split: dict, dir_modelos: Path = Path("models")) -> None` (joblib; `metadatos.json` con los campos del diseño más `datos_origen` y `hash_split`; `mejor_modelo.json`)
- `elegir_mejor(resultados: dict) -> dict` (`{nombre, criterio: "f1_oof_con_error", valor_oof}`)
- `class ErrorVersion(Exception)`
- `cargar_modelo(nombre: str, dir_modelos: Path = Path("models")) -> tuple[Pipeline, dict]`

- [ ] Prueba `test_guardar_y_cargar`: en `tmp_path`, ida y vuelta da las mismas probabilidades.
- [ ] Prueba `test_version_distinta_aborta`: editar `sklearn_version` en `metadatos.json`; `ErrorVersion` con ambas versiones en el mensaje.
- [ ] Prueba `test_metadatos_campos`: `sklearn_version, semilla, hiperparametros, features == list(COLUMNAS_X), umbral, hash_entrenamiento, fecha_utc, variante, datos_origen`.
- [ ] Prueba `test_mejor_por_f1_oof_no_test`: resultados con F1 OOF 0,6 (árbol) y 0,5 (RF); elige árbol; `elegir_mejor` no recibe datos de test (firma).
- [ ] Prueba `test_empate_mejor_arbol`.
- [ ] Prueba `test_comando_train_no_escribe_models_real`: ejecuta en `tmp_path`; `models/` del repo intacto.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_persistencia.py -q`
**Firma:** marcar T04-08.
**Commit:** `feat(04): persistencia joblib, metadatos y mejor modelo (T04-08)`

---

### Task 8: Métricas y matriz (T04-09)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_metricas.py`.

**Interfaces:**
- `ETIQUETAS = ("sin_error", "con_error")`
- `matriz_confusion(y, yhat) -> dict` (`etiquetas`, `absoluta`, `normalizada` con filas `null` si suman 0)
- `metricas_binarias(y, yhat) -> dict` (`accuracy`, `por_clase{sin_error,con_error}{precision,recall,f1,soporte}`, `macro`, `matriz`, `indefinidas: list[str]`)

- [ ] Prueba `test_caso_mano`: `y=[0,0,0,1,1]`, `yhat=[0,1,0,1,0]`; matriz `[[2,1],[1,1]]`, precision/recall/F1 por clase y macro exactos.
- [ ] Prueba `test_filas_normalizadas_suman_1`.
- [ ] Prueba `test_fila_suma_cero_null`: sin positivos reales; fila `con_error` normalizada es `None`, no 0.
- [ ] Prueba `test_division_cero_indefinida`: `yhat` todo 0; `por_clase.con_error.precision is None` y `"por_clase.con_error.precision" in indefinidas`.
- [ ] Prueba `test_json_serializable`: `json.dumps(..., allow_nan=False)` no falla.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_metricas.py -q`
**Firma:** marcar T04-09.
**Commit:** `feat(04): metricas por clase, macro y matriz (T04-09)`

---

### Task 9: Bootstrap pareado por columna (T04-10)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_bootstrap.py`.

**Interfaces:**
- `indices_bootstrap(columna_id: Series, B: int, semilla: int) -> Iterator[ndarray]` (remuestrea `columna_id` únicos con reemplazo; expande a todas sus filas)
- `bootstrap_pareado(df_test, predicciones: dict[str, ndarray], B: int, nivel: float, semilla: int) -> dict` (`ic95[modelo][ruta]`, `diferencias[modelo]{f1_con_error, f1_macro}{punto, ic95}`, `replicas_invalidas`)
- `comparar_con_reglas(puntuales: dict, boot: dict) -> dict` (`ml_supera_reglas`, `ic_excluye_cero` por modelo; sin texto)

- [ ] Prueba `test_unidad_es_columna_id`: en cada réplica, si una fila de una columna entra, entran todas sus filas (multiplicidad igual).
- [ ] Prueba `test_reproducible`: dos llamadas, mismo resultado.
- [ ] Prueba `test_replicas_pareadas`: espía registra los índices usados por modelo; idénticos entre modelos en cada réplica.
- [ ] Prueba `test_replicas_sin_clase_descartadas`: caso con un solo `columna_id` positivo; `replicas_invalidas > 0` y los IC salen de las válidas.
- [ ] Prueba `test_diferencia_signo`: modelo perfecto frente a reglas al azar da `ml_supera_reglas True`; al revés `False` y se conserva.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_bootstrap.py -q`
**Firma:** marcar T04-10.
**Commit:** `feat(04): bootstrap pareado por columna (T04-10)`

---

### Task 10: Importancia por permutación (T04-11)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_importancia.py`.

**Interfaces:**
- `scorer_umbral(umbral: float) -> Callable` (F1 de clase 1 con `predict_proba >= umbral`)
- `importancia_test(pipeline, X_test, y_test, umbral, n_repeats, semilla) -> dict[str, {media, desv}]`
- `importancia_oof(nombre, df_train, pliegues, hiperparametros, umbral, n_repeats, semilla) -> dict` (ajusta por pliegue, permuta en su validación, promedia)

- [ ] Prueba `test_feature_informativa_gana`: fixture con `x_n_cifras_sin_respaldo` determinante; su media es la mayor en ambas.
- [ ] Prueba `test_validacion_y_test_separadas`: claves `validacion` y `test` distintas y ambas presentes.
- [ ] Prueba `test_oof_no_toca_test`: `importancia_oof` recibe solo `df_train`; espía confirma que ningún `fit` ve familias fuera de `familias_train`.
- [ ] Prueba `test_reproducible`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_importancia.py -q`
**Firma:** marcar T04-11.
**Commit:** `feat(04): importancia por permutacion OOF y test (T04-11)`

---

### Task 11: Tasas de error del tema (T04-12)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_tasas.py`.

**Interfaces:**
- `tasas_error(df, B: int, semilla: int) -> dict` (`anotacion` y `reglas`, cada una con `por_modelo`, `por_tipo`, `por_modelo_y_tipo`, valores `{tasa, n, ic95}`; bootstrap por `columna_id`)

- [ ] Prueba `test_tasa_por_modelo_mano`: 3 modelos con conteos conocidos.
- [ ] Prueba `test_tasa_por_tipo_desde_err`: `err_CIFRAS` y combinaciones; una descripción con dos tipos cuenta en ambos.
- [ ] Prueba `test_version_reglas_usa_activadas`.
- [ ] Prueba `test_modelo_alias_solo_para_agrupar`: `modelo_alias` no aparece en `matriz_x` (reafirma RF-3).
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_tasas.py -q`
**Firma:** marcar T04-12.
**Commit:** `feat(04): tasas de error por modelo y tipo con IC (T04-12)`

---

### Task 12: Reglas por tipo y por `regla_id` (T04-13)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_reglas_por_tipo.py`.

**Interfaces:**
- `reglas_por_tipo(df) -> dict` (`por_tipo[tipo]{precision, recall, soporte, no_evaluables, indefinidas}`, `por_regla[regla_id]{…}`)

- [ ] Prueba `test_2x2_por_tipo_mano`.
- [ ] Prueba `test_no_evaluables_separadas`: filas con `evaluable: False` no cuentan en la 2x2 y se informan.
- [ ] Prueba `test_por_regla_id`: `CIFRAS.max` y `CIFRAS.nulos` por separado contra `err_CIFRAS`.
- [ ] Prueba `test_precision_indefinida_null`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_reglas_por_tipo.py -q`
**Firma:** marcar T04-13.
**Commit:** `feat(04): precision y recall de reglas por tipo y regla (T04-13)`

---

### Task 13: Análisis de errores (T04-14)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_analisis_errores.py`.

**Interfaces:**
- `analisis_errores(df_test, yhat_mejor: ndarray, df_todo) -> DataFrame` (columnas `id_descripcion, familia_id, columna_id, categoria (FP|FN|humano_sin_regla), tipos, fragmento_error_final, salida_reglas`)

- [ ] Prueba `test_fp_fn_del_test`: categorías correctas en un caso a mano.
- [ ] Prueba `test_humano_sin_regla`: `con_error` humano y ninguna regla activada aparece una vez.
- [ ] Prueba `test_salida_reglas_serializada`: JSON legible por fila.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_analisis_errores.py -q`
**Firma:** marcar T04-14.
**Commit:** `feat(04): analisis de errores FP, FN y humanos sin regla (T04-14)`

---

### Task 14: Comando `evaluate` integrado (T04-15)

**Files:** modificar `src/ia5/evaluacion.py`, `src/ia5/cli.py`; crear `tests/test_evaluate_cli.py`.

**Interfaces:**
- `construir_metricas(df, split, modelos: dict, cfg, parcial: bool) -> tuple[dict, DataFrame]` (pura; secciones `meta, tarea, datos, particion, busqueda, test, comparacion, importancia, tasas_error, reglas_por_tipo, aumento, analisis_errores`)
- `escribir_reportes(metricas: dict, df_errores, raiz: Path) -> None` (`metrics.json`, `tablas/*.csv|md`, `matriz_confusion.md`, `analisis_errores.csv`, `evaluaciones.log`, `manifiesto.json`)
- `manifiesto(raiz: Path) -> dict` (esquema spec 06)
- `comando_evaluate(args) -> int`; CLI `evaluate [--parcial]`

Orden en `comando_evaluate`: cargar conjunto → `exigir_datos_reales` → verificar `split.congelado`, `hash_descripciones` y por modelo `hash_split`, `hash_entrenamiento`, `datos_origen == "real"` → verificar `entrenamiento.yaml` `revision.estado == "revisado"` → predecir test con umbral congelado → `construir_metricas` en memoria → escribir todo al final. Cualquier fallo antes de escribir deja `reports/` intacto.

- [ ] Prueba `test_evaluate_fixture_no_escribe`: escenario completo entrenado en `tmp_path`; `main(["evaluate"])` devuelve 1; `tmp_path/reports` no existe.
- [ ] Prueba `test_evaluate_aborta_si_hash_no_coincide` (RF-5), tres variantes: split, entrenamiento, split no congelado.
- [ ] Prueba `test_evaluate_aborta_config_por_revisar`.
- [ ] Prueba `test_construir_metricas_esquema` (con datos fixture, sin escribir): claves del diseño; `tarea == {aprendizaje: "supervisado", tarea: …, clase_positiva: "con_error"}`; `test` tiene `mayoritaria, reglas, arbol_decision, random_forest`; `meta.datos_origen == "fixture"`.
- [ ] Prueba `test_escribir_reportes_en_raiz`: `escribir_reportes(m, e, tmp_path)` crea los seis artefactos; `evaluaciones.log` tiene una línea JSON con `fecha_utc, hash_split, hash_metadatos, repeticion`; segunda llamada con los mismos hashes da `repeticion: true`.
- [ ] Prueba `test_manifiesto_campos`: claves de spec 06 y SHA-256 de las cinco entradas.
- [ ] Prueba `test_tablas_desde_metrics`: cada CSV de `tablas/` se reconstruye solo desde el dict.
- [ ] Prueba `test_parcial_marca_meta`.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_evaluate_cli.py -q`
**Firma:** marcar T04-15.
**Commit:** `feat(04): comando evaluate con guardas, log y manifiesto (T04-15)`

---

### Task 15: `augment` (T04-16)

**Files:** crear `src/ia5/aumento.py`, `tests/test_aumento.py`; modificar `src/ia5/cli.py`.

**Interfaces:**
- `inyectar(descripcion: str, perfil: dict, columna: str, tipo: str, rng) -> str | None` (una plantilla en español por tipo; `None` si el perfil no permite el tipo)
- `generar_sinteticos(df, split: dict, cfg_aumento: dict, cargar_perfil=perfilado.cargar_perfil) -> DataFrame` (esquema del diseño; features con `rasgos.calcular_rasgos`)
- `comando_augment(args) -> int` → `data/features/sinteticos.csv`

- [ ] Prueba `test_solo_sin_error_de_train`: todos los `id_descripcion_origen` tienen `y == 0` y familia en `familias_train`.
- [ ] Prueba `test_rotulos`: `sintetico == 1`, `etiqueta == "con_error"`, `err_<tipo_inyectado> == 1`, `familia_id == familia_origen`, `datos_origen` heredado.
- [ ] Prueba `test_features_recalculadas`: `x_*` del sintético iguales a `calcular_rasgos` sobre su texto y distintas del origen en al menos una.
- [ ] Prueba `test_determinista`.
- [ ] Prueba `test_no_lee_test`: perfiles de familias de test ausentes en `tmp_path`; no falla (no se piden).
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_aumento.py -q`
**Firma:** marcar T04-16.
**Commit:** `feat(04): augment con errores sinteticos de familias de entrenamiento (T04-16)`

---

### Task 16: `train --con-aumento` y comparación (T04-17)

**Files:** modificar `src/ia5/entrenamiento.py`, `src/ia5/evaluacion.py`; ampliar `tests/test_entrenamiento.py`.

Interfaces existentes: `pliegues_indices(..., sinteticos=...)`, `entrenar(..., variante="aug")`; nuevos nombres de archivo `*_aug.joblib`; `construir_metricas` llena `aumento` con `{base, aug, diferencia}` sobre el mismo `df_test`.

- [ ] Prueba `test_aumento_sinteticos_solo_en_train_de_pliegue`: ningún índice de validación apunta a `sintetico == 1`.
- [ ] Prueba `test_sinteticos_de_familia_validacion_excluidos_del_pliegue` (RF-4): sintético con `familia_origen` en la validación del pliegue k no está en su entrenamiento.
- [ ] Prueba `test_aumento_umbral_solo_con_reales`: `elegir_umbral` recibe solo filas reales.
- [ ] Prueba `test_aumento_mismo_test`: `id_descripcion` evaluados en `base` y `aug` idénticos; ningún sintético en test.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_entrenamiento.py -q -k aumento`
**Firma:** marcar T04-17.
**Commit:** `feat(04): train --con-aumento y comparacion sobre el mismo test (T04-17)`

---

### Task 17: Figuras (T04-18)

**Files:** crear `src/ia5/figuras.py`, `tests/test_figuras.py`; modificar `src/ia5/cli.py`.

**Interfaces:**
- `FIGURAS: tuple[str, ...]` (los diez nombres exactos del diseño, `fig01_balance_clases.png` … `fig10_aumento_sintetico.png`)
- `generar_figuras(metricas: dict, dir_salida: Path, dpi: int = 150) -> list[Path]`
- `comando_figures(args) -> int` (lee `reports/metrics.json`; aborta si `meta.datos_origen != "real"` o falta el archivo)

`matplotlib.use("Agg")` al importar; título y «Fuente: reports/metrics.json» en cada figura; matrices con valor en cada celda y orden `sin_error, con_error`; celda `null` se muestra «n/d».

- [ ] Prueba `test_exactamente_diez`: `generar_figuras(metricas_fixture, tmp_path)` crea los diez archivos de `FIGURAS` y ninguno más.
- [ ] Prueba `test_ejes_matriz`: espía de `Axes.set_xlabel/set_ylabel` registra «Etiqueta predicha» y «Etiqueta real (anotación manual)» en fig02, fig03, fig04.
- [ ] Prueba `test_valores_en_celdas`: textos de los ejes de fig02 contienen los cuatro números de la matriz; ticks en orden `sin_error, con_error`.
- [ ] Prueba `test_backend_agg`: `matplotlib.get_backend().lower() == "agg"`.
- [ ] Prueba `test_figures_fixture_aborta`: `metrics.json` con `meta.datos_origen: "fixture"` en `tmp_path/reports`; `main(["figures"])` devuelve 1 y `reports/figures/` no existe.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_figuras.py -q`
**Firma:** marcar T04-18.
**Commit:** `feat(04): las diez figuras con backend Agg (T04-18)`

---

### Task 18: `matriz_confusion.md` (T04-19)

**Files:** modificar `src/ia5/evaluacion.py`; crear `tests/test_matriz_md.py`.

**Interfaces:**
- `generar_matriz_md(metricas: dict) -> str` (lo llama `escribir_reportes`)

- [ ] Prueba `test_contiene_matrices`: tablas absoluta y normalizada del mejor modelo con los números del dict.
- [ ] Prueba `test_define_fp_fn`: textos fijos de FP (descripción correcta marcada con error) y FN (error no detectado), costo cualitativo sin número.
- [ ] Prueba `test_relacion_metricas`: precision, recall y F1 de `con_error` citadas con los valores del dict.
- [ ] Prueba `test_mejoras_vacia`: sección `## Mejoras propuestas` existe y no tiene contenido.
- [ ] Implementar. Verde.

**Comando:** `.venv/Scripts/python -m pytest tests/test_matriz_md.py -q`
**Firma:** marcar T04-19.
**Commit:** `feat(04): matriz_confusion.md generado (T04-19)`

---

### Task 19: Revisión de fuga (Opus)

Revisión de código por un agente Opus, sin cambiar comportamiento salvo para corregir fugas. Cada hallazgo se corrige con prueba roja primero.

**Files:** lectura de `src/ia5/{particion,entrenamiento,aumento,evaluacion,figuras,config,cli}.py` y sus pruebas.

Checklist:
- [ ] `grep` de `familias_test` y `split["familias_test"]`: solo aparece en `particion.py`, `filas_entrenamiento` (para excluir) y `comando_evaluate`.
- [ ] `entrenar`, `buscar`, `probabilidades_oof`, `elegir_umbral`, `elegir_mejor`, `importancia_oof`, `generar_sinteticos`: ninguna recibe ni lee test (firma y cuerpo; sin lecturas de archivo dentro).
- [ ] `GridSearchCV` recibe la lista de `pliegues_indices`; ningún `cv=5`, `KFold`, `train_test_split` ni `cross_val_predict` con `cv` propio en `src/`.
- [ ] Umbral y mejor modelo dependen solo de OOF; `refit` final no produce las probabilidades del umbral.
- [ ] `matriz_x` es la única vía a `X` en entrenamiento, permutación, evaluación y predicción; sin `modelo_alias`, `err_*`, `veredicto_reglas`, `y`.
- [ ] Índices: todos los `DataFrame` se reindexan antes de construir pliegues; ninguna mezcla de `.loc` e índices posicionales.
- [ ] Sintéticos: solo `familia_origen ∈ familias_train`, solo en entrenamiento del pliegue, excluidos si su familia valida ese pliegue; nunca en `df_test` ni en `elegir_umbral`.
- [ ] `particion.py` no importa `rasgos`, `reglas`, `entrenamiento` ni lee `models/`.
- [ ] Reglas calibradas (spec 03): `configs/reglas.yaml` `calibrado.familias_train` ⊆ `familias_train` de `split.yaml`; si no, `evaluate` aborta (añadir prueba si falta).
- [ ] Ninguna estadística (escalado, imputación, selección de features) se calcula sobre todo el conjunto antes de partir.
- [ ] `random_state` explícito e igual a la semilla en todos los estimadores, `StratifiedGroupKFold`, `permutation_importance`, bootstrap y `aumento`; ningún `np.random.` sin generador sembrado.
- [ ] Guardas: `exigir_datos_reales` se ejecuta antes de la primera escritura en `comando_evaluate` y `comando_figures`; NaN cuenta como no real; no hay parámetro que la desactive.
- [ ] Hashes: `evaluate` verifica `hash_descripciones`, `hash_split` y `hash_entrenamiento`; `evaluaciones.log` registra cada ejecución, incluidas repeticiones.
- [ ] Las cinco pruebas RF-1 a RF-5 existen, fallan al revertir su corrección (comprobar con un cambio temporal) y pasan.
- [ ] Informe en la conversación: hallazgos con archivo y línea, corrección y prueba añadida.

**Comando:** `.venv/Scripts/python -m pytest -q`
**Firma:** anotar «Revisión de fuga (Opus): OK, fecha» bajo T04-19 en `tasks.md` (no es casilla propia).
**Commit:** `test(04): revision de fuga de informacion`

---

## Tareas [HUMANO]

No las ejecuta ningún agente. El agente puede preparar comandos y dejar los archivos listos.

### Task 20: [HUMANO] Revisar y congelar la partición (T04-03)

Requiere anotaciones finales reales y Tasks 1 y 2. Antes de cualquier `train` sobre datos reales.
- [ ] Revisar `configs/entrenamiento.yaml` (rejillas, `B`, `n_repeats`) y pasar `revision.estado` a `"revisado"` con nombre y fecha. Debe hacerse antes de ejecutar `evaluate`.
- [ ] `python -m ia5 split` (ensayo), revisar familias de test, pesos y positivos por pliegue.
- [ ] Decidir si Vehículos Nuevos va en `familias_no_test`.
- [ ] `python -m ia5 split --congelar`; registrar la decisión en `docs/decision_particion.md`.
- [ ] Marcar T04-03.

### Task 21: [HUMANO] Cadena completa con datos reales (T04-20)

- [ ] `python -m ia5 rules`, `features`, `augment`, `train`, `train --con-aumento`, `evaluate`, `figures`.
- [ ] Revisar resultados. Si el clasificador no supera a las reglas, se deja así. No reentrenar tras ver el test.
- [ ] Marcar T04-20.

### Task 22: [HUMANO] Mejoras propuestas e interpretación (T04-21)

- [ ] Completar «Mejoras propuestas» de `reports/matriz_confusion.md`; interpretar confusiones y costo de FP y FN sin asignar número sin justificación.
- [ ] Marcar T04-21.
