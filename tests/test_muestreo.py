from pathlib import Path

import pandas as pd

from ia5.muestreo import ruta_muestra, tomar_muestra


def _tabla(n):
    return pd.DataFrame({"x": range(n)})


def test_misma_semilla():
    df = _tabla(100)
    assert list(tomar_muestra(df).index) == list(tomar_muestra(df).index)


def test_semilla_distinta():
    df = _tabla(100)
    assert list(tomar_muestra(df, semilla=42).index) != list(tomar_muestra(df, semilla=43).index)


def test_20_filas():
    assert len(tomar_muestra(_tabla(100))) == 20


def test_tabla_corta():
    assert len(tomar_muestra(_tabla(7))) == 7


def test_toda_la_tabla():
    assert tomar_muestra(_tabla(1000)).index.max() > 500


def test_ruta_muestra():
    assert ruta_muestra("fam", "arch") == Path("data/samples/fam/arch_muestra.csv")
