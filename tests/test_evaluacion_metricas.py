import inspect
import json

import numpy as np
import pandas as pd
import pytest

import ia5.evaluacion as ev
from ia5.catalogo import TIPOS_ERROR
from ia5.config import cargar_entrenamiento
from ia5.entrenamiento import cargar_conjunto, entrenar, filas_entrenamiento, matriz_x, pliegues_indices
from ia5.evaluacion import (
    analisis_errores, bootstrap_pareado, comparar_con_reglas, importancia_oof, importancia_test, indices_bootstrap,
    matriz_confusion, metricas_binarias, pesos_bootstrap, predecir_mayoritaria, predecir_reglas, reglas_por_tipo, resumen_datos,
    tasas_error,
)
from ia5.rasgos import COLUMNAS_X


def _res(tipo_activo=None, regla="X.r", evaluable=True):
    return [{"tipo": t, "regla_id": regla if t == tipo_activo else None, "activada": t == tipo_activo, "evaluable": evaluable,
             "fragmentos": [], "valor_citado": None, "valor_esperado": None, "explicacion": ""} for t in TIPOS_ERROR]


def _df():
    filas = [("A", "c1", 1, "CIFRAS", "CIFRAS"), ("A", "c2", 0, None, None), ("A", "c3", 0, None, "UNIDADES"),
             ("B", "c1", 1, "CIFRAS", None), ("B", "c2", 1, "UNIDADES", "UNIDADES"), ("B", "c3", 0, None, None)]
    out = []
    for i, (mod, col, y, tipo, regla) in enumerate(filas):
        out.append({"id_descripcion": f"id{i}", "familia_id": "F", "columna_id": f"F:{col}", "modelo_alias": mod, "y": y,
                    **{f"err_{t}": int(t == tipo) for t in TIPOS_ERROR}, "otro_error": 0, "fragmento_error_final": "frag" if y else "",
                    "veredicto_reglas": "con_error" if regla else "sin_error", "resultados_reglas": _res(regla, f"{regla}.x" if regla else "")})
    return pd.DataFrame(out)


# --- líneas base ---------------------------------------------------------------------------------------------
def test_mayoritaria_usa_solo_y_train():
    assert predecir_mayoritaria(np.array([0, 0, 0, 1]), 5).tolist() == [0] * 5
    assert predecir_mayoritaria(np.array([1, 1, 0]), 3).tolist() == [1] * 3
    assert predecir_mayoritaria(np.array([0, 1]), 2).tolist() == [1, 1]  # empate: clase positiva


def test_firma_mayoritaria_no_recibe_test():
    assert list(inspect.signature(predecir_mayoritaria).parameters) == ["y_train", "n"]


def test_reglas_desde_veredicto():
    assert predecir_reglas(_df()).tolist() == [1, 0, 1, 0, 1, 0]


# --- métricas ------------------------------------------------------------------------------------------------
def test_caso_mano():
    m = metricas_binarias([0, 0, 0, 1, 1], [0, 1, 0, 1, 0])
    assert m["matriz"]["absoluta"] == [[2, 1], [1, 1]]
    assert m["por_clase"]["con_error"]["precision"] == pytest.approx(0.5)
    assert m["por_clase"]["con_error"]["recall"] == pytest.approx(0.5)
    assert m["por_clase"]["con_error"]["f1"] == pytest.approx(0.5)
    assert m["por_clase"]["sin_error"]["f1"] == pytest.approx(2 / 3)
    assert m["por_clase"]["con_error"]["soporte"] == 2 and m["por_clase"]["sin_error"]["soporte"] == 3
    assert m["macro"]["f1"] == pytest.approx((0.5 + 2 / 3) / 2) and m["accuracy"] == pytest.approx(0.6)
    assert m["indefinidas"] == []


def test_filas_normalizadas_suman_1():
    n = matriz_confusion([0, 0, 0, 1, 1], [0, 1, 0, 1, 0])["normalizada"]
    assert [sum(f) for f in n] == pytest.approx([1.0, 1.0])


def test_fila_suma_cero_null():
    n = matriz_confusion([0, 0, 0], [0, 1, 0])["normalizada"]
    assert n[1] == [None, None] and n[0] == pytest.approx([2 / 3, 1 / 3])


def test_division_cero_indefinida():
    m = metricas_binarias([0, 1, 1], [0, 0, 0])
    assert m["por_clase"]["con_error"]["precision"] is None
    assert "por_clase.con_error.precision" in m["indefinidas"] and m["macro"]["precision"] is None
    assert m["por_clase"]["con_error"]["recall"] == 0.0  # definida: hay positivos y no se detectó ninguno


