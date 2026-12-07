"""Evaluación sobre el test retenido (spec 04, ENT-001, 002, 006, 011..016, 018, 021, 023, 025).

El test solo entra aquí. Todo número del informe sale de `construir_metricas`; nada se inventa ni se rellena.
"""
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn import __version__ as VERSION_SKLEARN
from sklearn.inspection import permutation_importance
from sklearn.metrics import f1_score

from ia5.azar import SEMILLA, rng
from ia5.catalogo import TIPOS_ERROR
from ia5.config import ErrorConfig, cargar_entrenamiento, cargar_reglas, cargar_sources, cargar_split
from ia5.entrenamiento import (
    DIR_MODELOS, ErrorDatos, ErrorVersion, MODELOS, _proba_positiva, _py, cargar_conjunto, cargar_modelo, construir_pipeline,
    exigir_datos_reales, filas_entrenamiento, hash_entrenamiento, matriz_x, pliegues_indices,
)
from ia5.normalizacion import _escribir
from ia5.particion import ErrorParticion, hash_ids, validar_sin_fuga
from ia5.perfilado import dumps_determinista
from ia5.registro import ErrorRegistro, descripciones_analisis

ETIQUETAS = ("sin_error", "con_error")
OPERACIONES_LIMPIEZA = (
    "Fechas normalizadas a ISO 8601 con el formato declarado por columna (sin autodetección).",
    "Decimales con coma convertidos a punto con el separador de miles declarado.",
    "Alias de cabeceras unificados en una clave canónica.",
    "Exclusión de columnas con RUC, cédula, nombres o razón social (por lista, por patrón de nombre y por contenido).",
    "Exclusión de las fuentes que identifican contribuyentes (catastro RUC y listado de empresas fantasmas).",
    "Solo descripciones con analisis=true y estado ok; solo etiquetas finales de la anotación manual.",
)
TOLERANCIA_REPRODUCCION = {"conteos": 0, "reales": 1e-6}


class ErrorEvaluacion(Exception):
    pass


# --- líneas base ---------------------------------------------------------------------------------------------
def predecir_mayoritaria(y_train: np.ndarray, n: int) -> np.ndarray:
    """Clase mayoritaria del ENTRENAMIENTO. Empate: 1 (la clase positiva, `con_error`)."""
    y_train = np.asarray(y_train)
    return np.full(n, int(y_train.sum() * 2 >= len(y_train)), dtype=int)


def predecir_reglas(df: pd.DataFrame) -> np.ndarray:
    return (df["veredicto_reglas"] == "con_error").astype(int).to_numpy()


# --- métricas y matriz ---------------------------------------------------------------------------------------
def _div(a: float, b: float):
    return None if b == 0 else a / b


def _conteos(y, yhat) -> tuple[int, int, int, int]:
    y, yh = np.asarray(y).astype(int), np.asarray(yhat).astype(int)
    return (int(((y == 0) & (yh == 0)).sum()), int(((y == 0) & (yh == 1)).sum()),
            int(((y == 1) & (yh == 0)).sum()), int(((y == 1) & (yh == 1)).sum()))


def _planas(tn: int, fp: int, fn: int, tp: int) -> dict:
    """Métricas con rutas con puntos (`por_clase.con_error.f1`). División por cero: None, nunca 0."""
    out = {"accuracy": _div(tn + tp, tn + fp + fn + tp)}
    clases = {"sin_error": (tn, fn, fp, tn + fp), "con_error": (tp, fp, fn, tp + fn)}  # (TP, FP, FN, soporte) por clase
    for nombre, (a, b, c, soporte) in clases.items():
        out[f"por_clase.{nombre}.precision"] = _div(a, a + b)
        out[f"por_clase.{nombre}.recall"] = _div(a, a + c)
        out[f"por_clase.{nombre}.f1"] = _div(2 * a, 2 * a + b + c)
        out[f"por_clase.{nombre}.soporte"] = soporte
    for m in ("precision", "recall", "f1"):
        vs = [out[f"por_clase.{c}.{m}"] for c in ETIQUETAS]
        out[f"macro.{m}"] = None if any(v is None for v in vs) else sum(vs) / 2
    return out


def _anidar(planas: dict) -> dict:
    out: dict = {}
    for ruta, v in planas.items():
        d = out
        *padres, hoja = ruta.split(".")
        for p in padres:
            d = d.setdefault(p, {})
        d[hoja] = v
    return out


def matriz_confusion(y, yhat) -> dict:
    tn, fp, fn, tp = _conteos(y, yhat)
    absoluta = [[tn, fp], [fn, tp]]
    normalizada = [[None if sum(f) == 0 else v / sum(f) for v in f] for f in absoluta]
    return {"etiquetas": list(ETIQUETAS), "absoluta": absoluta, "normalizada": normalizada}


