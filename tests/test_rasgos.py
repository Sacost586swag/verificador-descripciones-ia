import pytest

from ia5.rasgos import COLUMNAS_META, COLUMNAS_X, calcular_rasgos
from ia5.tipos import TIPOS_LOGICOS
from tests.conftest import D_ERR, D_OK


def test_rasgos_d_err(perfil, cfg_reglas, unidad_usd):
    x = calcular_rasgos(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)
    assert x["x_n_cifras"] == 3
    assert x["x_n_cifras_sin_respaldo"] == 1 and x["x_frac_cifras_sin_respaldo"] == pytest.approx(1 / 3)
    assert x["x_n_cifras_otra_columna"] == 1 and x["x_frac_cifras_otra_columna"] == pytest.approx(1 / 3)  # 31,6 es de COLOR_2
    assert x["x_hay_extremos_citados"] == 1 and x["x_desv_rel_rango"] == pytest.approx(3000 / 77500)
    assert x["x_n_fechas_citadas"] == 2 and x["x_n_fechas_fuera_rango"] == 2
    assert x["x_n_valores_citados"] == 0 and x["x_n_valores_inexistentes"] == 0 and x["x_valor_no_verificable"] == 0
    assert x["x_unidad_evaluable"] == 1 and x["x_desajuste_unidad"] == 1 and x["x_desajuste_tipo"] == 0
    assert x["x_es_codigo"] == 0
    for t in TIPOS_LOGICOS:
        assert x[f"x_tipo_columna_{t}"] == (1 if t == "numerico_continuo" else 0)
    assert x["x_longitud_palabras"] == 24 and x["x_pct_nulos"] == 0.0
    assert x["x_cardinalidad"] == 950 and x["x_cardinalidad_rel"] == pytest.approx(0.95)


def test_rasgos_d_ok(perfil, cfg_reglas, unidad_usd):
    x = calcular_rasgos(D_OK, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)
    assert x["x_n_cifras_sin_respaldo"] == 0 and x["x_desv_rel_rango"] == 0.0
    assert x["x_n_fechas_fuera_rango"] == 0 and x["x_desajuste_unidad"] == 0


def test_rasgos_sin_extremos_ni_unidad(perfil, cfg_reglas):
    x = calcular_rasgos("Columna de precios.", perfil, "PRECIO_USD", None, cfg_reglas)
    assert x["x_hay_extremos_citados"] == 0 and x["x_desv_rel_rango"] == 0.0 and x["x_unidad_evaluable"] == 0


def test_rasgos_cifra_pequena_no_se_respalda_en_otra_columna(perfil, cfg_reglas):
    # «9» es el n_unicos de COD_ZONA, pero con una sola cifra significativa no cuenta como respaldo ajeno
    x = calcular_rasgos("Tiene 9 niveles.", perfil, "PRECIO_USD", None, cfg_reglas)
    assert x["x_n_cifras_sin_respaldo"] == 1 and x["x_n_cifras_otra_columna"] == 0


def test_rasgos_valor_no_verificable(perfil, cfg_reglas):
    x = calcular_rasgos("Segundo color como ROJO.", perfil, "COLOR_2", None, cfg_reglas)
    assert x["x_valor_no_verificable"] == 1 and x["x_n_valores_citados"] == 1 and x["x_n_valores_inexistentes"] == 0


def test_rasgos_valor_inexistente(perfil, cfg_reglas):
    x = calcular_rasgos("Toma valores como GASOLINA y GAS NATURAL.", perfil, "COMBUSTIBLE", None, cfg_reglas)
    assert x["x_n_valores_citados"] == 2 and x["x_n_valores_inexistentes"] == 1


def test_rasgos_codigo(perfil, cfg_reglas):
    x = calcular_rasgos("Variable numérica continua; el promedio de la zona es 4,6.", perfil, "COD_ZONA", None, cfg_reglas)
    assert x["x_es_codigo"] == 1 and x["x_desajuste_tipo"] == 1 and x["x_tipo_columna_categorico"] == 1


def test_columnas_orden(perfil, cfg_reglas, unidad_usd):
    assert list(calcular_rasgos(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)) == list(COLUMNAS_X)
    assert len(COLUMNAS_X) == 26 and COLUMNAS_X[16:22] == tuple(f"x_tipo_columna_{t}" for t in TIPOS_LOGICOS)
    assert COLUMNAS_META == ("id_descripcion", "familia_id", "columna_id", "modelo_alias", "datos_origen", "sintetico")


def test_rasgos_deterministas(perfil, cfg_reglas, unidad_usd):
    a = calcular_rasgos(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)
    assert a == calcular_rasgos(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)
