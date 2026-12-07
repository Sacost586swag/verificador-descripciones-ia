from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ia5.entrenamiento import ErrorDatos, cargar_conjunto, exigir_datos_reales, matriz_x
from ia5.rasgos import COLUMNAS_X


def test_fixture_aborta_guarda(escenario_04):
    df = cargar_conjunto()
    with pytest.raises(ErrorDatos, match="fixture"):
        exigir_datos_reales(df)


def test_todo_real_pasa_y_una_fila_no_real_aborta(escenario_04):
    df = cargar_conjunto()
    df["datos_origen"] = "real"
    exigir_datos_reales(df)
    df.loc[3, "datos_origen"] = np.nan
    with pytest.raises(ErrorDatos, match="no son datos reales"):
        exigir_datos_reales(df)


def test_sin_etiqueta_aborta_y_parcial_continua(escenario_04):
    ruta = Path("data/annotations/anotaciones_finales.csv")
    finales = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    finales.loc[:2, "etiqueta_final"] = ""
    finales.to_csv(ruta, index=False)
    with pytest.raises(ErrorDatos, match="3 de"):
        cargar_conjunto()
    df = cargar_conjunto(parcial=True)
    assert len(df) == 15 * 12 - 3 and df.attrs["parcial"] is True and df.attrs["sin_etiqueta"] == 3


def test_id_duplicado_aborta(escenario_04):
    ruta = Path("data/features/features.csv")
    f = pd.read_csv(ruta)
    pd.concat([f, f.iloc[[0]]]).to_csv(ruta, index=False)
    with pytest.raises(ErrorDatos, match="repetido"):
        cargar_conjunto()


def test_familia_duplicada_aborta(escenario_04):
    ruta = Path("data/features/features.csv")
    f = pd.read_csv(ruta)
    f.loc[0, "familia_id"] = "fixture_f01"
    f.to_csv(ruta, index=False)
    with pytest.raises(ErrorDatos, match="mayúsculas"):
        cargar_conjunto()


def test_x_es_exactamente_columnas_x(escenario_04):
    df = cargar_conjunto()
    X = matriz_x(df)  # el df trae modelo_alias, err_*, y, veredicto_reglas...
    assert list(X.columns) == list(COLUMNAS_X)
    assert not any(c.startswith(("err_", "modelo")) or c in ("y", "veredicto_reglas", "familia_id") for c in X.columns)
    with pytest.raises(ErrorDatos):
        matriz_x(df.assign(x_desconocida=1.0))
    with pytest.raises(ErrorDatos):
        matriz_x(df.drop(columns=["x_n_cifras"]))


def test_x_con_valores_faltantes_aborta(escenario_04):
    df = cargar_conjunto()
    df.loc[0, "x_pct_nulos"] = np.nan
    with pytest.raises(ErrorDatos, match="faltantes"):
        matriz_x(df)


def test_solo_analisis_true(escenario_04):
    import json
    ruta = Path("data/descriptions/descriptions.jsonl")
    lineas = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]
    lineas[0]["analisis"] = False
    ruta.write_text("".join(json.dumps(l) + "\n" for l in lineas), encoding="utf-8")
    assert len(cargar_conjunto()) == 15 * 12 - 1


def test_faltan_reglas_aborta(escenario_04):
    ruta = Path("data/features/reglas.jsonl")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    ruta.write_text("\n".join(lineas[1:]) + "\n", encoding="utf-8")
    with pytest.raises(ErrorDatos, match="faltan reglas"):
        cargar_conjunto()