def metricas_binarias(y, yhat) -> dict:
    planas = _planas(*_conteos(y, yhat))
    indefinidas = sorted(r for r, v in planas.items() if v is None)
    out = _anidar(planas)
    out["matriz"] = matriz_confusion(y, yhat)
    out["indefinidas"] = indefinidas
    return out


# --- bootstrap por columna -----------------------------------------------------------------------------------
def pesos_bootstrap(columna_id: pd.Series, B: int, semilla: int = SEMILLA) -> np.ndarray:
    """Matriz B x n de multiplicidades: se remuestrean los `columna_id` únicos y entran todas sus filas."""
    codigos, _ = pd.factorize(pd.Series(columna_id).reset_index(drop=True), sort=True)
    g = int(codigos.max()) + 1
    r = rng(semilla)
    pesos = np.empty((B, len(codigos)), dtype=np.int32)
    for b in range(B):
        pesos[b] = np.bincount(r.integers(0, g, size=g), minlength=g)[codigos]
    return pesos


def indices_bootstrap(columna_id: pd.Series, B: int, semilla: int = SEMILLA):
    n = len(columna_id)
    for w in pesos_bootstrap(columna_id, B, semilla):
        yield np.repeat(np.arange(n), w)


def _intervalo(valores: list, nivel: float):
    vs = [v for v in valores if v is not None]
    if not vs:
        return None
    a = (1 - nivel) / 2
    lo, hi = np.percentile(vs, [100 * a, 100 * (1 - a)])
    return [float(lo), float(hi)]


def bootstrap_pareado(df_test: pd.DataFrame, predicciones: dict, B: int, nivel: float = 0.95, semilla: int = SEMILLA) -> dict:
    """Mismas réplicas para todos los modelos. Réplicas con una sola clase real se descartan y se cuentan."""
    y = df_test["y"].to_numpy()
    modelos = list(predicciones)
    preds = {m: np.asarray(p).astype(int) for m, p in predicciones.items()}
    repl: dict[str, list] = {m: [] for m in modelos}
    invalidas = 0
    for idx in indices_bootstrap(df_test["columna_id"], B, semilla):
        yb = y[idx]
        if yb.min() == yb.max():
            invalidas += 1
            continue
        for m in modelos:
            repl[m].append(_planas(*_conteos(yb, preds[m][idx])))
    puntual = {m: _planas(*_conteos(y, preds[m])) for m in modelos}
    ic95 = {m: {ruta: _intervalo([r[ruta] for r in repl[m]], nivel) for ruta in puntual[m] if not ruta.endswith(".soporte")}
            for m in modelos}
    diferencias = {}
    if "reglas" in modelos:
        for m in modelos:
            if m == "reglas":
                continue
            diferencias[m] = {}
            for nombre, ruta in (("f1_con_error", "por_clase.con_error.f1"), ("f1_macro", "macro.f1")):
                a, b = puntual[m][ruta], puntual["reglas"][ruta]
                pares = [None if x[ruta] is None or z[ruta] is None else x[ruta] - z[ruta] for x, z in zip(repl[m], repl["reglas"])]
                diferencias[m][nombre] = {"punto": None if a is None or b is None else a - b, "ic95": _intervalo(pares, nivel)}
    return {"B": B, "nivel": nivel, "replicas_validas": len(repl[modelos[0]]) if modelos else 0, "replicas_invalidas": invalidas,
            "ic95": {m: _anidar(d) for m, d in ic95.items()}, "diferencias": diferencias}


def comparar_con_reglas(puntuales: dict, boot: dict) -> dict:
    """Solo booleanos y números: `ml_supera_reglas` (punto > 0) e `ic_excluye_cero`. Sin texto interpretativo."""
    out = {}
    for m, d in boot["diferencias"].items():
        dif = d["f1_con_error"]
        ic = dif["ic95"]
        out[m] = {"contra": "reglas", "dif_f1_con_error": dif["punto"], "ic95_dif_f1_con_error": ic,
                  "dif_f1_macro": d["f1_macro"]["punto"], "ic95_dif_f1_macro": d["f1_macro"]["ic95"],
                  "ml_supera_reglas": bool(dif["punto"] is not None and dif["punto"] > 0),
                  "ic_excluye_cero": bool(ic is not None and (ic[0] > 0 or ic[1] < 0))}
    return out


# --- importancia por permutación ----------------------------------------------------------------------------
def scorer_umbral(umbral: float):
    def puntuar(estimador, X, y):
        return f1_score(y, (_proba_positiva(estimador, X) >= umbral).astype(int), pos_label=1, zero_division=0)
    return puntuar


def _resumen_importancia(res, columnas) -> dict:
    return {c: {"media": float(m), "desv": float(s)} for c, m, s in zip(columnas, res.importances_mean, res.importances_std)}


