import random

import pandas as pd

from ia5 import tipos
from ia5.azar import SEMILLA

UMBRALES = {"max_unicos_discreto": 20, "max_cardinalidad_rel_discreto": 0.05, "max_cardinalidad_rel_codigo": 0.05}
FAMILIA = {"umbrales_tipo": UMBRALES, "columnas_codigo": ["CANTON"], "tipos_forzados": {"X": "texto_libre"}}


def serie(valores):
    return pd.Series(valores, dtype="object")


def asignar(valores, clave, max_valores_unicos=50, familia=FAMILIA):
    return tipos.asignar_tipo(serie(valores), clave, familia, max_valores_unicos)


def test_columna_codigo_declarada_es_categorica_con_es_codigo():
    assert asignar(["21701"] * 5, "CANTON") == ("categorico", "config", True)


def test_tipo_forzado_gana_a_la_heuristica():
    assert asignar([str(i) for i in range(100)], "X") == ("texto_libre", "config", False)


def test_codigo_heuristico_con_enteros_y_baja_cardinalidad_relativa():
    valores = [str(i % 5) for i in range(100)]  # 5 / 100 = 0.05
    assert asignar(valores, "COD_ZONA") == ("categorico", "heuristica", True)


def test_nombre_de_codigo_sin_baja_cardinalidad_no_es_codigo():
    assert asignar([str(i) for i in range(100)], "COD_ZONA") == ("numerico_continuo", "heuristica", False)


def test_nombre_sin_token_de_codigo_no_es_codigo():
    valores = [str(i % 5) for i in range(100)]
    assert asignar(valores, "DESCODIFICADO") == ("numerico_discreto", "heuristica", False)


def test_fecha_iso():
    assert asignar(["2025-01-02", "2025-02-03", "2024-12-31"], "FECHA") == ("fecha", "heuristica", False)


def test_fecha_iso_invalida_no_es_fecha():
    assert asignar(["2025-01-02", "2025-02-31", "2024-12-31"], "FECHA")[0] == "categorico"


def test_booleano_con_dos_valores():
    assert asignar(["NATURAL", "JURIDICA"] * 10, "TIPO") == ("booleano", "heuristica", False)


def test_enteros_pocos_son_discretos():
    assert asignar([str(i) for i in range(1, 11)] * 3, "CLASE") == ("numerico_discreto", "heuristica", False)


def test_enteros_de_baja_cardinalidad_relativa_son_discretos():
    valores = [str(i % 25) for i in range(1000)]  # 25 > 20 pero 25 / 1000 = 0.025
    assert asignar(valores, "ANIO_MODELO") == ("numerico_discreto", "heuristica", False)


def test_mil_flotantes_distintos_son_continuos():
    azar = random.Random(SEMILLA)
    assert asignar([str(azar.random() * 1000) for _ in range(1000)], "AVALUO") == ("numerico_continuo", "heuristica", False)


def test_texto_con_pocos_valores_es_categorico_y_con_muchos_es_texto_libre():
    assert asignar([f"marca{i}" for i in range(30)], "MARCA", 50) == ("categorico", "heuristica", False)
    assert asignar([f"marca{i}" for i in range(60)], "MARCA", 50) == ("texto_libre", "heuristica", False)


def test_los_nulos_no_cuentan_para_el_tipo():
    assert asignar([None, "", "2025-01-02", "2025-01-03", None], "FECHA")[0] == "fecha"


def test_columna_totalmente_nula_es_texto_libre_por_heuristica():
    # Decision: sin valores no hay evidencia para ningun otro tipo; texto_libre es el tipo neutro y no inventa un rasgo.
    assert asignar([None] * 5, "VACIA") == ("texto_libre", "heuristica", False)
    assert asignar(["", " "], "VACIA") == ("texto_libre", "heuristica", False)


def test_familia_sin_declaraciones_usa_solo_heuristica():
    assert asignar(["21701"] * 100, "CANTON", familia={"umbrales_tipo": UMBRALES}) == ("categorico", "heuristica", True)


def test_claves_declaradas_con_tilde_o_minusculas_se_canonizan():
    familia = {**FAMILIA, "columnas_codigo": ["Cantón"], "tipos_forzados": {"Año de registro": "texto_libre"}}
    assert asignar(["21701"] * 5, "CANTON", familia=familia) == ("categorico", "config", True)
    assert asignar(["1", "2", "3"], "ANO_DE_REGISTRO", familia=familia) == ("texto_libre", "config", False)
