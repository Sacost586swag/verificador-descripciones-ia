import copy

from ia5.catalogo import TIPOS_ERROR
from ia5.reglas import coincide, evaluar_reglas
from tests.conftest import D_ERR, D_OK


def regla(tipo, texto, perfil, cfg, columna="PRECIO_USD", unidad=None, **kw):
    res = evaluar_reglas(texto, perfil, columna, unidad, cfg, **kw)
    return next(r for r in res if r["tipo"] == tipo)


def test_cinco_resultados_en_orden(perfil, cfg_reglas, unidad_usd):
    res = evaluar_reglas(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)
    assert [r["tipo"] for r in res] == list(TIPOS_ERROR)
    assert all(set(r) == {"tipo", "regla_id", "activada", "evaluable", "fragmentos", "valor_citado", "valor_esperado",
                          "explicacion"} for r in res)


def test_coincide():
    assert coincide([85000.0], 84960, 0, 1000, 0.01)
    assert not coincide([85000.0], 82000, 0, 1000, 0.01)
    assert coincide([82000.0, 82.0], 82000, 0, 1, 0.0)


def test_cifras_activada_85_mil(perfil, cfg_reglas, unidad_usd):
    r = regla("CIFRAS", D_ERR, perfil, cfg_reglas, unidad=unidad_usd)
    assert r["activada"] is True and r["evaluable"] is True and r["regla_id"] == "CIFRAS.max"
    [f] = r["fragmentos"]
    assert f["texto"] == "85 mil" and D_ERR[f["inicio"]:f["fin"]] == "85 mil"
    assert r["valor_esperado"] == "82000" and r["valor_citado"] == "85 mil"


def test_cifras_85_mil_redondeo_correcto(perfil, cfg_reglas):
    p = copy.deepcopy(perfil)
    p["columnas"][1]["numerico"]["max"] = 84960
    assert regla("CIFRAS", D_ERR, p, cfg_reglas)["activada"] is False


def test_cifras_no_activada(perfil, cfg_reglas):
    r = regla("CIFRAS", D_OK, perfil, cfg_reglas)
    assert r["activada"] is False and r["evaluable"] is True and r["fragmentos"] == []


def test_cifras_ambiguo_coincide(perfil, cfg_reglas):
    assert regla("CIFRAS", "El máximo es 82.000", perfil, cfg_reglas)["activada"] is False


def test_cifras_nulos_porcentaje(perfil, cfg_reglas):
    assert regla("CIFRAS", "El 31,6 % son nulos.", perfil, cfg_reglas, "COLOR_2")["activada"] is False
    r = regla("CIFRAS", "Solo el 5 % son nulos.", perfil, cfg_reglas, "COLOR_2")
    assert r["activada"] is True and r["regla_id"] == "CIFRAS.nulos" and r["valor_esperado"] == "31.6"


def test_cifras_conteo_y_nulos_absolutos(perfil, cfg_reglas):
    assert regla("CIFRAS", "Tiene 1.000 registros.", perfil, cfg_reglas)["activada"] is False
    assert regla("CIFRAS", "Tiene 950 valores distintos.", perfil, cfg_reglas)["activada"] is False
    assert regla("CIFRAS", "Tiene 500 registros.", perfil, cfg_reglas)["regla_id"] == "CIFRAS.conteo"
    assert regla("CIFRAS", "Hay 316 nulos.", perfil, cfg_reglas, "COLOR_2")["activada"] is False


def test_cifras_no_evaluable(perfil, cfg_reglas):
    r = regla("CIFRAS", "El máximo es 50.", perfil, cfg_reglas, "COMBUSTIBLE")
    assert r["evaluable"] is False and r["activada"] is False


def test_cifras_promedio_de_codigo_no_es_cifra(perfil, cfg_reglas):
    assert regla("CIFRAS", "el promedio de la zona es 4,6", perfil, cfg_reglas, "COD_ZONA")["activada"] is False


