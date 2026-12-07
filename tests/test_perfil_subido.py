import pytest

from ia5.perfil_subido import ErrorSubida, perfilar_csv, resumen_perfil

CSV = ("FECHA;PRECIO;COMBUSTIBLE;CEDULA;NOMBRE;CODIGO\n"
       "01/03/2023;1234,50;GASOLINA;0912345678;Ana;1234567890\n"
       "15/03/2023;2000,00;DIESEL;0912345679;Luis;1234567891\n"
       "20/04/2023;3500,25;GASOLINA;0912345680;Eva;1234567892\n"
       "02/05/2023;1000,00;ELECTRICO;0912345681;Raúl;1234567893\n").encode("utf-8")


def _col(p, clave):
    return next(c for c in p["columnas"] if c["clave"] == clave)


def test_fechas_decimales_y_exclusion_de_personales():
    p = perfilar_csv(CSV)
    claves = {c["clave"] for c in p["columnas"]}
    assert claves == {"FECHA", "PRECIO", "COMBUSTIBLE"}  # CEDULA y NOMBRE por nombre; CODIGO por contenido (10 dígitos)
    motivos = {e["nombre_original"]: e["motivo"] for e in p["excluidas"]}
    assert motivos == {"CEDULA": "patron_nombre", "NOMBRE": "patron_nombre", "CODIGO": "contenido"}
    f = _col(p, "FECHA")
    assert f["tipo_logico"] == "fecha" and f["fecha"]["min"] == "2023-03-01" and f["fecha"]["max"] == "2023-05-02"  # DD/MM, no MM/DD
    assert _col(p, "PRECIO")["numerico"]["max"] == 3500.25 and _col(p, "PRECIO")["numerico"]["min"] == 1000.0
    assert p["columna_temporal_principal"] == "FECHA" and p["n_filas"] == 4
    assert {v["valor"] for v in _col(p, "COMBUSTIBLE")["valores_unicos"]} == {"GASOLINA", "DIESEL", "ELECTRICO"}


def test_resumen_no_incluye_valores():
    r = resumen_perfil(perfilar_csv(CSV), "abc")
    texto = str(r)
    assert r["perfil_id"] == "abc" and "0912345678" not in texto and "Ana" not in texto
    assert all(set(c) == {"clave", "nombre_original", "tipo_logico", "es_codigo", "pct_nulos", "n_unicos"} for c in r["columnas"])


def test_formato_fecha_contradictorio_aborta():
    with pytest.raises(ErrorSubida, match="FECHA"):
        perfilar_csv(CSV, formato_fecha="MM/DD/AAAA")  # «15/03/2023» no puede ser mes 15


def test_latin1_y_separador_coma_con_decimal_punto():
    datos = "AÑO,VALOR\n2020,1.5\n2021,2.5\n2022,3.5\n".encode("latin-1")
    p = perfilar_csv(datos, separador_decimal=".")
    assert {c["clave"] for c in p["columnas"]} == {"ANO", "VALOR"} and _col(p, "ANO")["nombre_original"] == "AÑO"


def test_temporal_elegida_y_invalida():
    csv = "A;B\n01/01/2020;05/06/2021\n02/01/2020;06/06/2021\n".encode()
    assert perfilar_csv(csv, columna_temporal="B")["columna_temporal_principal"] == "B"
    with pytest.raises(ErrorSubida, match="columna_temporal"):
        perfilar_csv(csv, columna_temporal="NOEXISTE")


@pytest.mark.parametrize("datos,mensaje", [
    (b"A;A\n1;2\n", "repetidas"), (b"A;B\n", "filas"), (b"\xff\xfe\x00", "filas"),
    ("RUC;NOMBRE\n1;2\n".encode(), "datos personales")])
def test_archivos_invalidos(datos, mensaje):
    with pytest.raises(ErrorSubida, match=mensaje):
        perfilar_csv(datos)


def test_parametros_invalidos():
    with pytest.raises(ErrorSubida, match="formato_fecha"):
        perfilar_csv(CSV, formato_fecha="AAAA")
    with pytest.raises(ErrorSubida, match="separador_decimal"):
        perfilar_csv(CSV, separador_decimal=";")


def test_no_escribe_en_disco(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    perfilar_csv(CSV)
    assert list(tmp_path.iterdir()) == []