def importancia_test(pipeline, X_test: pd.DataFrame, y_test, umbral: float, n_repeats: int, semilla: int = SEMILLA) -> dict:
    res = permutation_importance(pipeline, X_test, np.asarray(y_test), scoring=scorer_umbral(umbral), n_repeats=n_repeats,
                                 random_state=semilla, n_jobs=1)
    return _resumen_importancia(res, X_test.columns)


def importancia_oof(nombre: str, df_train: pd.DataFrame, pliegues: list, hiperparametros: dict, umbral: float,
                    n_repeats: int, semilla: int = SEMILLA) -> dict:
    """Ajusta por pliegue con los hiperparámetros finales y permuta en la validación. Promedia entre pliegues.
    Recibe solo filas de entrenamiento: no ve el test."""
    X, y = matriz_x(df_train), df_train["y"].to_numpy()
    medias, desvs = [], []
    for tr, va in pliegues:
        m = construir_pipeline(nombre, semilla).set_params(**{f"clf__{k}": v for k, v in hiperparametros.items()}).fit(X.iloc[tr], y[tr])
        res = permutation_importance(m, X.iloc[va], y[va], scoring=scorer_umbral(umbral), n_repeats=n_repeats,
                                     random_state=semilla, n_jobs=1)
        medias.append(res.importances_mean)
        desvs.append(res.importances_std)
    return {c: {"media": float(a), "desv": float(b)}
            for c, a, b in zip(X.columns, np.mean(medias, axis=0), np.mean(desvs, axis=0))}


# --- tasas de error del tema ---------------------------------------------------------------------------------
def _activada(resultados: list, tipo: str) -> int:
    return int(any(r["tipo"] == tipo and r["activada"] for r in resultados))


def tasas_error(df: pd.DataFrame, B: int, semilla: int = SEMILLA, nivel: float = 0.95) -> dict:
    """Tasa de `con_error` por modelo generador, por tipo y por modelo y tipo. `anotacion` usa las etiquetas finales humanas;
    `reglas` usa el veredicto de las reglas. IC bootstrap por columna. El alias del modelo solo agrupa."""
    df = df.reset_index(drop=True)
    modelos = sorted(df["modelo_alias"].unique())
    pesos = pesos_bootstrap(df["columna_id"], B, semilla).astype(float)
    fuentes = {
        "anotacion": (df["y"].to_numpy(), {t: df[f"err_{t}"].to_numpy() for t in TIPOS_ERROR}),
        "reglas": ((df["veredicto_reglas"] == "con_error").astype(int).to_numpy(),
                   {t: np.array([_activada(r, t) for r in df["resultados_reglas"]]) for t in TIPOS_ERROR}),
    }
    mascara = {m: (df["modelo_alias"] == m).to_numpy() for m in modelos}
    out = {}
    for fuente, (con, tipos) in fuentes.items():
        celdas = {("por_modelo", m): (mascara[m], con) for m in modelos}
        celdas |= {("por_tipo", t): (np.ones(len(df), bool), tipos[t]) for t in TIPOS_ERROR}
        celdas |= {("por_modelo_y_tipo", m, t): (mascara[m], tipos[t]) for m in modelos for t in TIPOS_ERROR}
        claves = list(celdas)
        den = np.column_stack([celdas[k][0].astype(float) for k in claves])
        num = np.column_stack([celdas[k][0] * celdas[k][1] for k in claves]).astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            tasas = (pesos @ num) / (pesos @ den)
        res: dict = {"por_modelo": {}, "por_tipo": {}, "por_modelo_y_tipo": {m: {} for m in modelos}}
        for j, k in enumerate(claves):
            n = int(den[:, j].sum())
            punto = float(num[:, j].sum() / n) if n else None
            col = tasas[:, j]
            ic = _intervalo([None if np.isnan(v) else float(v) for v in col], nivel)
            celda = {"tasa": punto, "n": n, "ic95": ic}
            if k[0] == "por_modelo_y_tipo":
                res["por_modelo_y_tipo"][k[1]][k[2]] = celda
            else:
                res[k[0]][k[1]] = celda
        out[fuente] = res
    return out


# --- reglas por tipo -----------------------------------------------------------------------------------------
def _resultado_tipo(resultados: list, tipo: str):
    return next((r for r in resultados if r["tipo"] == tipo), None)


