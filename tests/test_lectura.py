import pandas as pd
import pytest

from ia5.normalizacion import ErrorLectura, clave_canonica, leer_csv


def test_clave_canonica():
    assert clave_canonica("AVALÚO") == clave_canonica("AVALUO") == "AVALUO"
    assert clave_canonica("FECHA COMPRA (DD/MM/AAAA)") == "FECHA_COMPRA_DD_MM_AAAA"
    assert clave_canonica("AÑO MODELO") == "ANO_MODELO"
    assert clave_canonica("Razón social") == "RAZON_SOCIAL"
    assert clave_canonica("  a -- b  ") == "A_B"


def test_leer_latin1_y_utf8(tmp_path):
    texto = "PAÍS;AVALÚO\nJAPÓN;1\nCHINA;\n"
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_bytes(texto.encode("latin-1"))
    b.write_bytes(texto.encode("utf-8"))
    df_a, df_b = leer_csv(a, "latin-1", ";"), leer_csv(b, "utf-8", ";")
    pd.testing.assert_frame_equal(df_a, df_b)
    assert list(df_a.columns) == ["PAÍS", "AVALÚO"]
    assert df_a.loc[0, "AVALÚO"] == "1" and isinstance(df_a.loc[0, "PAÍS"], str)
    assert pd.isna(df_a.loc[1, "AVALÚO"])


def test_leer_csv_utf8_con_bom(tmp_path):
    ruta = tmp_path / "bom.csv"
    ruta.write_bytes("CATEGORÍA;X\nA;1\n".encode("utf-8-sig"))
    df = leer_csv(ruta, "utf-8", ";")
    assert df.columns[0] == "CATEGORÍA"
    assert clave_canonica(df.columns[0]) == "CATEGORIA"


def test_signo_de_interrogacion_literal_no_aborta(tmp_path):
    ruta = tmp_path / "sri2025.csv"
    ruta.write_bytes("TIPO;X\nIMPORTACI?N;1\n".encode("latin-1"))
    assert leer_csv(ruta, "latin-1", ";").loc[0, "TIPO"] == "IMPORTACI?N"


def test_fffd_aborta(tmp_path):
    ruta = tmp_path / "mal.csv"
    ruta.write_bytes("A;B\nJAP\ufffdN;1\n".encode("utf-8"))
    with pytest.raises(ErrorLectura) as e:
        leer_csv(ruta, "utf-8", ";")
    assert str(ruta) in str(e.value) and "utf-8" in str(e.value)


def test_decodificacion_imposible_aborta(tmp_path):
    ruta = tmp_path / "latin.csv"
    ruta.write_bytes("PAÍS;X\nJAPÓN;1\n".encode("latin-1"))
    with pytest.raises(ErrorLectura) as e:
        leer_csv(ruta, "utf-8", ";")
    assert str(ruta) in str(e.value) and "utf-8" in str(e.value)


def test_cabecera_duplicada_en_csv(tmp_path):
    # pandas renombraría PAIS;PAIS a PAIS.1 sin avisar.
    ruta = tmp_path / "d.csv"
    ruta.write_bytes("PAIS;PAIS;X\nA;B;1\n".encode("utf-8"))
    with pytest.raises(ErrorLectura, match="duplicada"):
        leer_csv(ruta, "utf-8", ";")
