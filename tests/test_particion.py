import hashlib
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ia5.cli import main
from ia5.config import cargar_entrenamiento, cargar_split
from ia5.particion import (
    ErrorParticion, calcular_pliegues, cargar_etiquetas_familias, elegir_test, escribir_split, hash_ids, proponer_particion,
    resumen_familias, validar_sin_fuga,
)
from ia5.registro import descripciones_analisis
from tests.conftest import escribir_escenario_04


@pytest.fixture
def datos(escenario_04):
    df = cargar_etiquetas_familias()
    return df, dict(cargar_entrenamiento()["particion"])


def test_ninguna_familia_en_train_y_test(datos):
    df, crit = datos
    s = proponer_particion(df, crit)
    assert set(s["familias_test"]) & set(s["familias_train"]) == set()
    assert set(s["familias_test"]) | set(s["familias_train"]) == set(df["familia_id"])


def test_ninguna_familia_en_train_y_validacion_por_pliegue(datos):
    df, crit = datos
    s = proponer_particion(df, crit)
    todas = []
    for p in s["pliegues"]:
        val = set(p["familias_validacion"])
        assert val <= set(s["familias_train"])
        assert not val & set(s["familias_test"])
        assert not val & (set(s["familias_train"]) - val)
        todas += p["familias_validacion"]
    assert sorted(todas) == sorted(s["familias_train"])


def test_validar_sin_fuga_detecta_cruce(datos, tmp_path):
    df, crit = datos
    s = proponer_particion(df, crit)
    s["familias_train"] = s["familias_train"] + [s["familias_test"][0]]
    assert validar_sin_fuga(s)
    with pytest.raises(ErrorParticion):
        escribir_split(s, tmp_path / "split.yaml")
    assert not (tmp_path / "split.yaml").exists()


def test_determinista_semilla_42(datos):
    df, crit = datos
    a, b = proponer_particion(df, crit), proponer_particion(df, crit)
    a.pop("fecha_utc"), b.pop("fecha_utc")
    assert a == b and a["semilla"] == 42


def test_peso_test_en_tolerancia(datos):
    df, crit = datos
    s = proponer_particion(df, crit)
    assert abs(s["proporcion_test_real"] - 0.25) <= crit["tolerancia"]
    assert len(s["familias_test"]) == 4


def test_familias_no_test_respetadas(datos):
    df, crit = datos
    crit["familias_no_test"] = ["FIXTURE_F01", "FIXTURE_F02", "FIXTURE_F03"]
    s = proponer_particion(df, crit)
    assert not set(crit["familias_no_test"]) & set(s["familias_test"])


def test_aborta_clases_insuficientes(escenario_04):
    df = cargar_etiquetas_familias()
    df["y"] = (df["familia_id"] == "FIXTURE_F01").astype(int) * df["y"]  # positivos en una sola familia
    crit = dict(cargar_entrenamiento()["particion"])
    with pytest.raises(ErrorParticion) as e:
        proponer_particion(df, crit)
    assert e.value.mejor_candidato and "tolerancia" in e.value.motivo
    assert not Path("configs/split.yaml").exists()


def test_aborta_menos_de_5_familias_train(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    escribir_escenario_04(tmp_path, n_familias=8)
    df = cargar_etiquetas_familias()
    crit = dict(cargar_entrenamiento()["particion"])
    crit["proporcion_objetivo"], crit["tolerancia"] = 0.5, 0.05
    with pytest.raises(ErrorParticion, match="entrenamiento"):
        proponer_particion(df, crit)


def test_validacion_sin_clase_aborta(datos):
    df, crit = datos
    s = proponer_particion(df, crit)
    train = df[df["familia_id"].isin(s["familias_train"])]
    with pytest.raises(ErrorParticion, match="pliegue"):
        calcular_pliegues(train, min_por_clase=10_000)


def test_congelado_rechaza_sin_forzar(datos, tmp_path):
    df, crit = datos
    s = proponer_particion(df, crit)
    ruta = tmp_path / "split.yaml"
    escribir_split(s, ruta, congelar=True)
    assert yaml.safe_load(ruta.read_text(encoding="utf-8"))["congelado"] is True
    with pytest.raises(ErrorParticion, match="congelado"):
        escribir_split(s, ruta)
    with pytest.raises(ErrorParticion, match="motivo"):
        escribir_split(s, ruta, forzar=True)
    escribir_split(s, ruta, forzar=True, motivo="x")
    hist = yaml.safe_load(ruta.read_text(encoding="utf-8"))["historial"]
    assert len(hist) == 1 and hist[0]["motivo"] == "x" and set(hist[0]) == {"fecha_utc", "motivo", "usuario"}


def test_split_no_usa_features_ni_modelos(escenario_04):
    import shutil
    shutil.rmtree("data/features", ignore_errors=True)
    assert not Path("models").exists()
    s = proponer_particion(cargar_etiquetas_familias(), dict(cargar_entrenamiento()["particion"]))
    assert s["familias_test"]


def test_hash_descripciones(datos):
    df, crit = datos
    s = proponer_particion(df, crit)
    ids = [r["id_descripcion"] for r in descripciones_analisis()]
    assert s["hash_descripciones"] == hash_ids(ids) == hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()


def test_resumen_y_etiquetas_faltantes(escenario_04):
    df = cargar_etiquetas_familias()
    assert resumen_familias(df)["FIXTURE_F01"] == {"n": 12, "con_error": 4, "sin_error": 8}
    ruta = Path("data/annotations/anotaciones_finales.csv")
    finales = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    finales.loc[0, "etiqueta_final"] = ""
    finales.to_csv(ruta, index=False)
    with pytest.raises(ErrorParticion, match="faltan etiquetas"):
        cargar_etiquetas_familias()


def test_cli_split_congelar(escenario_04):
    assert main(["split", "--congelar"]) == 0
    s = cargar_split(Path("configs/split.yaml"))
    assert s["congelado"] is True and len(s["familias_test"]) == 4
    assert main(["split"]) == 1  # congelado: rechaza sin --forzar
    assert main(["split", "--forzar", "--motivo", "prueba"]) == 0


def test_elegir_test_conteos_a_mano():
    conteos = {f"F{i}": {"n": 10, "con_error": 3, "sin_error": 7} for i in range(8)}
    crit = {"n_familias_test": 2, "proporcion_objetivo": 0.25, "tolerancia": 0.0, "min_por_clase": 1, "familias_no_test": []}
    assert len(elegir_test(conteos, crit)) == 2
