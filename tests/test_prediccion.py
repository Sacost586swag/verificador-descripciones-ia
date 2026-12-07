import json
from argparse import Namespace
from pathlib import Path

import numpy as np
import pytest

import ia5.prediccion as pred
from ia5.cli import main
from ia5.prediccion import (
    ErrorPrediccion, ModeloNoDisponible, perfil_del_corpus, unidad_desde_texto, verificar, verificar_en_corpus,
)
from ia5.rasgos import COLUMNAS_X
from tests.conftest import D_ERR, D_OK


class PipeFalso:
    classes_ = [0, 1]

    def predict_proba(self, X):
        assert list(X.columns) == list(COLUMNAS_X)  # el orden de features es el registrado
        return np.tile([0.2, 0.8], (len(X), 1))


def test_reglas_etiqueta_y_fragmentos(perfil, cfg_reglas, unidad_usd):
    r = verificar(perfil, "PRECIO_USD", D_ERR, "reglas", unidad_usd, cfg_reglas=cfg_reglas)
    assert r["etiqueta"] == "con_error" and r["probabilidad"] is None and r["umbral"] is None and r["verificador"] == "reglas"
    activas = [x for x in r["reglas"] if x["activada"]]
    assert activas and all(D_ERR[f["inicio"]:f["fin"]] == f["texto"] for x in activas for f in x["fragmentos"])
    assert set(r["features"]) == set(COLUMNAS_X) and all(isinstance(v, float) for v in r["features"].values())
    ok = verificar(perfil, "PRECIO_USD", D_OK, "reglas", unidad_usd, cfg_reglas=cfg_reglas)
    assert ok["etiqueta"] == "sin_error" and not any(x["activada"] for x in ok["reglas"])


def test_no_evaluables_generan_advertencias(perfil, cfg_reglas):
    r = verificar(perfil, "PRECIO_USD", D_OK, "reglas", None, cfg_reglas=cfg_reglas)  # sin unidad confirmada
    assert any(a.startswith("UNIDADES no se evaluó") for a in r["advertencias"])


def test_columna_por_nombre_original_y_desconocida(perfil, cfg_reglas):
    assert verificar(perfil, "precio usd", D_OK, "reglas", cfg_reglas=cfg_reglas)["etiqueta"] in ("sin_error", "con_error")
    with pytest.raises(ErrorPrediccion) as e:
        verificar(perfil, "NO_EXISTE", D_OK, "reglas", cfg_reglas=cfg_reglas)
    assert e.value.estado == 404


@pytest.mark.parametrize("texto,verificador", [("", "reglas"), ("   ", "reglas"), ("x" * 5001, "reglas"), ("ok", "gpt")])
def test_entradas_invalidas(perfil, cfg_reglas, texto, verificador):
    with pytest.raises(ErrorPrediccion):
        verificar(perfil, "PRECIO_USD", texto, verificador, cfg_reglas=cfg_reglas)


def test_modelo_usa_umbral_y_probabilidad(perfil, cfg_reglas, monkeypatch):
    monkeypatch.setattr(pred, "_modelo", lambda v, d: ("random_forest", PipeFalso(), {"umbral": 0.5, "datos_origen": "fixture"}))
    r = verificar(perfil, "PRECIO_USD", D_ERR, "mejor", cfg_reglas=cfg_reglas)
    assert r["etiqueta"] == "con_error" and r["probabilidad"] == pytest.approx(0.8) and r["umbral"] == 0.5
    assert r["verificador"] == "random_forest" and r["datos_origen"] == "fixture"
    monkeypatch.setattr(pred, "_modelo", lambda v, d: ("arbol_decision", PipeFalso(), {"umbral": 0.9, "datos_origen": "real"}))
    assert verificar(perfil, "PRECIO_USD", D_ERR, "mejor", cfg_reglas=cfg_reglas)["etiqueta"] == "sin_error"


def test_sin_modelos_entrenados(perfil, cfg_reglas, tmp_path):
    with pytest.raises(ModeloNoDisponible, match="reglas"):
        verificar(perfil, "PRECIO_USD", D_OK, "mejor", cfg_reglas=cfg_reglas, dir_modelos=tmp_path)
    with pytest.raises(ModeloNoDisponible):
        verificar(perfil, "PRECIO_USD", D_OK, "random_forest", cfg_reglas=cfg_reglas, dir_modelos=tmp_path)


def test_unidad_desde_texto(cfg_reglas):
    assert unidad_desde_texto(None, cfg_reglas) is None and unidad_desde_texto("  ", cfg_reglas) is None
    assert unidad_desde_texto("dólares", cfg_reglas)["unidad"] == "USD"
    assert unidad_desde_texto("kg", cfg_reglas) == {"unidad": "kg", "factor": 1.0}


def test_perfil_del_corpus_valida_identificadores(corpus_tmp):
    assert perfil_del_corpus("FIXTURE_matriculas", "FIXTURE_2024")[1] == "FIXTURE_2024"
    for malo in ("../x", "a/b", "a b", ""):
        with pytest.raises(ErrorPrediccion) as e:
            perfil_del_corpus(malo, "FIXTURE_2024")
        assert e.value.estado == 422
    with pytest.raises(ErrorPrediccion) as e:
        perfil_del_corpus("FIXTURE_inexistente", "FIXTURE_2024")
    assert e.value.estado == 404


def test_corpus_usa_unidad_de_units_yaml(corpus_tmp):
    r = verificar_en_corpus("FIXTURE_matriculas", "PRECIO_USD", D_ERR, "reglas", "FIXTURE_2024")
    unidades = next(x for x in r["reglas"] if x["tipo"] == "UNIDADES")
    assert unidades["evaluable"] and unidades["activada"]  # «miles de dólares» frente a USD confirmada


def _perfil_de_juguete(monkeypatch):
    # las fuentes de juguete no declaran FIXTURE_matriculas: se lee su perfil por convención de ruta
    monkeypatch.setattr(pred, "cargar_perfil", lambda f, a=None: json.loads(Path(f"data/profiles/{f}/FIXTURE_2024.json").read_text(encoding="utf-8")))


def test_cli_predict_corpus_y_csv(corpus_tmp, capsys, monkeypatch):
    _perfil_de_juguete(monkeypatch)
    assert main(["predict", "--familia", "FIXTURE_matriculas", "--columna", "PRECIO_USD", "--descripcion", D_ERR,
                 "--verificador", "reglas"]) == 0
    assert json.loads(capsys.readouterr().out)["etiqueta"] == "con_error"
    Path("t.csv").write_text("PRECIO;FECHA\n100,5;01/03/2023\n200,5;02/03/2023\n", encoding="utf-8")
    assert main(["predict", "--csv", "t.csv", "--columna", "PRECIO", "--descripcion", "El máximo es 200,5.", "--verificador", "reglas"]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["etiqueta"] == "sin_error"


def test_cli_predict_argumentos_y_modelo(corpus_tmp, capsys, monkeypatch):
    _perfil_de_juguete(monkeypatch)
    assert main(["predict", "--columna", "PRECIO_USD", "--descripcion", "x"]) == 1  # falta fuente
    assert main(["predict", "--familia", "FIXTURE_matriculas", "--csv", "a.csv", "--columna", "c", "--descripcion", "x"]) == 1
    assert main(["predict", "--familia", "FIXTURE_matriculas", "--columna", "PRECIO_USD", "--descripcion", D_OK]) == 1  # sin modelos
    assert "reglas" in capsys.readouterr().err
