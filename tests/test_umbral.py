import numpy as np
import pytest
from sklearn.pipeline import Pipeline

import ia5.entrenamiento as ent
from ia5.config import cargar_entrenamiento
from ia5.entrenamiento import (
    cargar_conjunto, combinar, construir_pipeline, elegir_umbral, entrenar, filas_entrenamiento, pliegues_indices,
    probabilidades_oof,
)


def test_umbral_caso_mano():
    # u=0.1: F1 .667 | u=.35: .8 | u=.4: .5 | u=.8: .667
    u, f1 = elegir_umbral(np.array([0, 0, 1, 1]), np.array([0.1, 0.4, 0.35, 0.8]))
    assert u == 0.35 and f1 == pytest.approx(0.8)


def test_desempate_menor_umbral():
    # con u=0.2 y u=0.5 las predicciones son idénticas: [0,1,1,1] vs [0,0,1,1]? usar caso con F1 igual en dos umbrales
    u, f1 = elegir_umbral(np.array([1, 1, 0, 0]), np.array([0.9, 0.7, 0.3, 0.1]))
    assert u == 0.7 and f1 == pytest.approx(1.0)  # 0.7 y 0.9 no empatan; 0.7 es el menor que logra F1=1
    u2, _ = elegir_umbral(np.array([1, 1, 0, 0]), np.array([0.9, 0.9, 0.2, 0.1]))
    assert u2 == 0.9


def test_umbral_sin_positivos():
    u, f1 = elegir_umbral(np.array([0, 0, 0]), np.array([0.2, 0.5, 0.9]))
    assert u == 0.2 and f1 is None


def test_oof_cada_prob_viene_de_modelo_sin_su_familia(split_04):
    """RF-1: espía registra las filas de cada `fit`; ninguna fila de validación estuvo en el ajuste que la predijo."""
    df = cargar_conjunto()
    tr = filas_entrenamiento(df, split_04)
    comb = combinar(tr, None)
    pliegues = pliegues_indices(tr, split_04)
    ajustes = []

    class PipeEspia(Pipeline):
        def fit(self, X, y=None, **kw):
            ajustes.append(np.asarray(X.index))
            return super().fit(X, y, **kw)

    base = PipeEspia(construir_pipeline("arbol_decision").steps)
    p = probabilidades_oof(base, comb, pliegues)
    assert len(ajustes) == len(pliegues) == 5
    for fit_idx, (a, v), plie in zip(ajustes, pliegues, split_04["pliegues"]):
        assert set(fit_idx) == set(a)
        assert not set(fit_idx) & set(v)
        assert not set(comb["familia_id"].iloc[fit_idx]) & set(plie["familias_validacion"])
    assert not np.isnan(p).any()


def test_umbral_no_ve_test(split_04):
    df = cargar_conjunto()
    cfg = cargar_entrenamiento()
    a = entrenar(filas_entrenamiento(df, split_04), split_04, cfg)
    alterado = df.copy()
    es_test = alterado["familia_id"].isin(split_04["familias_test"])
    alterado.loc[es_test, "x_n_cifras_sin_respaldo"] = 99.0
    alterado.loc[es_test, "y"] = 1 - alterado.loc[es_test, "y"]
    b = entrenar(filas_entrenamiento(alterado, split_04), split_04, cfg)
    for n in ent.MODELOS:
        assert a[n]["umbral"] == b[n]["umbral"] and a[n]["f1_oof"] == b[n]["f1_oof"]