def test_json_serializable():
    json.dumps(metricas_binarias([0, 1, 1], [0, 0, 0]), allow_nan=False)


# --- bootstrap -----------------------------------------------------------------------------------------------
def test_unidad_es_columna_id():
    ids = pd.Series(["a", "a", "a", "b", "b", "c", "d", "d"])
    w = pesos_bootstrap(ids, 30, 42)
    for fila in w:
        for col in "abcd":
            assert len(set(fila[(ids == col).to_numpy()])) == 1  # todas las filas de una columna entran con igual multiplicidad
    idx = next(iter(indices_bootstrap(ids, 1, 42)))
    assert len(idx) == w[0].sum()


def test_reproducible():
    df = _df().assign(y=[1, 0, 0, 1, 1, 0])
    p = {"m": np.array([1, 0, 0, 1, 0, 0]), "reglas": np.array([1, 0, 1, 0, 1, 0])}
    assert bootstrap_pareado(df, p, 60, 0.95, 42) == bootstrap_pareado(df, p, 60, 0.95, 42)


def test_replicas_pareadas(monkeypatch):
    llamadas = []
    original = ev.indices_bootstrap
    monkeypatch.setattr(ev, "indices_bootstrap", lambda *a, **k: (llamadas.append(1), original(*a, **k))[1])
    df = _df()
    pred = np.array([1, 0, 0, 1, 1, 0])
    boot = bootstrap_pareado(df, {"a": pred, "reglas": pred.copy()}, 40, 0.95, 42)
    assert len(llamadas) == 1  # un solo remuestreo para todos los modelos
    assert boot["diferencias"]["a"]["f1_con_error"]["ic95"] == [0.0, 0.0] and boot["diferencias"]["a"]["f1_macro"]["punto"] == 0.0
    assert boot["ic95"]["a"] == boot["ic95"]["reglas"]


def test_replicas_sin_clase_descartadas():
    df = pd.DataFrame({"y": [1, 1, 0, 0, 0, 0], "columna_id": ["p", "p", "q", "q", "r", "r"]})
    boot = bootstrap_pareado(df, {"m": np.array([1, 1, 0, 0, 0, 0]), "reglas": np.array([1, 0, 0, 0, 0, 0])}, 200, 0.95, 42)
    assert boot["replicas_invalidas"] > 0 and boot["replicas_validas"] + boot["replicas_invalidas"] == 200
    assert boot["ic95"]["m"]["por_clase"]["con_error"]["f1"] is not None


def test_diferencia_signo():
    rs = np.random.default_rng(1)
    y = rs.integers(0, 2, 60)
    df = pd.DataFrame({"y": y, "columna_id": [f"c{i // 2}" for i in range(60)]})
    mejor = comparar_con_reglas({}, bootstrap_pareado(df, {"m": y, "reglas": 1 - y}, 100, 0.95, 42))["m"]
    assert mejor["ml_supera_reglas"] is True and mejor["ic_excluye_cero"] is True
    peor = comparar_con_reglas({}, bootstrap_pareado(df, {"m": 1 - y, "reglas": y}, 100, 0.95, 42))["m"]
    assert peor["ml_supera_reglas"] is False and peor["ic_excluye_cero"] is True and peor["dif_f1_con_error"] < 0


# --- tasas ---------------------------------------------------------------------------------------------------
def test_tasa_por_modelo_mano():
    t = tasas_error(_df(), 50, 42)["anotacion"]
    assert t["por_modelo"]["A"]["tasa"] == pytest.approx(1 / 3) and t["por_modelo"]["B"]["tasa"] == pytest.approx(2 / 3)
    assert t["por_modelo"]["A"]["n"] == 3 and len(t["por_modelo"]["A"]["ic95"]) == 2


def test_tasa_por_tipo_desde_err():
    t = tasas_error(_df(), 50, 42)["anotacion"]
    assert t["por_tipo"]["CIFRAS"]["tasa"] == pytest.approx(2 / 6) and t["por_tipo"]["UNIDADES"]["tasa"] == pytest.approx(1 / 6)
    assert t["por_modelo_y_tipo"]["B"]["UNIDADES"]["tasa"] == pytest.approx(1 / 3)


def test_una_descripcion_con_dos_tipos_cuenta_en_ambos():
    df = _df()
    df.loc[0, "err_UNIDADES"] = 1
    t = tasas_error(df, 20, 42)["anotacion"]["por_tipo"]
    assert t["CIFRAS"]["tasa"] == pytest.approx(2 / 6) and t["UNIDADES"]["tasa"] == pytest.approx(2 / 6)