def test_rango_activada_inicio(perfil, cfg_reglas):
    r = regla("RANGO_FECHAS", D_ERR, perfil, cfg_reglas)
    assert r["activada"] is True and r["regla_id"] == "RANGO.fuera"
    assert [f["texto"] for f in r["fragmentos"]] == ["2017", "2025"]
    assert all(D_ERR[f["inicio"]:f["fin"]] == f["texto"] for f in r["fragmentos"])


def test_rango_no_activada(perfil, cfg_reglas):
    r = regla("RANGO_FECHAS", D_OK, perfil, cfg_reglas)
    assert r["activada"] is False and r["evaluable"] is True


def test_rango_extremo_distinto(perfil, cfg_reglas):
    r = regla("RANGO_FECHAS", "desde enero de 2024 hasta noviembre de 2024", perfil, cfg_reglas)
    assert r["activada"] is True and r["regla_id"] == "RANGO.extremo"
    assert [f["texto"] for f in r["fragmentos"]] == ["noviembre de 2024"] and r["valor_esperado"] == "2024-12"


def test_rango_extremo_correcto_no_activa(perfil, cfg_reglas):
    assert regla("RANGO_FECHAS", "desde enero de 2024 hasta diciembre de 2024", perfil, cfg_reglas)["activada"] is False
    assert regla("RANGO_FECHAS", "entre el 3 de enero de 2024 y el 28 de diciembre de 2024", perfil, cfg_reglas)["activada"] is False


def test_rango_suelta_fuera(perfil, cfg_reglas):
    assert regla("RANGO_FECHAS", "durante 2023", perfil, cfg_reglas)["activada"] is True


def test_rango_no_evaluable(perfil, cfg_reglas):
    p = copy.deepcopy(perfil)
    p["columna_temporal_principal"] = None
    r = regla("RANGO_FECHAS", D_ERR, p, cfg_reglas)
    assert r["evaluable"] is False and r["activada"] is False


def test_unidades_activada_miles(perfil, cfg_reglas, unidad_usd):
    r = regla("UNIDADES", D_ERR, perfil, cfg_reglas, unidad=unidad_usd)
    assert r["activada"] is True and r["regla_id"] == "UNIDADES.escala"
    assert [f["texto"] for f in r["fragmentos"]] == ["miles de dólares"] and r["valor_esperado"] == "USD x1"


def test_unidades_no_activada(perfil, cfg_reglas, unidad_usd):
    r = regla("UNIDADES", D_OK, perfil, cfg_reglas, unidad=unidad_usd)
    assert r["activada"] is False and r["evaluable"] is True


def test_unidades_otra_moneda(perfil, cfg_reglas, unidad_usd):
    r = regla("UNIDADES", "Precio en euros.", perfil, cfg_reglas, unidad=unidad_usd)
    assert r["activada"] is True and r["regla_id"] == "UNIDADES.unidad"


def test_unidades_no_confirmada(perfil, cfg_reglas):
    r = regla("UNIDADES", D_ERR, perfil, cfg_reglas, unidad=None)
    assert r["evaluable"] is False and r["activada"] is False


def test_valor_activada(perfil, cfg_reglas):
    texto = "Toma valores como GASOLINA, DIESEL y GAS NATURAL."
    r = regla("VALOR_INEXISTENTE", texto, perfil, cfg_reglas, "COMBUSTIBLE")
    assert r["activada"] is True and r["regla_id"] == "VALOR.ausente"
    assert [f["texto"] for f in r["fragmentos"]] == ["GAS NATURAL"]
    assert all(texto[f["inicio"]:f["fin"]] == f["texto"] for f in r["fragmentos"])


def test_valor_tildes_no_activa(perfil, cfg_reglas):
    r = regla("VALOR_INEXISTENTE", "Valores como Eléctrico e Híbrido.", perfil, cfg_reglas, "COMBUSTIBLE")
    assert r["activada"] is False and r["evaluable"] is True


