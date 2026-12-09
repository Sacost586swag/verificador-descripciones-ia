"""IA5 - Experimento completo: reglas (linea base), arbol de decision y random forest.

Entrada:
  experimento/salidas/lote_generacion.json     columnas seleccionadas (paso 01)
  experimento/salidas/gen_<modelo>.jsonl       descripciones generadas por cada modelo
  experimento/anotaciones/anotaciones.csv      etiqueta con_error / sin_error y tipo de error por descripcion
  data/profiles/                               perfil estadistico de verdad (archivo completo)
Salida: experimento/resultados/ (metricas.json, tablas, figuras, modelo.joblib)

Semilla 42 en todo. Ejecutar desde la raiz del repo:  python experimento/02_experimento.py
"""
import json
import re
import warnings
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support)
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.tree import DecisionTreeClassifier, plot_tree

from ia5.catalogo import TIPOS_ERROR
from ia5.config import cargar_reglas
from ia5.rasgos import COLUMNAS_X, calcular_rasgos
from ia5.reglas import evaluar_reglas, veredicto

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from aumento_controlado import generar  # noqa: E402

warnings.filterwarnings("ignore")
SEMILLA = 42
FAMILIAS_TEST = ["cierres", "contribuyentes_activos", "mercados_en_linea", "vehiculos_nuevos"]
MODELOS_GEN = {"haiku": "Claude Haiku 5.5", "sonnet": "Claude Sonnet 5.5", "opus": "Claude Opus 5.5"}
SAL = Path("experimento/salidas")
RES = Path("experimento/resultados")
FIG = RES / "figuras"
FIG.mkdir(parents=True, exist_ok=True)
CLASES = ["sin_error", "con_error"]


# ---------------------------------------------------------------- 1. datos
def cargar_datos() -> pd.DataFrame:
    lote = {x["id"]: x for x in json.loads((SAL / "lote_generacion.json").read_text(encoding="utf-8"))}
    anot = pd.read_csv("experimento/anotaciones/anotaciones.csv", dtype=str, keep_default_na=False)
    anot = anot.set_index("id_descripcion")
    cfg = cargar_reglas()
    perfiles = {}
    reales = []
    for alias in MODELOS_GEN:
        for linea in (SAL / f"gen_{alias}.jsonl").read_text(encoding="utf-8").splitlines():
            if not linea.strip():
                continue
            g = json.loads(linea)
            info = lote[g["id"]]
            fam, arch = info["familia_id"], info["archivo_id"]
            if arch not in perfiles:
                perfiles[arch] = json.loads(Path(f"data/profiles/{fam}/{arch}.json").read_text(encoding="utf-8"))
            idd = f"{alias}|{g['id']}"
            a = anot.loc[idd]
            reales.append({"id_descripcion": idd, "origen": "natural", "modelo": alias, "familia_id": fam, "archivo_id": arch,
                           "columna": info["columna"], "tipo_logico": info["tipo_logico"], "descripcion": g["descripcion"],
                           "y": int(a["etiqueta"] == "con_error"), "tipos_error": a["tipos_error"]})
    df_real = pd.DataFrame(reales)
    sint = generar(df_real, perfiles, semilla=SEMILLA)
    filas = []
    for o in reales + sint:
        perfil = perfiles[o["archivo_id"]]
        res = evaluar_reglas(o["descripcion"], perfil, o["columna"], None, cfg)
        x = calcular_rasgos(o["descripcion"], perfil, o["columna"], None, cfg)
        filas.append({**o, "regla_pred": int(veredicto(res) == "con_error"),
                      **{f"regla_{r['tipo']}": int(r["activada"]) for r in res}, **x,
                      **rasgos_alcance(o["descripcion"], perfil, o["columna"], cfg)})
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- 1b. features de alcance (aporte del grupo)
RE_MUESTRA = re.compile(r"\b(muestra|observad[oa]s?|estas filas|estos registros)\b", re.IGNORECASE)
COLUMNAS_ALCANCE = ("a_n_frases", "a_n_frases_muestra", "a_frac_frases_muestra", "a_regla_fuera_muestra",
                    "a_cifras_sin_respaldo_fuera_muestra", "a_valores_inexistentes_fuera_muestra",
                    "a_fechas_fuera_rango_fuera_muestra", "a_desajuste_tipo_fuera_muestra")