def reglas_por_tipo(df: pd.DataFrame) -> dict:
    """Precisión y recall del verificador de reglas contra las marcas `err_*` finales. Las reglas no evaluables
    no entran en la 2x2 y se informan aparte."""
    por_tipo, por_regla = {}, {}
    regla_tipo: dict[str, str] = {}
    for t in TIPOS_ERROR:
        tp = fp = fn = no_eval = 0
        for res, real in zip(df["resultados_reglas"], df[f"err_{t}"]):
            r = _resultado_tipo(res, t)
            if r is None or not r["evaluable"]:
                no_eval += 1
                continue
            act, real = bool(r["activada"]), bool(real)
            tp, fp, fn = tp + (act and real), fp + (act and not real), fn + (not act and real)
            if act and r.get("regla_id"):
                regla_tipo[r["regla_id"]] = t
        prec, rec = _div(tp, tp + fp), _div(tp, tp + fn)
        por_tipo[t] = {"precision": prec, "recall": rec, "soporte": int(tp + fn), "activaciones": int(tp + fp),
                       "no_evaluables": no_eval,
                       "indefinidas": [n for n, v in (("precision", prec), ("recall", rec)) if v is None]}
    for rid, t in sorted(regla_tipo.items()):
        act = ok = 0
        for res, real in zip(df["resultados_reglas"], df[f"err_{t}"]):
            r = _resultado_tipo(res, t)
            if r is not None and r["evaluable"] and r["activada"] and r.get("regla_id") == rid:
                act += 1
                ok += int(bool(real))
        soporte = por_tipo[t]["soporte"]
        por_regla[rid] = {"tipo": t, "precision": _div(ok, act), "recall": _div(ok, soporte), "soporte": soporte, "activaciones": act}
    return {"por_tipo": por_tipo, "por_regla": por_regla}


# --- análisis de errores -------------------------------------------------------------------------------------
def analisis_errores(df_test: pd.DataFrame, yhat_mejor: np.ndarray, df_todo: pd.DataFrame) -> pd.DataFrame:
    """FP y FN del mejor modelo en el test, y descripciones con error humano en las que ninguna regla se activó."""
    cols = ["id_descripcion", "familia_id", "columna_id", "categoria", "tipos", "fragmento_error_final", "salida_reglas"]
    filas = []

    def fila(r, cat):
        tipos = [t for t in TIPOS_ERROR if r[f"err_{t}"] == 1] + (["OTRO"] if r["otro_error"] == 1 else [])
        filas.append({"id_descripcion": r["id_descripcion"], "familia_id": r["familia_id"], "columna_id": r["columna_id"],
                      "categoria": cat, "tipos": ",".join(tipos), "fragmento_error_final": r["fragmento_error_final"],
                      "salida_reglas": json.dumps(r["resultados_reglas"], ensure_ascii=False)})

    t = df_test.reset_index(drop=True)
    for (_, r), yh in zip(t.iterrows(), np.asarray(yhat_mejor).astype(int)):
        if yh == 1 and r["y"] == 0:
            fila(r, "FP")
        elif yh == 0 and r["y"] == 1:
            fila(r, "FN")
    for _, r in df_todo.iterrows():
        if r["y"] == 1 and r["veredicto_reglas"] == "sin_error":
            fila(r, "humano_sin_regla")
    return pd.DataFrame(filas, columns=cols)


# --- resumen de datos ----------------------------------------------------------------------------------------
def resumen_datos(df: pd.DataFrame, operaciones_limpieza=OPERACIONES_LIMPIEZA, fuentes: list | None = None) -> dict:
    def conteo(g):
        pos = int(g["y"].sum())
        return {"n": int(len(g)), "con_error": pos, "sin_error": int(len(g)) - pos}

    n, pos = len(df), int(df["y"].sum())
    return {
        "n_descripciones": n, "n_columnas": int(df["columna_id"].nunique()), "n_familias": int(df["familia_id"].nunique()),
        "n_modelos": int(df["modelo_alias"].nunique()),
        "clases": {"con_error": pos, "sin_error": n - pos, "proporcion_con_error": pos / n if n else None},
        "por_familia": {str(f): conteo(g) for f, g in df.groupby("familia_id", sort=True)},
        "por_modelo": {str(m): conteo(g) for m, g in df.groupby("modelo_alias", sort=True)},
        "por_tipo": {t: int(df[f"err_{t}"].sum()) for t in TIPOS_ERROR} | {"OTRO": int(df["otro_error"].sum())},
        "fuentes": fuentes or [], "operaciones_limpieza": list(operaciones_limpieza),
    }


