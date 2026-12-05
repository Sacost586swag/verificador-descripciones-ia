from pathlib import Path

import pytest
import yaml

from ia5.config import ESTADOS_UNIDAD, ErrorConfig, cargar_units, unidad_confirmada

FIXTURE = Path(__file__).parent / "fixtures" / "FIXTURE_units.yaml"


def _escribir(tmp_path, **cambios):
    unidad = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))["unidades"][0]
    unidad.update(cambios)
    ruta = tmp_path / "units.yaml"
    ruta.write_text(yaml.safe_dump({"unidades": [unidad]}), encoding="utf-8")
    return ruta


def test_units_confirmada():
    assert ESTADOS_UNIDAD == ("confirmada", "no_documentada", "POR VERIFICAR")
    u = cargar_units(FIXTURE)
    assert unidad_confirmada(u, "vehiculos_nuevos", "AVALUO") == {"unidad": "USD", "factor": 1.0}
    assert unidad_confirmada(u, "vehiculos_nuevos", "CILINDRAJE") is None
    assert unidad_confirmada(u, "vehiculos_nuevos", "OTRA") is None


def test_units_estado_invalido(tmp_path):
    with pytest.raises(ErrorConfig, match=r"unidades\[0\]\.estado"):
        cargar_units(_escribir(tmp_path, estado="supuesta"))


def test_units_confirmada_sin_fuente(tmp_path):
    ruta = _escribir(tmp_path, fuente={"archivo": "d.xlsx", "hoja": "H", "referencia": ""})
    with pytest.raises(ErrorConfig, match=r"unidades\[0\]\.fuente\.referencia"):
        cargar_units(ruta)


def test_units_duplicada_y_factor(tmp_path):
    ruta = _escribir(tmp_path, factor="x")
    with pytest.raises(ErrorConfig, match=r"unidades\[0\]\.factor"):
        cargar_units(ruta)
    datos = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    datos["unidades"][1] = dict(datos["unidades"][0])
    ruta.write_text(yaml.safe_dump(datos), encoding="utf-8")
    with pytest.raises(ErrorConfig, match=r"unidades\[1\]"):
        cargar_units(ruta)


@pytest.mark.parametrize("factor", [0, -1, float("nan"), float("inf")])
def test_units_factor_finito_positivo(tmp_path, factor):
    ruta = tmp_path / "units.yaml"
    ruta.write_text(yaml.safe_dump({"unidades": [dict(_unidad(), factor=factor)]}), encoding="utf-8")
    with pytest.raises(ErrorConfig, match=r"unidades\[0\]\.factor"):
        cargar_units(ruta)


def _unidad():
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))["unidades"][0]


def test_units_columna_canonica(tmp_path):
    ruta = _escribir(tmp_path, columna="Avalúo (USD)")
    u = cargar_units(ruta)
    assert ("vehiculos_nuevos", "AVALUO_USD") in u
    assert unidad_confirmada(u, "vehiculos_nuevos", "AVALUO USD") is not None
    assert unidad_confirmada(u, "vehiculos_nuevos", "AVALÚO (usd)") is not None
