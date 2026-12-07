"""Entrenamiento de árbol de decisión y random forest (spec 04, ENT-006..010, 019, 024).

`entrenar` recibe solo filas de familias de entrenamiento. El test no entra aquí: solo entra en `evaluacion.comando_evaluate`.
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn import __version__ as VERSION_SKLEARN
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, make_scorer
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

from ia5.azar import SEMILLA, rng
from ia5.catalogo import COLUMNAS_ERR
from ia5.config import ErrorConfig, cargar_entrenamiento, cargar_split
from ia5.normalizacion import _escribir
from ia5.particion import ErrorParticion, hash_ids, validar_sin_fuga
from ia5.rasgos import COLUMNAS_X
from ia5.registro import ErrorRegistro, descripciones_analisis

MODELOS = ("arbol_decision", "random_forest")
DIR_MODELOS = Path("models")
RUTA_FEATURES = Path("data/features/features.csv")
RUTA_REGLAS = Path("data/features/reglas.jsonl")
RUTA_FINALES = Path("data/annotations/anotaciones_finales.csv")
RUTA_SINTETICOS = Path("data/features/sinteticos.csv")


class ErrorDatos(Exception):
    pass


class ErrorVersion(Exception):
    pass


# --- carga y guardas ----------------------------------------------------------------------------------------
def _leer_reglas(ruta: Path) -> pd.DataFrame:
    filas = []
    for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
        if not linea.strip():
            continue
        try:
            r = json.loads(linea)
            filas.append({"id_descripcion": r["id_descripcion"], "veredicto_reglas": r["veredicto"],
                          "resultados_reglas": r["resultados"]})
        except (json.JSONDecodeError, KeyError) as e:
            raise ErrorDatos(f"{ruta.as_posix()}: línea {n} inválida ({e})") from e
    return pd.DataFrame(filas, columns=["id_descripcion", "veredicto_reglas", "resultados_reglas"])


def _sin_duplicados(df: pd.DataFrame, nombre: str) -> None:
    dup = df["id_descripcion"][df["id_descripcion"].duplicated()]
    if len(dup):
        raise ErrorDatos(f"{nombre}: id_descripcion repetido ({dup.iloc[0]}); se detiene para no multiplicar filas en la unión")


def cargar_conjunto(parcial: bool = False) -> pd.DataFrame:
    """features ⋈ anotaciones_finales ⋈ reglas, solo descripciones con `analisis: true`. y = 1 es `con_error`."""
    for ruta in (RUTA_FEATURES, RUTA_FINALES, RUTA_REGLAS):
        if not ruta.exists():
            raise ErrorDatos(f"falta {ruta.as_posix()}: ejecute rules, features y merge-annotations antes")
    meta_str = {"id_descripcion": str, "familia_id": str, "columna_id": str, "modelo_alias": str, "datos_origen": str}
    feats = pd.read_csv(RUTA_FEATURES, dtype=meta_str)
    finales = pd.read_csv(RUTA_FINALES, dtype={"id_descripcion": str}, keep_default_na=False)
    reglas = _leer_reglas(RUTA_REGLAS)
    for nombre, d in (("features.csv", feats), ("anotaciones_finales.csv", finales), ("reglas.jsonl", reglas)):
        _sin_duplicados(d, nombre)
    familias = feats["familia_id"].dropna().unique()
    if len({str(f).casefold() for f in familias}) != len(familias):
        raise ErrorDatos("familia_id repetido salvo mayúsculas/minúsculas en features.csv; una familia debe tener un único identificador")
    analisis = {r["id_descripcion"] for r in descripciones_analisis()}
    feats = feats[feats["id_descripcion"].isin(analisis)]
    faltan = analisis - set(feats["id_descripcion"])
    if faltan:
        raise ErrorDatos(f"{len(faltan)} descripciones con analisis=true no tienen features: ejecute features")
    sin_regla = set(feats["id_descripcion"]) - set(reglas["id_descripcion"])
    if sin_regla:
        raise ErrorDatos(f"faltan reglas para {len(sin_regla)} descripciones: ejecute rules")
    cols_f = ["id_descripcion", *COLUMNAS_ERR, "otro_error", "etiqueta_final", "fragmento_error_final"]
    df = feats.merge(finales[cols_f], on="id_descripcion", how="left").merge(reglas, on="id_descripcion", how="left")
    valida = df["etiqueta_final"].isin(["con_error", "sin_error"])
    sin = int((~valida).sum())
    if sin and not parcial:
        raise ErrorDatos(f"faltan etiquetas finales en {sin} de {len(df)} descripciones; anote y ejecute merge-annotations "
                         "(o use --parcial, que queda registrado en metrics.json)")
    df = df[valida].reset_index(drop=True)
    df["y"] = (df["etiqueta_final"] == "con_error").astype(int)
    for c in (*COLUMNAS_ERR, "otro_error"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
    df["fragmento_error_final"] = df["fragmento_error_final"].fillna("")
    df.attrs.update(parcial=bool(parcial), sin_etiqueta=sin, total_analisis=len(analisis))
    return df


def exigir_datos_reales(df: pd.DataFrame) -> None:
    if "datos_origen" not in df.columns:
        raise ErrorDatos("el conjunto no tiene la columna datos_origen")
    vals = df["datos_origen"].astype(object).where(df["datos_origen"].notna(), "<vacío>")
    no_real = vals[vals != "real"]
    if len(no_real):
        raise ErrorDatos(f"{len(no_real)} filas no son datos reales ({dict(no_real.value_counts())}); "
                         "las métricas y figuras solo se generan con datos reales anotados")


def matriz_x(df: pd.DataFrame) -> pd.DataFrame:
    """Única vía a X: exactamente `COLUMNAS_X`, en ese orden. Aborta si falta o sobra alguna `x_*`."""
    sobran = sorted(c for c in df.columns if c.startswith("x_") and c not in COLUMNAS_X)
    faltan = [c for c in COLUMNAS_X if c not in df.columns]
    if sobran or faltan:
        raise ErrorDatos(f"columnas x_ inesperadas {sobran} o ausentes {faltan}")
    X = df[list(COLUMNAS_X)].astype(float)
    if X.isna().any().any():
        raise ErrorDatos("hay valores faltantes en las columnas x_*")
    return X


# --- pliegues y búsqueda ------------------------------------------------------------------------------------
def filas_entrenamiento(df: pd.DataFrame, split: dict) -> pd.DataFrame:
    test, train = set(split["familias_test"]), set(split["familias_train"])
    desconocidas = set(df["familia_id"]) - test - train
    if desconocidas:
        raise ErrorDatos(f"familias que no están en split.yaml: {sorted(desconocidas)}; los datos cambiaron tras la partición")
    out = df[df["familia_id"].isin(train)].reset_index(drop=True)
    if set(out["familia_id"]) & test:
        raise ErrorDatos("el conjunto de entrenamiento contiene familias de test")
    return out


def combinar(df_train: pd.DataFrame, sinteticos: pd.DataFrame | None) -> pd.DataFrame:
    base = df_train.copy()
    base["sintetico"] = 0
    if sinteticos is None or sinteticos.empty:
        return base.reset_index(drop=True)
    return pd.concat([base, sinteticos], ignore_index=True)


def pliegues_indices(df_train: pd.DataFrame, split: dict, sinteticos: pd.DataFrame | None = None) -> list[tuple[np.ndarray, np.ndarray]]:
    """Índices posicionales sobre `combinar(df_train, sinteticos)`. Validación: solo filas reales de las familias del pliegue.
    Entrenamiento: todo lo que no sea de esas familias (un sintético hereda la familia de su origen)."""
    comb = combinar(df_train, sinteticos)
    fam, sint = comb["familia_id"].to_numpy(), comb["sintetico"].to_numpy()
    out = []
    for p in split["pliegues"]:
        val = np.isin(fam, p["familias_validacion"])
        if not (val & (sint == 0)).any():
            raise ErrorDatos(f"pliegue {p['pliegue']}: sin filas reales de validación")
        out.append((np.flatnonzero(~val), np.flatnonzero(val & (sint == 0))))
    return out


def construir_pipeline(nombre: str, semilla: int = SEMILLA) -> Pipeline:
    if nombre == "arbol_decision":
        est = DecisionTreeClassifier(random_state=semilla)
    elif nombre == "random_forest":
        est = RandomForestClassifier(random_state=semilla, n_jobs=1)
    else:
        raise ValueError(f"modelo desconocido: {nombre}")
    return Pipeline([("pre", ColumnTransformer([("x", "passthrough", list(COLUMNAS_X))], remainder="drop")), ("clf", est)])


def buscar(nombre: str, comb: pd.DataFrame, pliegues: list, cfg: dict) -> GridSearchCV:
    rejilla = {f"clf__{k}": v for k, v in cfg[nombre].items()}
    gs = GridSearchCV(construir_pipeline(nombre, cfg["semilla"]), rejilla, cv=pliegues, refit=True, n_jobs=1,
                      scoring=make_scorer(f1_score, pos_label=1, zero_division=0))
    gs.fit(matriz_x(comb), comb["y"].to_numpy())
    return gs


def _proba_positiva(modelo, X) -> np.ndarray:
    clases = list(modelo.classes_)
    if 1 not in clases:
        return np.zeros(len(X))
    return modelo.predict_proba(X)[:, clases.index(1)]


def probabilidades_oof(pipeline_base: Pipeline, comb: pd.DataFrame, pliegues: list) -> np.ndarray:
    """Cada fila de validación recibe la probabilidad de un modelo ajustado SIN la familia de esa fila. Resto: NaN."""
    X, y = matriz_x(comb), comb["y"].to_numpy()
    p = np.full(len(comb), np.nan)
    for tr, va in pliegues:
        m = clone(pipeline_base).fit(X.iloc[tr], y[tr])
        p[va] = _proba_positiva(m, X.iloc[va])
    return p


def elegir_umbral(y: np.ndarray, p: np.ndarray) -> tuple[float, float | None]:
    """Umbral que maximiza F1 de la clase 1 con `p >= u`; empate: el menor. Sin positivos: devuelve el mínimo y F1 None."""
    y, p = np.asarray(y), np.asarray(p, dtype=float)
    candidatos = np.unique(p[~np.isnan(p)])
    if len(candidatos) == 0:
        raise ErrorDatos("no hay probabilidades OOF para elegir el umbral")
    if y.sum() == 0:
        return float(candidatos[0]), None
    mejor_u, mejor_f1 = float(candidatos[0]), -1.0
    for u in candidatos:
        f1 = f1_score(y, (p >= u).astype(int), pos_label=1, zero_division=0)
        if f1 > mejor_f1 + 1e-12:
            mejor_u, mejor_f1 = float(u), float(f1)
    return mejor_u, mejor_f1


def _py(obj):
    if isinstance(obj, dict):
        return {str(k): _py(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_py(v) for v in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    return obj


def entrenar(df_train: pd.DataFrame, split: dict, cfg: dict, sinteticos: pd.DataFrame | None = None, variante: str = "base") -> dict:
    """Devuelve, por modelo: búsqueda, mejores hiperparámetros, pipeline refinado, probabilidades OOF, umbral y F1 OOF."""
    comb = combinar(df_train, sinteticos)
    pliegues = pliegues_indices(df_train, split, sinteticos)
    y = comb["y"].to_numpy()
    out = {}
    for nombre in MODELOS:
        gs = buscar(nombre, comb, pliegues, cfg)
        mejores = {k.removeprefix("clf__"): v for k, v in gs.best_params_.items()}
        base = construir_pipeline(nombre, cfg["semilla"]).set_params(**gs.best_params_)
        p = probabilidades_oof(base, comb, pliegues)
        mask = ~np.isnan(p)
        umbral, f1_oof = elegir_umbral(y[mask], p[mask])
        res = gs.cv_results_
        out[nombre] = {
            "variante": variante, "pipeline": gs.best_estimator_, "prob_oof": p, "umbral": umbral, "f1_oof": f1_oof,
            "busqueda": _py({
                "rejilla": cfg[nombre], "mejores": mejores, "f1_cv_media": float(res["mean_test_score"][gs.best_index_]),
                "f1_cv_std": float(res["std_test_score"][gs.best_index_]),
                "cv_results": [{"params": {k.removeprefix("clf__"): v for k, v in prm.items()}, "media": m, "std": s, "rango": r}
                               for prm, m, s, r in zip(res["params"], res["mean_test_score"], res["std_test_score"],
                                                       res["rank_test_score"])]}),
        }
    return out


# --- persistencia -------------------------------------------------------------------------------------------
def hash_entrenamiento(ids, columnas=COLUMNAS_X) -> str:
    return hashlib.sha256(("\n".join(sorted(ids)) + "\n#\n" + ",".join(columnas)).encode("utf-8")).hexdigest()


def elegir_mejor(resultados: dict) -> dict:
    """Mayor F1 OOF de `con_error` entre los modelos base; empate, `arbol_decision`. No recibe datos de test."""
    valor = {n: (r["f1_oof"] if r["f1_oof"] is not None else -1.0) for n, r in resultados.items()}
    nombre = max(sorted(valor, key=lambda n: n != "arbol_decision"), key=lambda n: valor[n])
    return {"nombre": nombre, "criterio": "f1_oof_con_error", "valor_oof": resultados[nombre]["f1_oof"]}


def _escribir_json(ruta: Path, obj) -> None:
    _escribir(ruta, lambda p: p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                                           newline="\n"))


def guardar_modelos(resultados: dict, split: dict, dir_modelos: Path = DIR_MODELOS, variante: str = "base",
                    ids_real: list[str] | None = None, ids_comb: list[str] | None = None, datos_origen: str = "fixture",
                    semilla: int = SEMILLA, extra: dict | None = None) -> None:
    dir_modelos = Path(dir_modelos)
    dir_modelos.mkdir(parents=True, exist_ok=True)
    ruta_meta = dir_modelos / "metadatos.json"
    meta = json.loads(ruta_meta.read_text(encoding="utf-8")) if ruta_meta.exists() else {}
    sufijo = "" if variante == "base" else f"_{variante}"
    for nombre, r in resultados.items():
        clave = f"{nombre}{sufijo}"
        joblib.dump(r["pipeline"], dir_modelos / f"{clave}.joblib")
        meta[clave] = _py({
            "modelo": nombre, "variante": variante, "sklearn_version": VERSION_SKLEARN, "semilla": semilla,
            "hiperparametros": r["busqueda"]["mejores"], "features": list(COLUMNAS_X), "umbral": r["umbral"],
            "f1_oof": r["f1_oof"], "hash_entrenamiento": hash_entrenamiento(ids_comb if ids_comb is not None else ids_real),
            "hash_entrenamiento_real": hash_entrenamiento(ids_real), "hash_split": split["hash_descripciones"],
            "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "datos_origen": datos_origen,
            "busqueda": r["busqueda"], **(extra or {})})
    _escribir_json(ruta_meta, meta)
    if variante == "base":
        _escribir_json(dir_modelos / "mejor_modelo.json", elegir_mejor(resultados))


def cargar_modelo(nombre: str, dir_modelos: Path = DIR_MODELOS) -> tuple[Pipeline, dict]:
    dir_modelos = Path(dir_modelos)
    ruta_meta = dir_modelos / "metadatos.json"
    if not ruta_meta.exists():
        raise ErrorDatos(f"falta {ruta_meta.as_posix()}: entrene los modelos con `python -m ia5 train`")
    meta = json.loads(ruta_meta.read_text(encoding="utf-8")).get(nombre)
    if meta is None:
        raise ErrorDatos(f"el modelo {nombre!r} no está en {ruta_meta.as_posix()}")
    if meta["sklearn_version"] != VERSION_SKLEARN:
        raise ErrorVersion(f"{nombre} se guardó con scikit-learn {meta['sklearn_version']} y hay {VERSION_SKLEARN} instalado; "
                           "recree el entorno con requirements.txt o reentrene")
    return joblib.load(dir_modelos / f"{nombre}.joblib"), meta


# --- comando ------------------------------------------------------------------------------------------------
def seleccionar_sinteticos(sint: pd.DataFrame, n_positivos: int, proporcion: float, semilla: int) -> pd.DataFrame:
    s = sint.sort_values("id_descripcion").reset_index(drop=True)
    n = min(len(s), round(proporcion * n_positivos))
    return s.iloc[np.sort(rng(semilla).permutation(len(s))[:n])].reset_index(drop=True)


def comando_train(args) -> int:
    """`args.dir_modelos` (opcional) permite a `reproduce --retrain` entrenar en un directorio temporal."""
    dir_modelos = Path(getattr(args, "dir_modelos", None) or DIR_MODELOS)
    try:
        cfg, split = cargar_entrenamiento(), cargar_split()
        fuga = validar_sin_fuga(split)
        if fuga:
            raise ErrorParticion("; ".join(fuga))
        if hash_ids(r["id_descripcion"] for r in descripciones_analisis()) != split["hash_descripciones"]:
            raise ErrorDatos("las descripciones con analisis=true cambiaron desde que se generó split.yaml; regenere la partición")
        df = cargar_conjunto(parcial=bool(getattr(args, "parcial", False)))
        df_train = filas_entrenamiento(df, split)
        origen = "real" if (df["datos_origen"] == "real").all() else "fixture"
        if cfg["revision"]["estado"] != "revisado":
            print("aviso: configs/entrenamiento.yaml sigue POR REVISAR; evaluate no se ejecutará hasta que una persona lo revise",
                  file=sys.stderr)
        ids_real = list(df_train["id_descripcion"])
        if not getattr(args, "con_aumento", False):
            res = entrenar(df_train, split, cfg)
            guardar_modelos(res, split, dir_modelos, "base", ids_real, ids_real, origen, cfg["semilla"])
            _imprimir(res, "base")
            return 0
        if not RUTA_SINTETICOS.exists():
            raise ErrorDatos(f"falta {RUTA_SINTETICOS.as_posix()}: ejecute augment")
        sint = pd.read_csv(RUTA_SINTETICOS, dtype={"id_descripcion": str, "familia_id": str, "datos_origen": str})
        sint = sint[sint["familia_id"].isin(split["familias_train"])]
        mejor: dict = {}
        for prop in cfg["aumento"]["proporciones"]:
            sel = seleccionar_sinteticos(sint, int(df_train["y"].sum()), prop, cfg["aumento"]["semilla"])
            res = entrenar(df_train, split, cfg, sel, "aug")
            for nombre, r in res.items():
                if nombre not in mejor or (r["f1_oof"] or -1) > (mejor[nombre][0]["f1_oof"] or -1):
                    mejor[nombre] = (r, prop, sel)
        for nombre, (r, prop, sel) in mejor.items():
            guardar_modelos({nombre: r}, split, dir_modelos, "aug", ids_real, ids_real + list(sel["id_descripcion"]), origen,
                            cfg["semilla"], {"proporcion_aumento": prop, "n_sinteticos": int(len(sel))})
        _imprimir({n: m[0] for n, m in mejor.items()}, "aug")
    except (ErrorConfig, ErrorParticion, ErrorDatos, ErrorRegistro, ErrorVersion, OSError) as e:
        print(f"train: {e}", file=sys.stderr)
        return 1
    return 0


def _imprimir(res: dict, variante: str) -> None:
    for nombre, r in res.items():
        f1 = "n/d" if r["f1_oof"] is None else f"{r['f1_oof']:.3f}"
        print(f"train[{variante}] {nombre}: F1 OOF con_error={f1}, umbral={r['umbral']:.3f}, hiperparámetros={r['busqueda']['mejores']}")
