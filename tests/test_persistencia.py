import json
from argparse import Namespace
from pathlib import Path

import numpy as np
import pytest

import ia5.entrenamiento as ent
from ia5.config import cargar_entrenamiento
from ia5.entrenamiento import (
    ErrorVersion, cargar_conjunto, cargar_modelo, comando_train, elegir_mejor, entrenar, filas_entrenamiento, guardar_modelos,
    matriz_x,
)
from ia5.rasgos import COLUMNAS_X


@pytest.fixture
def entrenado(split_04, tmp_path):
    tr = filas_entrenamiento(cargar_conjunto(), split_04)
    res = entrenar(tr, split_04, cargar_entrenamiento())
    ids = list(tr["id_descripcion"])
    guardar_modelos(res, split_04, tmp_path / "m", "base", ids, ids, "fixture")
    return tr, res, tmp_path / "m"


def test_guardar_y_cargar(entrenado):
    tr, res, d = entrenado
    X = matriz_x(tr)
    for n in ent.MODELOS:
        modelo, meta = cargar_modelo(n, d)
        assert np.array_equal(modelo.predict_proba(X), res[n]["pipeline"].predict_proba(X))
        assert meta["umbral"] == res[n]["umbral"]


def test_version_distinta_aborta(entrenado):
    _, _, d = entrenado
    ruta = d / "metadatos.json"
    meta = json.loads(ruta.read_text(encoding="utf-8"))
    meta["arbol_decision"]["sklearn_version"] = "0.0.1"
    ruta.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(ErrorVersion) as e:
        cargar_modelo("arbol_decision", d)
    assert "0.0.1" in str(e.value) and "1.6.1" in str(e.value)


def test_metadatos_campos(entrenado, split_04):
    _, _, d = entrenado
    meta = json.loads((d / "metadatos.json").read_text(encoding="utf-8"))["random_forest"]
    for campo in ("sklearn_version", "semilla", "hiperparametros", "features", "umbral", "hash_entrenamiento", "fecha_utc",
                  "variante", "datos_origen", "hash_split"):
        assert campo in meta
    assert meta["features"] == list(COLUMNAS_X) and meta["semilla"] == 42
    assert meta["hash_split"] == split_04["hash_descripciones"] and meta["datos_origen"] == "fixture"


def test_mejor_por_f1_oof_no_test():
    r = {"arbol_decision": {"f1_oof": 0.6}, "random_forest": {"f1_oof": 0.5}}
    assert elegir_mejor(r) == {"nombre": "arbol_decision", "criterio": "f1_oof_con_error", "valor_oof": 0.6}
    r["random_forest"]["f1_oof"] = 0.7
    assert elegir_mejor(r)["nombre"] == "random_forest"
    import inspect
    assert list(inspect.signature(elegir_mejor).parameters) == ["resultados"]


def test_empate_mejor_arbol():
    assert elegir_mejor({"arbol_decision": {"f1_oof": 0.5}, "random_forest": {"f1_oof": 0.5}})["nombre"] == "arbol_decision"


def test_mejor_modelo_json_escrito(entrenado):
    _, _, d = entrenado
    assert json.loads((d / "mejor_modelo.json").read_text(encoding="utf-8"))["criterio"] == "f1_oof_con_error"


def test_comando_train_escribe_en_tmp(split_04):
    assert comando_train(Namespace(parcial=False, con_aumento=False)) == 0
    assert Path("models/arbol_decision.joblib").exists() and Path("models/random_forest.joblib").exists()
    assert Path("models/mejor_modelo.json").exists()  # relativo al tmp_path del escenario, no al repositorio


def test_train_aborta_si_cambian_las_descripciones(split_04):
    ruta = Path("data/descriptions/descriptions.jsonl")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    ruta.write_text("\n".join(lineas[:-1]) + "\n", encoding="utf-8")
    assert comando_train(Namespace(parcial=False, con_aumento=False)) == 1
    assert not Path("models").exists()
