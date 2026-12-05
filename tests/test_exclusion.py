import pandas as pd
import pytest

from ia5.exclusion import (
    PATRONES_NOMBRE_DEFECTO,
    ErrorIdentificador,
    columnas_a_excluir,
    comprobar_contenido,
    texto_tiene_dato_personal,
)


def _df(*nombres):
    return pd.DataFrame({n: ["a", "b"] for n in nombres})


def _motivos(df, familia=None, patrones=PATRONES_NOMBRE_DEFECTO):
    return {d["nombre_original"]: d["motivo"] for d in columnas_a_excluir(df, familia or {}, patrones)}


def test_por_lista():
    res = columnas_a_excluir(_df("IDENT", "PRECIO"), {"columnas_excluidas": ["IDENT"]}, PATRONES_NOMBRE_DEFECTO)
    assert res == [{"nombre_original": "IDENT", "motivo": "lista"}]


def test_por_lista_ambas_grafias():
    # F5: la lista puede venir canónica u original; la columna del df también.
    familia = {"columnas_excluidas": ["PROPIETARIO_LEGAL"]}
    assert _motivos(_df("Propietario Legal", "PRECIO"), familia) == {"Propietario Legal": "lista"}
    familia = {"columnas_excluidas": ["Propietario Legal"]}
    assert _motivos(_df("PROPIETARIO_LEGAL"), familia) == {"PROPIETARIO_LEGAL": "lista"}


def test_por_patron():
    df = _df("RUC", "Cédula", "Razón social", "NOMBRE", "PRECIO")
    assert _motivos(df) == {n: "patron_nombre" for n in ("RUC", "Cédula", "Razón social", "NOMBRE")}


def test_patron_por_token():
    df = _df("CONSTRUCCION", "ESTRUCTURA", "NOMBRES_PROPIETARIO", "APELLIDO", "NUM_IDENTIFICACION")
    assert set(_motivos(df)) == {"NOMBRES_PROPIETARIO", "APELLIDO", "NUM_IDENTIFICACION"}


@pytest.mark.parametrize("patron", ["ruc", "Ruc"])
def test_patron_config_por_token(patron):
    df = _df("CONSTRUCCION", "ESTRUCTURA", "RUC", "NUM_RUC", "PRECIO")
    assert set(_motivos(df, patrones=[patron])) == {"RUC", "NUM_RUC"}


def test_defecto_plurales():
    assert set(_motivos(_df("NOMBRES", "APELLIDOS", "CEDULAS", "IDENTIFICACIONES", "MARCA"))) == {
        "NOMBRES", "APELLIDOS", "CEDULAS", "IDENTIFICACIONES"
    }


def test_patron_de_configuracion():
    assert _motivos(_df("PLACA", "PRECIO"), patrones=PATRONES_NOMBRE_DEFECTO + ["placa"]) == {
        "PLACA": "patron_nombre"
    }


def test_permitida():
    familia = {"columnas_permitidas": [{"columna": "NOMBRE", "motivo": "nombre de marca, no de persona"}]}
    assert _motivos(_df("NOMBRE", "RUC"), familia) == {"RUC": "patron_nombre"}


def _serie_con(valor, n_malos, total=100):
    return [valor] * n_malos + ["12345678"] * (total - n_malos)


@pytest.mark.parametrize("valor", ["0912345678", "0912345678001", "a@b.ec"])
def test_contenido_10_y_13(valor):
    with pytest.raises(ErrorIdentificador) as e:
        comprobar_contenido(pd.DataFrame({"X": _serie_con(valor, 6)}), 0.05)
    assert e.value.columna == "X"


def test_contenido_ids_como_float():
    df = pd.DataFrame({"X": [1234567890.0] * 6 + [12345678.5] * 94})
    with pytest.raises(ErrorIdentificador):
        comprobar_contenido(df, 0.05)
    assert "1234567890" not in str(ErrorIdentificador("X"))
    comprobar_contenido(pd.DataFrame({"X": [12345678.5] * 100}), 0.05)


def test_contenido_columna_toda_nula():
    comprobar_contenido(pd.DataFrame({"X": [float("nan")] * 5, "Y": [1, 2, 3, 4, 5]}), 0.05)


def test_contenido_8_digitos_no_lanza():
    comprobar_contenido(pd.DataFrame({"X": ["12345678"] * 100}), 0.05)


def test_contenido_bajo_umbral_y_nulos():
    # 5 de 100 = 5 %: no supera. Los nulos no cuentan en el denominador.
    comprobar_contenido(pd.DataFrame({"X": _serie_con("0912345678", 5)}), 0.05)
    comprobar_contenido(pd.DataFrame({"X": [None] * 90 + _serie_con("0912345678", 5, 10)}), 0.5)
    with pytest.raises(ErrorIdentificador):
        comprobar_contenido(pd.DataFrame({"X": [None] * 90 + _serie_con("0912345678", 6, 10)}), 0.5)


def test_contenido_coincidencia_completa():
    # Un teléfono dentro de un texto o un número de 11 dígitos no es cédula ni RUC.
    comprobar_contenido(pd.DataFrame({"X": ["llamar 0912345678", "09123456789"] * 50}), 0.05)


def test_error_identificador_sin_valores():
    with pytest.raises(ErrorIdentificador) as e:
        comprobar_contenido(pd.DataFrame({"X": _serie_con("0912345678", 6)}), 0.05)
    assert "0912345678" not in str(e.value)
    assert e.value.columna == "X"


def test_texto_dato_personal():
    assert texto_tiene_dato_personal("llamar a 0912345678") is True
    assert texto_tiene_dato_personal("RUC 0912345678001.") is True
    assert texto_tiene_dato_personal("a@b.ec") is True
    assert texto_tiene_dato_personal("año 2023") is False
    assert texto_tiene_dato_personal("codigo 091234567890") is False