# --- métricas completas --------------------------------------------------------------------------------------
def _git_commit() -> str | None:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def construir_metricas(df: pd.DataFrame, split: dict, modelos: dict, cfg: dict, parcial: bool = False, mejor: str | None = None,
                       fuentes: list | None = None) -> tuple[dict, pd.DataFrame]:
    """Pura: no escribe. `modelos`: nombre -> (pipeline, metadatos). Las predicciones del test usan el umbral congelado."""
    test = df[df["familia_id"].isin(split["familias_test"])].reset_index(drop=True)
    train = filas_entrenamiento(df, split)
    if test.empty:
        raise ErrorEvaluacion("el test no tiene descripciones")
    y, X = test["y"].to_numpy(), matriz_x(test)
    base = [n for n in modelos if n in MODELOS]
    if not base:
        raise ErrorEvaluacion("no hay modelos base entrenados")
    mejor = mejor or max(sorted(base, key=lambda n: n != "arbol_decision"), key=lambda n: modelos[n][1].get("f1_oof") or -1)
    pred = {"mayoritaria": predecir_mayoritaria(train["y"].to_numpy(), len(test)), "reglas": predecir_reglas(test)}
    for nombre, (pipe, meta) in modelos.items():
        pred[nombre] = (_proba_positiva(pipe, X) >= meta["umbral"]).astype(int)
    puntuales = {m: metricas_binarias(y, p) for m, p in pred.items()}
    boot = bootstrap_pareado(test, pred, cfg["bootstrap"]["B"], cfg["bootstrap"]["nivel"], cfg["bootstrap"]["semilla"])
    for m in pred:
        puntuales[m]["ic95"] = boot["ic95"][m]
    comp = comparar_con_reglas(puntuales, boot)
    pliegues = pliegues_indices(train, split)
    rep = cfg["permutacion"]["n_repeats"]
    importancia = {}
    for n in base:
        pipe, meta = modelos[n]
        importancia[n] = {
            "validacion": importancia_oof(n, train, pliegues, meta["hiperparametros"], meta["umbral"], rep, cfg["permutacion"]["semilla"]),
            "test": importancia_test(pipe, X, y, meta["umbral"], rep, cfg["permutacion"]["semilla"])}
    aumento: dict = {"disponible": False}
    pares = [n for n in base if f"{n}_aug" in modelos]
    if pares:
        resumen = lambda m: {"accuracy": puntuales[m]["accuracy"], "f1_con_error": puntuales[m]["por_clase"]["con_error"]["f1"],  # noqa: E731
                             "f1_macro": puntuales[m]["macro"]["f1"]}
        aumento = {"disponible": True, "mismo_test": True, "n_test": len(test), "modelos": {
            n: {"base": resumen(n), "aug": resumen(f"{n}_aug"),
                "diferencia_f1_con_error": _resta(resumen(f"{n}_aug")["f1_con_error"], resumen(n)["f1_con_error"]),
                "proporcion_aumento": modelos[f"{n}_aug"][1].get("proporcion_aumento"),
                "n_sinteticos": modelos[f"{n}_aug"][1].get("n_sinteticos")} for n in pares}}
    yhat_mejor = pred[mejor]
    rpt = reglas_por_tipo(df)
    errores = analisis_errores(test, yhat_mejor, df)
    origen = "real" if (df["datos_origen"] == "real").all() else "fixture"
    total = df.attrs.get("total_analisis", len(df))
    metricas = {
        "datos_origen": origen,
        "meta": {"version_esquema": 1, "generado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "semilla": cfg["semilla"], "git_commit": _git_commit(), "parcial": bool(parcial), "datos_origen": origen,
                 "cobertura_anotacion": (len(df) / total) if total else None},
        "tarea": {"aprendizaje": "supervisado", "tarea": "clasificación binaria de la descripción de una columna: con_error / sin_error",
                  "clase_positiva": "con_error"},
        "datos": resumen_datos(df, OPERACIONES_LIMPIEZA, fuentes),
        "particion": {"familias_test": split["familias_test"], "familias_train": split["familias_train"], "n_train": int(len(train)),
                      "n_test": int(len(test)), "pliegues": split["pliegues"], "proporcion_test_real": split.get("proporcion_test_real")},
        "mejor_modelo": {"nombre": mejor, "criterio": "f1_oof_con_error", "valor_oof": modelos[mejor][1].get("f1_oof")},
        "busqueda": {n: {"umbral": m["umbral"], "f1_oof": m.get("f1_oof"), "variante": m.get("variante"), **m["busqueda"]}
                     for n, (_, m) in modelos.items()},
        "test": puntuales,
        "comparacion": {"modelo": mejor, "contra": "reglas", "ml_supera_reglas": comp[mejor]["ml_supera_reglas"],
                        "ic_excluye_cero": comp[mejor]["ic_excluye_cero"], "por_modelo": comp,
                        "replicas_validas": boot["replicas_validas"], "replicas_invalidas": boot["replicas_invalidas"]},
        "importancia": importancia,
        "tasas_error": tasas_error(df, cfg["bootstrap"]["B"], cfg["bootstrap"]["semilla"], cfg["bootstrap"]["nivel"]),
        "reglas_por_tipo": {"todas_las_anotadas": rpt["por_tipo"], "por_regla": rpt["por_regla"],
                            "test": reglas_por_tipo(test)["por_tipo"]},
        "aumento": aumento,
        "analisis_errores": {"n_FP": int((errores["categoria"] == "FP").sum()), "n_FN": int((errores["categoria"] == "FN").sum()),
                             "n_humano_sin_regla": int((errores["categoria"] == "humano_sin_regla").sum()),
                             "archivo": "reports/analisis_errores.csv"},
    }
    return _py(metricas), errores


