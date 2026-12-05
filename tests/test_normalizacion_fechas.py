from pathlib import Path

import pandas as pd
import pytest

from ia5.normalizacion import ErrorFecha, leer_csv, normalizar_fecha

DD_MM = "DD/MM/AAAA"
MM_DD = "MM/DD/AAAA"


def _una(valor, formato, tolerancia=0):
    return normalizar_fecha(pd.Series([valor]), formato, tolerancia).iloc[0]


def test_trampa_dd_mm():
    assert _una("01/03/2023", DD_MM) == "2023-03-01"


def test_sin_cero_inicial():
    assert _una("17/9/2025", DD_MM) == "2025-09-17"


def test_mm_dd_y_iso():
    assert _una("01/03/2023", MM_DD) == "2023-01-03"
    assert _una("2023-03-01", "AAAA-MM-DD") == "2023-03-01"


def test_contradice_mm_dd():
    with pytest.raises(ErrorFecha) as e:
        _una("25/01/2023", MM_DD, tolerancia=1000)
    assert e.value.ejemplos == ["25/01/2023"]


def test_contradice_dd_mm():
    with pytest.raises(ErrorFecha) as e:
        _una("01/25/2023", DD_MM)
    assert e.value.ejemplos == ["01/25/2023"]


def test_nulos():
    r = normalizar_fecha(pd.Series(["01/03/2023", pd.NA]), DD_MM, 0)
    assert r.iloc[0] == "2023-03-01" and pd.isna(r.iloc[1])


def test_dos_digitos():
    with pytest.raises(ErrorFecha):
        _una("01/03/23", DD_MM, tolerancia=0)


def test_invalida():
    with pytest.raises(ErrorFecha):
        _una("31/02/2023", DD_MM, tolerancia=0)
    assert pd.isna(_una("31/02/2023", DD_MM, tolerancia=1))


def test_max_10_ejemplos():
    with pytest.raises(ErrorFecha) as e:
        normalizar_fecha(pd.Series([f"31/02/20{i:02d}" for i in range(15)]), DD_MM, 0)
    assert len(e.value.ejemplos) == 10


def test_fixture():
    df = leer_csv(Path(__file__).parent / "fixtures" / "FIXTURE_fechas.csv", "utf-8", ";")
    r = normalizar_fecha(df["FECHA"], DD_MM, 0)
    assert r.iloc[:4].tolist() == ["2023-03-01", "2025-09-17", "2024-12-05", "2023-12-31"]
    assert pd.isna(r.iloc[4])


def test_salto_de_linea_final_es_fallo():
    with pytest.raises(ErrorFecha):
        _una("01/03/2023\n", DD_MM)
    with pytest.raises(ErrorFecha):
        _una("2023-03-01\n", "AAAA-MM-DD")
