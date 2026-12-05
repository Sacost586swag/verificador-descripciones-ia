import math
from pathlib import Path

import pandas as pd
import pytest

from ia5.normalizacion import ErrorDecimal, leer_csv, normalizar_decimal


def _uno(valor, decimal, miles):
    return normalizar_decimal(pd.Series([valor]), decimal, miles, 0.0).iloc[0]


def test_trampa_coma():
    assert _uno("1234,50", ",", None) == 1234.5


def test_miles_punto():
    assert _uno("1.234,50", ",", ".") == 1234.5


def test_ingles():
    assert _uno("1,234.50", ".", ",") == 1234.5


def test_entero_sin_decimales():
    assert _uno("240000", ",", None) == 240000.0


def test_negativo_y_vacio():
    r = normalizar_decimal(pd.Series(["-12,5", pd.NA]), ",", None, 0.0)
    assert r.iloc[0] == -12.5 and math.isnan(r.iloc[1])


def test_punto_inesperado_es_fallo():
    # "1.234" con decimal coma y sin miles no puede leerse como 1.234 en silencio.
    with pytest.raises(ErrorDecimal):
        _uno("1.234", ",", None)


def test_tolerancia():
    s = pd.Series(["1,0", "abc", "2,0", "3,0"])
    with pytest.raises(ErrorDecimal) as e:
        normalizar_decimal(s, ",", None, 20.0)
    assert "abc" not in str(e.value)
    r = normalizar_decimal(s, ",", None, 30.0)
    assert math.isnan(r.iloc[1]) and r.iloc[[0, 2, 3]].tolist() == [1.0, 2.0, 3.0]


def test_fixture():
    df = leer_csv(Path(__file__).parent / "fixtures" / "FIXTURE_decimales.csv", "utf-8", ";")
    r = normalizar_decimal(df["MONTO"], ",", ".", 0.0)
    assert r.iloc[[0, 1, 2, 4]].tolist() == [1234.5, 240000.0, -12.5, 0.99]
    assert math.isnan(r.iloc[3])


def test_no_finitos_son_fallo():
    for texto in ("inf", "-inf", "nan", "1e999"):
        with pytest.raises(ErrorDecimal):
            _uno(texto, ".", None)
    r = normalizar_decimal(pd.Series(["1.5", "inf"]), ".", None, 50.0)
    assert r.iloc[0] == 1.5 and math.isnan(r.iloc[1])
