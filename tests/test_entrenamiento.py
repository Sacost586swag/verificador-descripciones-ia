from argparse import Namespace

import numpy as np
import pandas as pd
import pytest

import ia5.entrenamiento as ent
from ia5.config import cargar_entrenamiento
from ia5.entrenamiento import (
    ErrorDatos, cargar_conjunto, comando_train, construir_pipeline, entrenar, filas_entrenamiento, pliegues_indices,
)


@pytest.fixture
def datos(split_04):
    df = cargar_conjunto()
    return df, split_04, filas_entrenamiento(df, split_04)


def test_pliegues_coinciden_con_split(datos):
    df, split, tr = datos
    for p, (a, v) in zip(split["pliegues"], pliegues_indices(tr, split)):
        assert set(tr["familia_id"].iloc[v]) == set(p["familias_validacion"])
        assert not set(tr["familia_id"].iloc[a]) & set(p["familias_validacion"])
        assert len(a) + len(v) == len(tr)


def test_pliegues_estables_ante_reorden(datos):
    df, split, _ = datos
    barajado = filas_entrenamiento(df.sample(frac=1, random_state=3), split)
    for p, (_, v) in zip(split["pliegues"], pliegues_indices(barajado, split)):
        assert set(barajado["familia_id"].iloc[v]) == set(p["familias_validacion"])


def test_gridsearch_usa_pliegues_precalculados(datos, monkeypatch):
    df, split, tr = datos
    vistos = []

    real = ent.GridSearchCV

    def espia(*a, **kw):
        vistos.append(kw["cv"])
        return real(*a, **kw)

    monkeypatch.setattr(ent, "GridSearchCV", espia)
    entrenar(tr, split, cargar_entrenamiento())
    esperado = pliegues_indices(tr, split)
    assert len(vistos) == 2 and all(isinstance(cv, list) for cv in vistos)
    for cv in vistos:
        for (a, v), (ea, ev) in zip(cv, esperado):
            assert np.array_equal(a, ea) and np.array_equal(v, ev)


def test_train_no_recibe_test_espia(split_04, monkeypatch):
    recibido = {}
    original = ent.entrenar

    def espia(df_train, split, cfg, sinteticos=None, variante="base"):
        recibido["df"], recibido["split"] = df_train, split
        return original(df_train, split, cfg, sinteticos, variante)

    monkeypatch.setattr(ent, "entrenar", espia)
    assert comando_train(Namespace(parcial=False, con_aumento=False)) == 0
    df_total = cargar_conjunto()
    ids_test = set(df_total.loc[df_total["familia_id"].isin(split_04["familias_test"]), "id_descripcion"])
    assert ids_test and not ids_test & set(recibido["df"]["id_descripcion"])
    assert not set(recibido["df"]["familia_id"]) & set(split_04["familias_test"])


def test_filas_entrenamiento_rechaza_familia_fuera_de_split(datos):
    df, split, tr = datos
    assert not set(tr["familia_id"]) & set(split["familias_test"])
    with pytest.raises(ErrorDatos, match="split.yaml"):
        filas_entrenamiento(df.assign(familia_id=df["familia_id"].replace("FIXTURE_F01", "FIXTURE_NUEVA")), split)


def test_semilla_mismo_modelo(datos):
    _, split, tr = datos
    a, b = entrenar(tr, split, cargar_entrenamiento()), entrenar(tr, split, cargar_entrenamiento())
    X = ent.matriz_x(tr)
    for n in ent.MODELOS:
        assert a[n]["busqueda"]["mejores"] == b[n]["busqueda"]["mejores"]
        assert np.array_equal(a[n]["pipeline"].predict_proba(X), b[n]["pipeline"].predict_proba(X))
        assert a[n]["umbral"] == b[n]["umbral"]


def test_random_state_explicito():
    for n in ent.MODELOS:
        assert construir_pipeline(n).get_params()["clf__random_state"] == 42


def test_entrenar_devuelve_estructura(datos):
    _, split, tr = datos
    r = entrenar(tr, split, cargar_entrenamiento())
    for n in ent.MODELOS:
        assert {"pipeline", "prob_oof", "umbral", "f1_oof", "busqueda"} <= set(r[n])
        assert not np.isnan(r[n]["prob_oof"]).any()  # sin sintéticos todas las filas son validación en algún pliegue
        assert {"rejilla", "mejores", "f1_cv_media", "f1_cv_std", "cv_results"} <= set(r[n]["busqueda"])


def test_aumento_sinteticos_solo_en_train_de_pliegue(datos):
    _, split, tr = datos
    sint = tr.head(6).copy()
    sint["sintetico"], sint["y"] = 1, 1
    sint["id_descripcion"] = [f"S{i}" for i in range(6)]
    comb = ent.combinar(tr, sint)
    for (a, v) in pliegues_indices(tr, split, sint):
        assert (comb["sintetico"].iloc[v] == 0).all()


def test_sinteticos_de_familia_validacion_excluidos_del_pliegue(datos):
    """RF-4: un sintético con familia_origen en la validación de un pliegue no entra al entrenamiento de ese pliegue."""
    _, split, tr = datos
    fam_val = split["pliegues"][0]["familias_validacion"][0]
    sint = tr[tr["familia_id"] == fam_val].head(3).copy()
    sint["sintetico"], sint["y"] = 1, 1
    comb = ent.combinar(tr, sint)
    a, v = pliegues_indices(tr, split, sint)[0]
    idx_sint = np.flatnonzero(comb["sintetico"].to_numpy() == 1)
    assert not set(idx_sint) & set(a) and not set(idx_sint) & set(v)
    a1, _ = pliegues_indices(tr, split, sint)[1]  # en otro pliegue sí entrenan
    assert set(idx_sint) <= set(a1)


def test_aumento_umbral_solo_con_reales(datos):
    _, split, tr = datos
    sint = tr.head(10).copy()
    sint["sintetico"], sint["y"] = 1, 1
    sint["id_descripcion"] = [f"S{i}" for i in range(10)]
    r = entrenar(tr, split, cargar_entrenamiento(), sint, "aug")
    for n in ent.MODELOS:
        p = r[n]["prob_oof"]
        assert np.isnan(p[len(tr):]).all() and not np.isnan(p[:len(tr)]).any()