def rasgos_alcance(texto: str, perfil: dict, columna: str, cfg: dict) -> dict:
    """Separa las frases que hablan explícitamente de la muestra («en la muestra va de 1 a 668») de las que afirman algo de
    la columna completa, y recalcula reglas y rasgos solo sobre estas últimas: una cifra de la muestra no contradice el perfil."""
    frases = [f for f in re.split(r"(?<=[.;])\s+", texto.strip()) if f]
    fuera = " ".join(f for f in frases if not RE_MUESTRA.search(f)) or "."
    n_m = sum(bool(RE_MUESTRA.search(f)) for f in frases)
    res = evaluar_reglas(fuera, perfil, columna, None, cfg)
    x = calcular_rasgos(fuera, perfil, columna, None, cfg)
    return {"a_n_frases": len(frases), "a_n_frases_muestra": n_m, "a_frac_frases_muestra": n_m / max(len(frases), 1),
            "a_regla_fuera_muestra": int(veredicto(res) == "con_error"),
            "a_cifras_sin_respaldo_fuera_muestra": x["x_n_cifras_sin_respaldo"],
            "a_valores_inexistentes_fuera_muestra": x["x_n_valores_inexistentes"],
            "a_fechas_fuera_rango_fuera_muestra": x["x_n_fechas_fuera_rango"],
            "a_desajuste_tipo_fuera_muestra": x["x_desajuste_tipo"]}


# ---------------------------------------------------------------- 2. particion por familias (sin fuga)
def elegir_test(df: pd.DataFrame, k: int = 4, objetivo: float = 0.25) -> list[str]:
    """Familias completas al test: combinacion con peso ~25 % y ambas clases presentes; la elige la semilla."""
    import itertools
    rng = np.random.default_rng(SEMILLA)
    fams = sorted(df["familia_id"].unique())
    tot, pos = len(df), df["y"].sum()
    cands = []
    for comb in itertools.combinations(fams, k):
        sub = df[df["familia_id"].isin(comb)]
        peso, tasa = len(sub) / tot, sub["y"].mean()
        nat = sub[sub["origen"] == "natural"]
        if abs(peso - objetivo) <= 0.05 and sub["y"].sum() >= 5 and (1 - sub["y"]).sum() >= 5 \
                and abs(tasa - pos / tot) <= 0.10 and nat["y"].sum() >= 3:
            cands.append(comb)
    return list(cands[rng.integers(len(cands))])


# ---------------------------------------------------------------- 3. metricas
def metricas(y, p) -> dict:
    pr, rc, f1, sop = precision_recall_fscore_support(y, p, labels=[0, 1], zero_division=0)
    return {"exactitud": accuracy_score(y, p),
            "por_clase": {CLASES[i]: {"precision": pr[i], "recall": rc[i], "f1": f1[i], "soporte": int(sop[i])} for i in (0, 1)},
            "macro": {"precision": pr.mean(), "recall": rc.mean(), "f1": f1.mean()},
            "f1_con_error": f1[1], "matriz": confusion_matrix(y, p, labels=[0, 1]).tolist()}


