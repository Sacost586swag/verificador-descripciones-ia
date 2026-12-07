import pytest

from ia5.afirmaciones import extraer_afirmaciones, plegar


def de_tipo(texto, cfg, tipo):
    afs = extraer_afirmaciones(texto, cfg)
    for a in afs:
        assert texto[a["inicio"]:a["fin"]] == a["texto"]
    return [a for a in afs if a["tipo"] == tipo]


def un_numero(texto, cfg):
    nums = de_tipo(texto, cfg, "numero")
    assert len(nums) == 1
    return nums[0]


def test_numero_miles_y_decimal(cfg_reglas):
    a = un_numero("El máximo es 1.234,5 dólares.", cfg_reglas)
    assert a["valores"] == [1234.5] and (a["inicio"], a["fin"]) == (13, 20)
    assert a["decimales_citados"] == 1 and a["palabra_clave"] == "maximo"


def test_numero_miles_con_espacio(cfg_reglas):
    a = un_numero("Hay 1 234 filas.", cfg_reglas)
    assert a["valores"] == [1234.0] and a["texto"] == "1 234"


@pytest.mark.parametrize("espacio", ["\u00a0", "\u202f"])
def test_numero_espacio_no_separable(cfg_reglas, espacio):
    a = un_numero(f"Hay 1{espacio}234 filas.", cfg_reglas)
    assert a["valores"] == [1234.0]


def test_numero_porcentaje(cfg_reglas):
    a = un_numero("El 31,6 % son nulos.", cfg_reglas)
    assert a["valores"] == [31.6] and a["es_porcentaje"] is True
    assert a["texto"] == "31,6 %" and a["palabra_clave"] == "nulos"


def test_numero_millones(cfg_reglas):
    a = un_numero("Suma 2,5 millones.", cfg_reglas)
    assert a["valores"] == [2500000.0] and a["escala"] == 1000000
    assert a["decimales_citados"] == 1 and a["texto"] == "2,5 millones"


def test_numero_mil(cfg_reglas):
    a = un_numero("Llega a 85 mil.", cfg_reglas)
    assert a["valores"] == [85000.0] and a["escala"] == 1000 and a["decimales_citados"] == 0


def test_numero_ambiguo_punto(cfg_reglas):
    assert set(un_numero("1.234", cfg_reglas)["valores"]) == {1234.0, 1.234}


def test_numero_ambiguo_coma(cfg_reglas):
    assert set(un_numero("1,234", cfg_reglas)["valores"]) == {1.234, 1234.0}


def test_numero_decimal_corto_no_ambiguo(cfg_reglas):
    assert un_numero("31.6", cfg_reglas)["valores"] == [31.6]


def test_numero_varios_grupos_y_ceros(cfg_reglas):
    assert un_numero("Hay 1.234.567 filas.", cfg_reglas)["valores"] == [1234567.0]
    assert un_numero("Vale 0,500.", cfg_reglas)["valores"] == [0.5]
    assert un_numero("Hay 1,234.5 filas.", cfg_reglas)["valores"] == [1234.5]


def test_ventana_no_cruza_oracion(cfg_reglas):
    nums = de_tipo("El mínimo es 4.500. Además, 31,6 % del total.", cfg_reglas, "numero")
    assert [(a["texto"], a["palabra_clave"]) for a in nums] == [("4.500", "minimo"), ("31,6 %", None)]


def test_plegar():
    assert plegar("  Eléctrico  HÍBRIDO ") == "electrico hibrido"
    assert plegar("MUÑOZ") == "muñoz"
    assert plegar("MUÑOZ", plegar_enie=True) == "munoz"


def fechas(texto, cfg):
    return [(a["valor_iso"], a["granularidad"], a["rol"]) for a in de_tipo(texto, cfg, "fecha")]


def test_fecha_periodo_anios(cfg_reglas):
    texto = "Datos de 2017 a 2025."
    assert fechas(texto, cfg_reglas) == [("2017", "anio", "inicio_periodo"), ("2025", "anio", "fin_periodo")]
    assert de_tipo(texto, cfg_reglas, "numero") == []