def _resta(a, b):
    return None if a is None or b is None else a - b


# --- tablas y reportes ---------------------------------------------------------------------------------------
def _fmt(v) -> str:
    if v is None:
        return "indefinida"
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v)


def _tabla_md(columnas: list[str], filas: list[list]) -> str:
    enc = "| " + " | ".join(columnas) + " |\n|" + "|".join("---" for _ in columnas) + "|\n"
    return enc + "".join("| " + " | ".join(_fmt(c) for c in f) + " |\n" for f in filas)


def _ic(v):
    return (v[0], v[1]) if isinstance(v, list) and len(v) == 2 else (None, None)


def tablas_desde_metricas(m: dict) -> dict[str, tuple[list[str], list[list]]]:
    """Todas las tablas del artículo salen de `metrics.json`; nadie las edita a mano."""
    t: dict = {}
    fam_test = set(m["particion"]["familias_test"])
    t["datos"] = (["familia_id", "conjunto", "n", "con_error", "sin_error"],
                  [[f, "test" if f in fam_test else "entrenamiento", c["n"], c["con_error"], c["sin_error"]]
                   for f, c in m["datos"]["por_familia"].items()])
    t["hiperparametros"] = (["modelo", "variante", "hiperparametro", "valor"],
                            [[n, b.get("variante"), k, json.dumps(v, ensure_ascii=False)] for n, b in m["busqueda"].items()
                             for k, v in {**b["mejores"], "umbral": b["umbral"], "f1_oof_con_error": b.get("f1_oof"),
                                          "f1_cv_media": b["f1_cv_media"], "f1_cv_std": b["f1_cv_std"]}.items()])
    filas = []
    for n, r in m["test"].items():
        ic = r.get("ic95", {})
        for c in ETIQUETAS:
            lo, hi = _ic(ic.get("por_clase", {}).get(c, {}).get("f1"))
            p = r["por_clase"][c]
            filas.append([n, c, p["precision"], p["recall"], p["f1"], p["soporte"], lo, hi])
        lo, hi = _ic(ic.get("macro", {}).get("f1"))
        filas.append([n, "macro", r["macro"]["precision"], r["macro"]["recall"], r["macro"]["f1"], None, lo, hi])
        filas.append([n, "accuracy", None, None, r["accuracy"], None, *_ic(ic.get("accuracy"))])
    t["metricas_test"] = (["modelo", "clase", "precision", "recall", "f1", "soporte", "f1_ic95_inf", "f1_ic95_sup"], filas)
    f_mod, f_tipo, f_mt = [], [], []
    for fuente, d in m["tasas_error"].items():
        for mod, c in d["por_modelo"].items():
            f_mod.append([fuente, mod, c["n"], c["tasa"], *_ic(c["ic95"])])
        for tipo, c in d["por_tipo"].items():
            f_tipo.append([fuente, tipo, c["n"], c["tasa"], *_ic(c["ic95"])])
        for mod, tipos in d["por_modelo_y_tipo"].items():
            for tipo, c in tipos.items():
                f_mt.append([fuente, mod, tipo, c["n"], c["tasa"], *_ic(c["ic95"])])
    t["tasas_modelo"] = (["fuente", "modelo", "n", "tasa", "ic95_inf", "ic95_sup"], f_mod)
    t["tasas_tipo"] = (["fuente", "tipo", "n", "tasa", "ic95_inf", "ic95_sup"], f_tipo)
    t["tasas_modelo_tipo"] = (["fuente", "modelo", "tipo", "n", "tasa", "ic95_inf", "ic95_sup"], f_mt)
    t["reglas_por_tipo"] = (["subconjunto", "tipo", "precision", "recall", "soporte", "activaciones", "no_evaluables"],
                            [[sub, tipo, c["precision"], c["recall"], c["soporte"], c["activaciones"], c["no_evaluables"]]
                             for sub in ("todas_las_anotadas", "test") for tipo, c in m["reglas_por_tipo"][sub].items()])
    t["importancia"] = (["modelo", "conjunto", "feature", "media", "desv"],
                        [[n, conj, f, v["media"], v["desv"]] for n, d in m["importancia"].items() for conj, fs in d.items()
                         for f, v in fs.items()])
    t["comparacion"] = (["modelo", "dif_f1_con_error", "ic95_inf", "ic95_sup", "dif_f1_macro", "ml_supera_reglas", "ic_excluye_cero"],
                        [[n, c["dif_f1_con_error"], *_ic(c["ic95_dif_f1_con_error"]), c["dif_f1_macro"], c["ml_supera_reglas"],
                          c["ic_excluye_cero"]] for n, c in m["comparacion"]["por_modelo"].items()])
    return t