def bootstrap_f1(y, p, B=2000) -> list[float]:
    rng = np.random.default_rng(SEMILLA)
    y, p = np.asarray(y), np.asarray(p)
    vals = []
    for _ in range(B):
        i = rng.integers(0, len(y), len(y))
        vals.append(f1_score(y[i], p[i], pos_label=1, zero_division=0))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def dibujar_matriz(m, titulo, ruta, normalizada=False):
    m = np.asarray(m, dtype=float)
    mostrar = m / m.sum(axis=1, keepdims=True) * 100 if normalizada else m
    fig, ax = plt.subplots(figsize=(4.6, 3.9), dpi=200)
    im = ax.imshow(mostrar, cmap="Blues", vmin=0, vmax=100 if normalizada else mostrar.max())
    for i in range(2):
        for j in range(2):
            txt = f"{mostrar[i, j]:.1f} %" if normalizada else f"{int(m[i, j])}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=13,
                    color="white" if mostrar[i, j] > (50 if normalizada else mostrar.max() / 2) else "#1a1a1a")
    etiquetas = ["Sin error", "Con error"]
    ax.set_xticks([0, 1], etiquetas); ax.set_yticks([0, 1], etiquetas)
    ax.set_xlabel("Clase predicha"); ax.set_ylabel("Clase real (anotación)")
    ax.set_title(titulo, fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout(); fig.savefig(ruta); plt.close(fig)


# ---------------------------------------------------------------- 4. principal
def main():
    df = cargar_datos()
    df.to_csv(RES / "dataset_experimento.csv", index=False, encoding="utf-8")
    FEATS = list(COLUMNAS_X) + list(COLUMNAS_ALCANCE)
    X = df[FEATS].astype(float).values
    y = df["y"].values
    grupos = df["familia_id"].values

    # Particion congelada: son las familias que elegir_test(df) eligio con la semilla 42 en la primera corrida. Se fijan para
    # que corregir una anotacion de entrenamiento no cambie el conjunto de prueba.
    fam_test = FAMILIAS_TEST
    te = df["familia_id"].isin(fam_test).values
    tr = ~te
    cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEMILLA)

    rejillas = {
        "arbol_decision": (DecisionTreeClassifier(random_state=SEMILLA),
                           {"criterion": ["gini", "entropy"], "max_depth": [2, 3, 4, 6, None],
                            "min_samples_leaf": [1, 3, 5, 10], "class_weight": [None, "balanced"]}),
        "random_forest": (RandomForestClassifier(random_state=SEMILLA, n_jobs=-1),
                          {"n_estimators": [100, 300], "max_depth": [3, 6, None], "min_samples_leaf": [1, 3, 5],
                           "max_features": ["sqrt", 0.5], "class_weight": [None, "balanced"]}),
    }
    resultados, modelos = {}, {}
    # lineas base
    dummy = DummyClassifier(strategy="most_frequent").fit(X[tr], y[tr])
    preds = {"mayoritaria": dummy.predict(X[te]), "reglas": df.loc[te, "regla_pred"].values}
    for nombre, (est, grid) in rejillas.items():
        gs = GridSearchCV(est, grid, scoring="f1", cv=cv, n_jobs=-1, refit=True)
        gs.fit(X[tr], y[tr], groups=grupos[tr])
        modelos[nombre] = gs
        preds[nombre] = gs.predict(X[te])
        resultados[nombre] = {"mejores_hiperparametros": gs.best_params_, "f1_validacion_cruzada": gs.best_score_}
    nat_te = (df.loc[te, "origen"] == "natural").values
    for nombre, p in preds.items():
        resultados.setdefault(nombre, {}).update(metricas(y[te], p))
        resultados[nombre]["ic95_f1_con_error"] = bootstrap_f1(y[te], p)
        resultados[nombre]["solo_naturales"] = metricas(y[te][nat_te], p[nat_te])

    # variabilidad: validacion cruzada por familias sobre TODO el corpus, 5 repeticiones con distinta semilla
    variab = {k: [] for k in ["reglas", "arbol_decision", "random_forest"]}
    for rep in range(5):
        cvr = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEMILLA + rep)
        for a, b in cvr.split(X, y, grupos):
            variab["reglas"].append(f1_score(y[b], df["regla_pred"].values[b], zero_division=0))
            for nombre in ("arbol_decision", "random_forest"):
                est = modelos[nombre].best_estimator_.__class__(**modelos[nombre].best_estimator_.get_params())
                est.fit(X[a], y[a])
                variab[nombre].append(f1_score(y[b], est.predict(X[b]), zero_division=0))
    variab_res = {k: {"media": float(np.mean(v)), "desv": float(np.std(v)), "n": len(v)} for k, v in variab.items()}

    mejor = max(("arbol_decision", "random_forest"), key=lambda n: resultados[n]["f1_validacion_cruzada"])
    joblib.dump({"modelo": modelos[mejor].best_estimator_, "columnas": FEATS, "nombre": mejor},
                RES / "modelo.joblib")

    # importancias
    imp = pd.Series(modelos[mejor].best_estimator_.feature_importances_, index=FEATS).sort_values(ascending=False)
    imp.to_csv(RES / "importancia_features.csv", header=["importancia"])
    top = imp.head(10)[::-1]
    fig, ax = plt.subplots(figsize=(6, 3.8), dpi=200)
    ax.barh(top.index, top.values, color="#2b6cb0")
    ax.set_xlabel("Importancia (reducción de impureza)"); ax.set_title(f"Top 10 features – {mejor.replace('_', ' ')}")
    fig.tight_layout(); fig.savefig(FIG / "importancia_features.png"); plt.close(fig)

    # arbol (si gana o como explicacion)
    arbol = modelos["arbol_decision"].best_estimator_
    fig, ax = plt.subplots(figsize=(11, 5), dpi=200)
    plot_tree(arbol, feature_names=FEATS, class_names=["sin_error", "con_error"], filled=True,
              max_depth=3, fontsize=6, ax=ax, impurity=False, proportion=False)
    fig.tight_layout(); fig.savefig(FIG / "arbol_decision.png"); plt.close(fig)

    # matrices
    for nombre in ("reglas", mejor, "arbol_decision", "random_forest"):
        m = resultados[nombre]["matriz"]
        etiqueta = {"reglas": "Verificador por reglas (línea base)", "arbol_decision": "Árbol de decisión",
                    "random_forest": "Random forest"}[nombre]
        dibujar_matriz(m, f"{etiqueta}\nconjunto de prueba (n={int(np.sum(m))})", FIG / f"matriz_{nombre}_abs.png")
        dibujar_matriz(m, f"{etiqueta}\nnormalizada por clase real", FIG / f"matriz_{nombre}_norm.png", normalizada=True)

    # comparacion de modelos
    nombres = ["mayoritaria", "reglas", "arbol_decision", "random_forest"]
    rot = ["Clase\nmayoritaria", "Reglas", "Árbol de\ndecisión", "Random\nforest"]
    f1s = [resultados[n]["f1_con_error"] for n in nombres]
    ics = [resultados[n]["ic95_f1_con_error"] for n in nombres]
    fig, ax = plt.subplots(figsize=(6, 3.6), dpi=200)
    err = np.array([[f - i[0] for f, i in zip(f1s, ics)], [i[1] - f for f, i in zip(f1s, ics)]])
    ax.bar(rot, f1s, yerr=np.clip(err, 0, None), capsize=4, color=["#a0aec0", "#ed8936", "#38a169", "#2b6cb0"])
    for i, v in enumerate(f1s):
        ax.text(i, v + 0.03, f"{v:.2f}", ha="center")
    ax.set_ylim(0, 1.1); ax.set_ylabel("F1 de la clase con_error"); ax.set_title("Comparación con las líneas base (test, IC 95 %)")
    fig.tight_layout(); fig.savefig(FIG / "comparacion_modelos.png"); plt.close(fig)

    # tasa de error por modelo generador y por tipo
    dn = df[df["origen"] == "natural"]
    tasa_modelo = dn.groupby("modelo")["y"].agg(["sum", "count", "mean"]).rename(columns={"sum": "con_error", "count": "n", "mean": "tasa"})
    tipos = {t: dn["tipos_error"].str.contains(t).groupby(dn["modelo"]).mean() for t in TIPOS_ERROR}
    tasa_tipo = pd.DataFrame(tipos)
    tasa_modelo.to_csv(RES / "tasa_error_por_modelo.csv")
    tasa_tipo.to_csv(RES / "tasa_error_por_modelo_y_tipo.csv")
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=200)
    w = 0.26
    xs = np.arange(len(TIPOS_ERROR))
    colores = {"haiku": "#ed8936", "sonnet": "#38a169", "opus": "#2b6cb0"}
    for i, mdl in enumerate(MODELOS_GEN):
        vals = tasa_tipo.loc[mdl].values * 100
        ax.bar(xs + (i - 1) * w, vals, w, label=MODELOS_GEN[mdl], color=colores[mdl])
    ax.set_xticks(xs, ["Rango\nfechas", "Unidades", "Valor\ninexistente", "Tipo de\ncolumna", "Cifras"])
    ax.set_ylabel("% de descripciones"); ax.set_title("Tasa de error por modelo generador y tipo de error")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(FIG / "tasa_error_modelo_tipo.png"); plt.close(fig)

    # reglas: precision por tipo frente a anotacion
    reglas_tipo = {}
    for t in TIPOS_ERROR:
        real = dn["tipos_error"].str.contains(t).astype(int)
        pred = dn[f"regla_{t}"]
        reglas_tipo[t] = {"activaciones": int(pred.sum()), "verdaderos": int(real.sum()),
                          "aciertos": int((pred & real).sum())}

    salida = {
        "n_descripciones": int(len(df)), "n_con_error": int(y.sum()), "n_sin_error": int(len(y) - y.sum()),
        "n_familias": int(df["familia_id"].nunique()), "familias_test": fam_test,
        "n_train": int(tr.sum()), "n_test": int(te.sum()),
        "por_origen": df.groupby("origen")["y"].agg(["count", "sum"]).reset_index().to_dict(orient="records"),
        "test_por_origen": df[te].groupby("origen")["y"].agg(["count", "sum"]).reset_index().to_dict(orient="records"),
        "test_con_error": int(y[te].sum()), "test_sin_error": int(te.sum() - y[te].sum()),
        "mejor_modelo": mejor, "resultados": resultados, "variabilidad_cv_familias": variab_res,
        "tasa_error_por_modelo": tasa_modelo.reset_index().to_dict(orient="records"),
        "tasa_error_por_modelo_y_tipo": tasa_tipo.reset_index().to_dict(orient="records"),
        "reglas_por_tipo": reglas_tipo,
        "importancia_top10": imp.head(10).to_dict(),
    }
    (RES / "metricas.json").write_text(json.dumps(salida, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    # errores del mejor modelo en test (analisis de la matriz)
    dte = df[te].copy(); dte["pred"] = preds[mejor]
    dte[dte["pred"] != dte["y"]][["id_descripcion", "origen", "y", "pred", "regla_pred", "tipos_error", "descripcion"]] \
        .to_csv(RES / "errores_mejor_modelo_test.csv", index=False, encoding="utf-8")
    print(json.dumps({k: salida[k] for k in ("n_descripciones", "n_con_error", "familias_test", "n_test", "mejor_modelo")}, ensure_ascii=False))
    for n in nombres:
        r = resultados[n]
        print(f"{n:15s} acc={r['exactitud']:.3f} F1+={r['f1_con_error']:.3f} macroF1={r['macro']['f1']:.3f} "
              f"P+={r['por_clase']['con_error']['precision']:.3f} R+={r['por_clase']['con_error']['recall']:.3f} M={r['matriz']} IC={r['ic95_f1_con_error']}")
        rn = r["solo_naturales"]
        print(f"   naturales  acc={rn['exactitud']:.3f} F1+={rn['f1_con_error']:.3f} M={rn['matriz']}")
    print("variabilidad", variab_res)
    print(tasa_modelo); print(tasa_tipo.round(3))
    for n in ("arbol_decision", "random_forest"):
        print(n, resultados[n]["mejores_hiperparametros"], round(resultados[n]["f1_validacion_cruzada"], 3))


if __name__ == "__main__":
    main()