def test_fecha_desde_hasta(cfg_reglas):
    assert fechas("desde enero de 2024 hasta noviembre de 2024", cfg_reglas) == [
        ("2024-01", "mes", "inicio_periodo"), ("2024-11", "mes", "fin_periodo")]


def test_fecha_mes_anio_suelta(cfg_reglas):
    [a] = de_tipo("en enero de 2023", cfg_reglas, "fecha")
    assert (a["valor_iso"], a["rol"], a["texto"]) == ("2023-01", "suelta", "enero de 2023")


def test_fecha_dia_con_mes_en_letras(cfg_reglas):
    assert fechas("entre el 3 de enero de 2024 y el 28 de diciembre de 2024", cfg_reglas) == [
        ("2024-01-03", "dia", "inicio_periodo"), ("2024-12-28", "dia", "fin_periodo")]


def test_fecha_iso(cfg_reglas):
    assert fechas("hasta 2024-12-28", cfg_reglas) == [("2024-12-28", "dia", "fin_periodo")]


def test_fecha_dd_mm_aaaa(cfg_reglas):
    assert fechas("el 03/04/2025", cfg_reglas) == [("2025-04-03", "dia", "suelta")]


def test_fecha_posiciones(cfg_reglas):
    a, b = de_tipo("Datos de 2017 a 2025.", cfg_reglas, "fecha")
    assert (a["inicio"], b["inicio"]) == (9, 16)


def test_cantidad_con_miles_no_es_fecha(cfg_reglas):
    texto = "tiene 2.025 filas"
    assert de_tipo(texto, cfg_reglas, "fecha") == []
    [n] = de_tipo(texto, cfg_reglas, "numero")
    assert 2025.0 in n["valores"] and n["palabra_clave"] == "conteo"


def test_fecha_rango_con_guion(cfg_reglas):
    assert fechas("Datos 2017-2025.", cfg_reglas) == [("2017", "anio", "inicio_periodo"), ("2025", "anio", "fin_periodo")]
    assert fechas("Mes 2024-12.", cfg_reglas) == []


def formas(texto, cfg):
    return [a["forma_normalizada"] for a in de_tipo(texto, cfg, "valor_citado")]


def test_valor_comillas(cfg_reglas):
    texto = "Incluye «HÍBRIDO», “DIESEL”, \"GASOLINA\" y 'ELECTRICO'."
    vals = de_tipo(texto, cfg_reglas, "valor_citado")
    assert [v["forma_normalizada"] for v in vals] == ["hibrido", "diesel", "gasolina", "electrico"]
    assert [v["texto"] for v in vals] == ["HÍBRIDO", "DIESEL", "GASOLINA", "ELECTRICO"]


@pytest.mark.parametrize("clave", ["como", "por ejemplo", "tales como", "incluye", "valores"])
def test_valor_enumeraciones(cfg_reglas, clave):
    assert formas(f"Toma {clave} GASOLINA, DIESEL y GAS NATURAL.", cfg_reglas) == ["gasolina", "diesel", "gas natural"]


def test_valor_sin_enumeracion(cfg_reglas):
    assert formas("Tiene valores nulos.", cfg_reglas) == []
    assert formas("como se observa en la tabla", cfg_reglas) == []


def test_unidad_miles_de_dolares(cfg_reglas):
    [u] = de_tipo("Precio en miles de dólares.", cfg_reglas, "unidad")
    assert (u["unidad_canonica"], u["factor"], u["texto"]) == ("USD", 1000, "miles de dólares")


def test_unidad_dolares(cfg_reglas):
    [u] = de_tipo("en dólares", cfg_reglas, "unidad")
    assert u["factor"] == 1


def test_tipo_declarado(cfg_reglas):
    assert {a["tipo_declarado"] for a in de_tipo("Variable numérica continua", cfg_reglas, "tipo")} == {"numerico"}
    [t] = de_tipo("Código de zona", cfg_reglas, "tipo")
    assert t["tipo_declarado"] == "codigo" and t["texto"] == "Código"
    assert de_tipo("Columna FECHA_REGISTRO con texto libre", cfg_reglas, "tipo")[0]["texto"] == "texto libre"