def test_version_reglas_usa_activadas():
    t = tasas_error(_df(), 20, 42)["reglas"]
    # A: reglas activadas en las filas 0 (CIFRAS) y 2 (UNIDADES) = 2/3; B: solo la fila 4 (UNIDADES) = 1/3
    assert t["por_modelo"]["A"]["tasa"] == pytest.approx(2 / 3) and t["por_modelo"]["B"]["tasa"] == pytest.approx(1 / 3)
    assert t["por_tipo"]["UNIDADES"]["tasa"] == pytest.approx(2 / 6)


def test_modelo_alias_solo_para_agrupar(escenario_04):
    assert "modelo_alias" not in matriz_x(cargar_conjunto()).columns


# --- reglas por tipo -----------------------------------------------------------------------------------------
def test_2x2_por_tipo_mano():
    r = reglas_por_tipo(_df())["por_tipo"]["CIFRAS"]
    # activaciones CIFRAS: fila0 (real 1) VP; fila 3 no se activó con real 1 -> FN; sin falsos positivos
    assert r["precision"] == pytest.approx(1.0) and r["recall"] == pytest.approx(0.5) and r["soporte"] == 2
    u = reglas_por_tipo(_df())["por_tipo"]["UNIDADES"]
    assert u["precision"] == pytest.approx(0.5) and u["recall"] == pytest.approx(1.0)  # fila 2 es FP, fila 4 VP


def test_no_evaluables_separadas():
    df = _df()
    df.at[0, "resultados_reglas"] = _res(None, evaluable=False)
    r = reglas_por_tipo(df)["por_tipo"]["CIFRAS"]
    assert r["no_evaluables"] == 1 and r["soporte"] == 1  # la fila 0 sale de la 2x2


def test_por_regla_id_y_precision_indefinida():
    out = reglas_por_tipo(_df())
    assert out["por_regla"]["CIFRAS.x"]["tipo"] == "CIFRAS" and out["por_regla"]["CIFRAS.x"]["activaciones"] == 1
    assert reglas_por_tipo(_df().iloc[[1, 5]])["por_tipo"]["CIFRAS"]["precision"] is None


# --- análisis de errores y resumen --------------------------------------------------------------------------
def test_fp_fn_del_test_y_humano_sin_regla():
    df = _df()
    test = df.iloc[:4]
    err = analisis_errores(test, np.array([1, 1, 0, 0]), df)
    cat = dict(zip(err["id_descripcion"] + "|" + err["categoria"], err["tipos"]))
    assert "id1|FP" in cat and "id3|FN" in cat and "id0|FP" not in cat
    assert (err["categoria"] == "humano_sin_regla").sum() == 1 and "id3|humano_sin_regla" in cat
    assert json.loads(err["salida_reglas"].iloc[0])[0]["tipo"] == "RANGO_FECHAS"


def test_resumen_datos():
    r = resumen_datos(_df().assign(modelo_alias=["A", "A", "A", "B", "B", "B"]))
    assert r["n_descripciones"] == 6 and r["n_columnas"] == 3 and r["clases"]["con_error"] == 3
    assert r["por_modelo"]["A"] == {"n": 3, "con_error": 1, "sin_error": 2} and r["por_tipo"]["CIFRAS"] == 2
    assert r["operaciones_limpieza"]


# --- importancia ---------------------------------------------------------------------------------------------
def test_importancia_feature_informativa_gana(split_04):
    df = cargar_conjunto()
    tr = filas_entrenamiento(df, split_04)
    cfg = cargar_entrenamiento()
    res = entrenar(tr, split_04, cfg)["arbol_decision"]
    test = df[df["familia_id"].isin(split_04["familias_test"])]
    imp_t = importancia_test(res["pipeline"], matriz_x(test), test["y"], res["umbral"], 3, 42)
    imp_v = importancia_oof("arbol_decision", tr, pliegues_indices(tr, split_04), res["busqueda"]["mejores"], res["umbral"], 3, 42)
    for imp in (imp_t, imp_v):
        assert set(imp) == set(COLUMNAS_X)
        assert max(imp, key=lambda f: imp[f]["media"]) in ("x_n_cifras_sin_respaldo", "x_frac_cifras_sin_respaldo")
    assert imp_t == importancia_test(res["pipeline"], matriz_x(test), test["y"], res["umbral"], 3, 42)  # reproducible
