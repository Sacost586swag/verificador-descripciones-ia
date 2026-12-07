import json
from types import SimpleNamespace

import pandas as pd
import pytest

from ia5.generacion import (
    construir_entradas, detectar_muestreo, muestra_como_entrada, ruta_cache_perfil,
)
from tests.fixtures.FIXTURE_cliente_falso import ClienteFalso
from tests.fixtures.FIXTURE_entorno import ARCHIVO, FAMILIA, instalar_fixture


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    instalar_fixture(tmp_path)
    return tmp_path


def autoddg_contado():
    """AutoDDG real con ClienteFalso; `profile_dataframe` cuenta las llamadas y los df recibidos."""
    from autoddg import AutoDDG

    a = AutoDDG(client=ClienteFalso(), model_name="fixture-modelo")
    original, vistos = a.profile_dataframe, []

    def contado(df):
        vistos.append(df)
        return original(df)

    a.profile_dataframe = contado
    return a, vistos


def test_entradas_sin_excluidas(entorno):
    a, vistos = autoddg_contado()
    e = construir_entradas(FAMILIA, ARCHIVO, a)
    assert e["columnas"] == ["MARCA", "AVALUO", "FECHA_COMPRA"]
    assert "RUC" not in e["texto_muestra"] and "17900000" not in e["texto_muestra"]
    assert "RUC" not in vistos[0].columns and "RUC" not in e["texto_perfil"]
    assert list(e["muestra"].columns) == e["columnas"]


def test_muestra_20_filas(entorno):
    a, _ = autoddg_contado()
    e = construir_entradas(FAMILIA, ARCHIVO, a)
    assert len(e["muestra"]) == 20
    assert e["texto_muestra"].splitlines()[0] == "MARCA,AVALUO,FECHA_COMPRA"
    assert e["texto_muestra"] == muestra_como_entrada(e["muestra"])


def test_perfil_y_notas_de_autoddg(entorno):
    a, _ = autoddg_contado()
    e = construir_entradas(FAMILIA, ARCHIVO, a)
    assert "Rows: 24 (all rows profiled)" in e["texto_perfil"]
    assert "Temporal coverage" in e["notas"]
    assert e["muestreo"] is False


def test_cache_reutiliza(entorno):
    a, vistos = autoddg_contado()
    e1 = construir_entradas(FAMILIA, ARCHIVO, a)
    e2 = construir_entradas(FAMILIA, ARCHIVO, a)
    assert len(vistos) == 1
    assert e1["texto_perfil"] == e2["texto_perfil"] and e1["notas"] == e2["notas"]
    assert ruta_cache_perfil(FAMILIA, ARCHIVO).exists()


def test_cache_perfil_invalida_si_cambian_columnas(entorno):
    a, vistos = autoddg_contado()
    construir_entradas(FAMILIA, ARCHIVO, a)
    clave1 = json.loads(ruta_cache_perfil(FAMILIA, ARCHIVO).read_text(encoding="utf-8"))["clave_cache"]
    ruta = entorno / "data/profiles" / FAMILIA / f"{ARCHIVO}.json"
    perfil = json.loads(ruta.read_text(encoding="utf-8"))
    perfil["columnas"] = [c for c in perfil["columnas"] if c["clave"] != "FECHA_COMPRA"]
    ruta.write_text(json.dumps(perfil), encoding="utf-8")
    e = construir_entradas(FAMILIA, ARCHIVO, a)
    assert e["columnas"] == ["MARCA", "AVALUO"]
    assert len(vistos) == 2  # no reutilizó la caché de otro conjunto de columnas
    assert json.loads(ruta_cache_perfil(FAMILIA, ARCHIVO).read_text(encoding="utf-8"))["clave_cache"] != clave1
    assert "FECHA_COMPRA" not in e["texto_perfil"]


def test_muestreo_marcado():
    grande = pd.DataFrame({"x": ["a" * 3_000_000, "b" * 3_000_000]})
    assert detectar_muestreo(grande) is True
    assert detectar_muestreo(pd.DataFrame({"x": ["a", "b"]})) is False
    assert detectar_muestreo(pd.DataFrame({"x": ["a" * 6_000_000]})) is False  # una sola fila: AutoDDG no muestrea


def test_muestreo_incoherente_con_autoddg_aborta(entorno):
    falso = SimpleNamespace(profile_dataframe=lambda df: ("Rows: 24 (profiled a random sample of 3). Columns: 3.", ""))
    with pytest.raises(RuntimeError, match="muestreo"):
        construir_entradas(FAMILIA, ARCHIVO, falso)
