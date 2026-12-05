import pytest

from ia5.normalizacion import ErrorAlias, aplicar_alias


def test_alias():
    assert aplicar_alias(["PAÍS", "AVALÚO"], {"PAÍS": "PAIS"}) == (
        ["PAIS", "AVALUO"],
        {"PAIS": "PAÍS", "AVALUO": "AVALÚO"},
    )


def test_alias_colision():
    with pytest.raises(ErrorAlias, match="PAIS"):
        aplicar_alias(["PAÍS", "PAIS"], {})


def test_alias_a_valor_ya_canonico_colisiona():
    with pytest.raises(ErrorAlias):
        aplicar_alias(["PAÍS", "NACION"], {"NACION": "PAIS"})


def test_alias_clave_vacia():
    with pytest.raises(ErrorAlias, match="vacía"):
        aplicar_alias(["PAIS", "(#)"], {})


def test_alias_cabecera_duplicada():
    with pytest.raises(ErrorAlias, match="duplicada"):
        aplicar_alias(["PAIS", "PAIS"], {})
