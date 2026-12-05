import pytest

from ia5.azar import SEMILLA, rng
from ia5.config import ErrorConfig, cargar_yaml


def test_semilla():
    assert SEMILLA == 42
    assert (rng().integers(0, 10**9, 5) == rng().integers(0, 10**9, 5)).all()


def test_cargar_yaml_inexistente(tmp_path):
    ruta = tmp_path / "no_existe.yaml"
    with pytest.raises(ErrorConfig) as e:
        cargar_yaml(ruta)
    assert str(ruta) in str(e.value)


def test_cargar_yaml_ok_e_invalido(tmp_path):
    ruta = tmp_path / "a.yaml"
    ruta.write_text("k: 1\n", encoding="utf-8")
    assert cargar_yaml(ruta) == {"k": 1}
    ruta.write_text("- 1\n", encoding="utf-8")
    with pytest.raises(ErrorConfig, match="a.yaml"):
        cargar_yaml(ruta)
    ruta.write_text("k: [\n", encoding="utf-8")
    with pytest.raises(ErrorConfig, match="a.yaml"):
        cargar_yaml(ruta)


def test_cargar_yaml_no_utf8(tmp_path):
    ruta = tmp_path / "l.yaml"
    ruta.write_bytes("k: caf\xe9\n".encode("latin-1"))
    with pytest.raises(ErrorConfig, match="l.yaml"):
        cargar_yaml(ruta)