def generar_matriz_md(m: dict) -> str:
    """Matrices y definiciones; la interpretación y las mejoras las escribe una persona (T04-21)."""
    mejor = m["mejor_modelo"]["nombre"]
    r = m["test"][mejor]
    mx = r["matriz"]
    (tn, fp), (fn, tp) = mx["absoluta"]
    cabecera = ["Etiqueta real \\ Etiqueta predicha", "sin_error", "con_error"]
    ab = _tabla_md(cabecera, [["sin_error", tn, fp], ["con_error", fn, tp]])
    no = _tabla_md(cabecera, [["sin_error", *mx["normalizada"][0]], ["con_error", *mx["normalizada"][1]]])
    c = r["por_clase"]["con_error"]
    return f"""# Matriz de confusión sobre el test retenido

Fuente: `reports/metrics.json` (generado por `python -m ia5 evaluate`). Modelo: `{mejor}`. Test: {m['particion']['n_test']} descripciones de las familias {', '.join(m['particion']['familias_test'])}.

Filas: etiqueta real (anotación manual). Columnas: etiqueta predicha. Clase positiva: `con_error`.

## Matriz absoluta

{ab}
## Matriz normalizada por fila

{no}
## Falsos positivos y falsos negativos en este problema

- **Falso positivo ({fp}):** el verificador marca `con_error` en una descripción que sí coincide con los datos. Costo: se revisa a mano una descripción correcta y se pierde confianza en las alertas. Baja la precisión.
- **Falso negativo ({fn}):** el verificador deja pasar una descripción que contradice los datos. Costo: una afirmación falsa sobre el dataset queda sin detectar. Es el error más caro y baja el recall; por eso la métrica de selección es el F1 de `con_error`.
- El costo relativo entre ambos no se cuantifica aquí: lo decide el grupo y lo justifica por escrito (T04-21).

## Relación con precision, recall y F1 de `con_error`

- Precisión = VP / (VP + FP) = {tp} / ({tp} + {fp}) = {_fmt(c['precision'])}
- Recall = VP / (VP + FN) = {tp} / ({tp} + {fn}) = {_fmt(c['recall'])}
- F1 = 2·VP / (2·VP + FP + FN) = {_fmt(c['f1'])}
- Accuracy = {_fmt(r['accuracy'])}; F1 macro = {_fmt(r['macro']['f1'])}

## Mejoras propuestas

"""