def test_valor_enie_perdida(perfil, cfg_reglas):
    p = copy.deepcopy(perfil)
    p["columnas"][2]["valores_unicos"] = [{"valor": "MUNOZ", "frecuencia": 5}]
    texto = "Toma valores como MUÑOZ."
    assert regla("VALOR_INEXISTENTE", texto, p, cfg_reglas, "COMBUSTIBLE", plegar_enie=True)["activada"] is False
    assert regla("VALOR_INEXISTENTE", texto, p, cfg_reglas, "COMBUSTIBLE", plegar_enie=False)["activada"] is True


def test_valor_no_evaluable(perfil, cfg_reglas):
    r = regla("VALOR_INEXISTENTE", "Toma valores como ROJO.", perfil, cfg_reglas, "COLOR_2")
    assert r["evaluable"] is False and r["activada"] is False


def test_valor_sin_citas_es_evaluable(perfil, cfg_reglas):
    assert regla("VALOR_INEXISTENTE", "Color secundario.", perfil, cfg_reglas, "COLOR_2")["evaluable"] is True


def test_valor_distancia_max(perfil, cfg_reglas):
    cfg = {**cfg_reglas, "distancia_max": 1}
    assert regla("VALOR_INEXISTENTE", "Valores como DIESELL.", perfil, cfg, "COMBUSTIBLE")["activada"] is False
    assert regla("VALOR_INEXISTENTE", "Valores como DIESELL.", perfil, cfg_reglas, "COMBUSTIBLE")["activada"] is True


def test_tipo_trampa4(perfil, cfg_reglas):
    texto = "Variable numérica continua; el promedio de la zona es 4,6."
    r = regla("TIPO_COLUMNA", texto, perfil, cfg_reglas, "COD_ZONA")
    assert r["activada"] is True and r["regla_id"] == "TIPO.declarado"
    assert "numérica" in [f["texto"] for f in r["fragmentos"]]


def test_tipo_media_de_codigo(perfil, cfg_reglas):
    r = regla("TIPO_COLUMNA", "El promedio es 4,6.", perfil, cfg_reglas, "COD_ZONA")
    assert r["activada"] is True and r["regla_id"] == "TIPO.media_codigo"
    assert regla("TIPO_COLUMNA", "El promedio es 4,6.", perfil, cfg_reglas, "PRECIO_USD")["activada"] is False


def test_tipo_codigo_compatible(perfil, cfg_reglas):
    r = regla("TIPO_COLUMNA", "Código de zona del 1 al 9", perfil, cfg_reglas, "COD_ZONA")
    assert r["activada"] is False and r["evaluable"] is True


def test_tipo_categorica_ok(perfil, cfg_reglas):
    assert regla("TIPO_COLUMNA", "Variable categórica.", perfil, cfg_reglas, "COMBUSTIBLE")["activada"] is False
    assert regla("TIPO_COLUMNA", "Variable numérica.", perfil, cfg_reglas, "PRECIO_USD")["activada"] is False


def test_tipo_fecha_en_categoria(perfil, cfg_reglas):
    assert regla("TIPO_COLUMNA", "Es una fecha.", perfil, cfg_reglas, "COMBUSTIBLE")["activada"] is True


def test_tipo_categorico_con_numerico_discreto(perfil, cfg_reglas):
    p = copy.deepcopy(perfil)
    p["columnas"][2].update(tipo_logico="numerico_discreto", n_unicos=5)
    assert regla("TIPO_COLUMNA", "Variable categórica.", p, cfg_reglas, "COMBUSTIBLE")["activada"] is False
    p["columnas"][2]["n_unicos"] = 500
    assert regla("TIPO_COLUMNA", "Variable categórica.", p, cfg_reglas, "COMBUSTIBLE")["activada"] is True


def test_tipo_no_evaluable(perfil, cfg_reglas):
    p = copy.deepcopy(perfil)
    p["columnas"][3]["es_codigo"] = None
    r = regla("TIPO_COLUMNA", "Variable numérica.", p, cfg_reglas, "COD_ZONA")
    assert r["evaluable"] is False and r["activada"] is False
