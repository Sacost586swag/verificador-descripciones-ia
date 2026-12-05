from pathlib import Path

import pandas as pd

from ia5.muestreo import ruta_muestra, sin_dato_personal, tomar_muestra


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


def test_descarta_filas_con_dato_personal_embebido():
    df = pd.DataFrame({"texto": [
        "FIXTURE_ oferente con RUC 0912345678001 cumple",  # 13 digitos dentro de texto libre
        "FIXTURE_ escribir a persona@ejemplo.test por favor",  # correo
        "FIXTURE_ contrato 2025 sin datos personales",
    ], "n": ["1", "2", "3"]})
    limpio, n = sin_dato_personal(df)
    assert n == 2 and list(limpio["n"]) == ["3"]
    assert sin_dato_personal(_tabla(5))[1] == 0