def manifiesto(raiz: Path = Path(".")) -> dict:
    def sha(ruta: Path):
        if not ruta.exists():
            return None
        return hashlib.sha256(ruta.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

    import joblib
    import matplotlib
    import scipy

    entradas = ("configs/split.yaml", "data/features/features.csv", "data/annotations/anotaciones_finales.csv",
                "data/descriptions/descriptions.jsonl", "models/metadatos.json")
    return {"generado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "python": platform.python_version(),
            "paquetes": {"scikit-learn": VERSION_SKLEARN, "pandas": pd.__version__, "numpy": np.__version__,
                         "scipy": scipy.__version__, "joblib": joblib.__version__, "matplotlib": matplotlib.__version__},
            "semilla": SEMILLA, "entradas": {e: sha(Path(raiz) / e) for e in entradas}, "tolerancias": TOLERANCIA_REPRODUCCION,
            "sistema": platform.platform()}


def escribir_reportes(metricas: dict, df_errores: pd.DataFrame, raiz: Path = Path(".")) -> None:
    raiz = Path(raiz)
    rep = raiz / "reports"
    _escribir(rep / "metrics.json", lambda p: p.write_text(dumps_determinista(metricas) + "\n", encoding="utf-8", newline="\n"))
    for nombre, (cols, filas) in tablas_desde_metricas(metricas).items():
        _escribir(rep / "tablas" / f"{nombre}.csv", lambda p, c=cols, f=filas: pd.DataFrame(f, columns=c).to_csv(p, index=False, lineterminator="\n"))
        _escribir(rep / "tablas" / f"{nombre}.md", lambda p, c=cols, f=filas: p.write_text(_tabla_md(c, f), encoding="utf-8", newline="\n"))
    _escribir(rep / "matriz_confusion.md", lambda p: p.write_text(generar_matriz_md(metricas), encoding="utf-8", newline="\n"))
    _escribir(rep / "analisis_errores.csv", lambda p: df_errores.to_csv(p, index=False, lineterminator="\n"))
    from ia5.fuentes import escribir_fuentes_md  # import tardío: fuentes importa config, que evaluacion ya usa
    escribir_fuentes_md(raiz)
    man = manifiesto(raiz)
    _escribir(rep / "manifiesto.json", lambda p: p.write_text(json.dumps(man, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                                              encoding="utf-8", newline="\n"))
    hash_split = man["entradas"]["configs/split.yaml"]
    hash_meta = man["entradas"]["models/metadatos.json"]
    log = rep / "evaluaciones.log"
    previas = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()] if log.exists() else []
    repeticion = any(p["hash_split"] == hash_split and p["hash_metadatos"] == hash_meta for p in previas)
    linea = json.dumps({"fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "hash_split": hash_split,
                        "hash_metadatos": hash_meta, "repeticion": repeticion}, ensure_ascii=False)
    with log.open("a", encoding="utf-8", newline="\n") as f:
        f.write(linea + "\n")


# --- comando -------------------------------------------------------------------------------------------------
def _fuentes() -> list:
    try:
        cfg = cargar_sources()
    except ErrorConfig:
        return []
    return [{"familia_id": f["familia_id"], "licencia": f.get("licencia"), "archivo_principal": f.get("archivo_principal")}
            for f in cfg["familias"] if not f.get("excluida")]


def calcular_evaluacion(parcial: bool = False, dir_modelos: Path = DIR_MODELOS) -> tuple[dict, pd.DataFrame]:
    """Todas las guardas y el cálculo, sin escribir nada. Lo usan `evaluate` y `reproduce`."""
    dir_modelos = Path(dir_modelos)
    cfg, split = cargar_entrenamiento(), cargar_split()
    df = cargar_conjunto(parcial=parcial)
    exigir_datos_reales(df)
    fuga = validar_sin_fuga(split)
    if fuga:
        raise ErrorParticion("; ".join(fuga))
    if not split["congelado"]:
        raise ErrorEvaluacion("configs/split.yaml no está congelado: ejecute `python -m ia5 split --congelar` antes de evaluar")
    if hash_ids(r["id_descripcion"] for r in descripciones_analisis()) != split["hash_descripciones"]:
        raise ErrorEvaluacion("las descripciones cambiaron desde que se congeló la partición")
    if cfg["revision"]["estado"] != "revisado":
        raise ErrorEvaluacion("configs/entrenamiento.yaml sigue POR REVISAR: una persona debe revisarlo antes de evaluar")
    cal = (cargar_reglas().get("calibrado") or {}) if Path("configs/reglas.yaml").exists() else {}
    if cal and not set(cal.get("familias_train", [])) <= set(split["familias_train"]):
        raise ErrorEvaluacion("las reglas se calibraron con familias que no son de entrenamiento")
    ruta_meta = dir_modelos / "metadatos.json"
    if not ruta_meta.exists():
        raise ErrorEvaluacion("no hay modelos: ejecute `python -m ia5 train`")
    hash_real = hash_entrenamiento(filas_entrenamiento(df, split)["id_descripcion"])
    modelos = {}
    for n in json.loads(ruta_meta.read_text(encoding="utf-8")):
        pipe, meta = cargar_modelo(n, dir_modelos)
        if meta["datos_origen"] != "real":
            raise ErrorEvaluacion(f"{n} se entrenó con datos no reales")
        if meta["hash_split"] != split["hash_descripciones"] or meta["hash_entrenamiento_real"] != hash_real:
            raise ErrorEvaluacion(f"{n} no corresponde a esta partición o a estos datos de entrenamiento; reentrene")
        modelos[n] = (pipe, meta)
    mejor_ruta = dir_modelos / "mejor_modelo.json"
    mejor = json.loads(mejor_ruta.read_text(encoding="utf-8"))["nombre"] if mejor_ruta.exists() else None
    return construir_metricas(df, split, modelos, cfg, parcial, mejor, _fuentes())


def comando_evaluate(args) -> int:
    """Un fallo antes de escribir deja `reports/` intacto."""
    try:
        metricas, errores = calcular_evaluacion(bool(getattr(args, "parcial", False)))
        escribir_reportes(metricas, errores, Path("."))
    except (ErrorConfig, ErrorParticion, ErrorDatos, ErrorEvaluacion, ErrorRegistro, ErrorVersion, OSError, KeyError) as e:
        print(f"evaluate: {e}", file=sys.stderr)
        return 1
    b = metricas["mejor_modelo"]["nombre"]
    f1 = metricas["test"][b]["por_clase"]["con_error"]["f1"]
    print(f"evaluate: reports/metrics.json escrito. Mejor modelo {b}: F1 con_error={_fmt(f1)}; "
          f"ml_supera_reglas={metricas['comparacion']['ml_supera_reglas']}, ic_excluye_cero={metricas['comparacion']['ic_excluye_cero']}")
    return 0
