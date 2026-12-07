import copy
from pathlib import Path

import pytest
import yaml

from ia5.config import ErrorConfig, cargar_entrenamiento, validar_entrenamiento

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def cfg():
    return yaml.safe_load((RAIZ / "configs" / "entrenamiento.yaml").read_text(encoding="utf-8"))


def test_cargar_valido():
    cfg = cargar_entrenamiento(RAIZ / "configs" / "entrenamiento.yaml")
    assert cfg["semilla"] == 42
    assert set(cfg["arbol_decision"]) == {"criterion", "max_depth", "min_samples_leaf", "min_samples_split", "class_weight", "ccp_alpha"}
    assert set(cfg["random_forest"]) == {"n_estimators", "max_depth", "min_samples_leaf", "max_features", "class_weight"}


@pytest.mark.parametrize("ruta", ["semilla", "bootstrap.semilla", "permutacion.semilla", "aumento.semilla"])
def test_semilla_distinta_rechazada(cfg, ruta):
    c = copy.deepcopy(cfg)
    d = c
    *padres, hoja = ruta.split(".")
    for p in padres:
        d = d[p]
    d[hoja] = 7
    assert any(e.startswith(ruta) for e in validar_entrenamiento(c))


def test_rejilla_vacia_o_clave_desconocida(cfg):
    c = copy.deepcopy(cfg)
    c["arbol_decision"]["max_depth"] = []
    c["random_forest"]["n_arboles"] = [1]
    errores = validar_entrenamiento(c)
    assert any(e.startswith("arbol_decision.max_depth") for e in errores)
    assert any(e.startswith("random_forest.n_arboles") for e in errores)


def test_B_y_n_repeats_positivos(cfg):
    c = copy.deepcopy(cfg)
    c["bootstrap"]["B"], c["bootstrap"]["nivel"], c["permutacion"]["n_repeats"] = 0, 1.0, 0
    errores = validar_entrenamiento(c)
    assert any(e.startswith("bootstrap.B") for e in errores)
    assert any(e.startswith("bootstrap.nivel") for e in errores)
    assert any(e.startswith("permutacion.n_repeats") for e in errores)


def test_revision_por_defecto(cfg):
    assert cfg["revision"]["estado"] == "POR REVISAR"
    assert validar_entrenamiento(cfg) == []


def test_revisado_exige_nombre_y_fecha(cfg):
    cfg["revision"] = {"estado": "revisado", "revisado_por": None, "fecha": None}
    assert any(e.startswith("revision") for e in validar_entrenamiento(cfg))


def test_aumento_tipo_desconocido(cfg):
    cfg["aumento"]["tipos"] = ["INVENTADO"]
    assert any(e.startswith("aumento.tipos") for e in validar_entrenamiento(cfg))


def test_cargar_lanza_errorconfig(tmp_path, cfg):
    cfg["semilla"] = 1
    ruta = tmp_path / "e.yaml"
    ruta.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ErrorConfig):
        cargar_entrenamiento(ruta)
