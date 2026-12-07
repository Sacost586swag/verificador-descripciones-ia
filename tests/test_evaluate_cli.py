"""Integración del paso 5. Los datos son FIXTURE relabelados como `real` SOLO dentro de tmp_path, para recorrer el camino feliz
de `evaluate`. Nada de esto toca `reports/` ni `models/` del repositorio (lo vigila la guarda de sesión de conftest)."""
import json
from argparse import Namespace
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ia5.cli import main
from ia5.config import cargar_entrenamiento, cargar_split
from ia5.entrenamiento import cargar_conjunto, cargar_modelo, comando_train
from ia5.evaluacion import (
    comando_evaluate, construir_metricas, escribir_reportes, generar_matriz_md, manifiesto, tablas_desde_metricas,
)
from ia5.particion import cargar_etiquetas_familias, escribir_split, proponer_particion
from tests.conftest import escribir_escenario_04

TIPOS_REPORTE = ("metrics.json", "matriz_confusion.md", "analisis_errores.csv", "manifiesto.json", "evaluaciones.log")


def _preparar(raiz, monkeypatch, origen="real", revisado=True):
    monkeypatch.chdir(raiz)
    escribir_escenario_04(raiz, origen=origen, revisado=revisado)
    escribir_split(proponer_particion(cargar_etiquetas_familias(), dict(cargar_entrenamiento()["particion"])), congelar=True)
    assert comando_train(Namespace(parcial=False, con_aumento=False)) == 0


@pytest.fixture
def real_04(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    return tmp_path


def _modelos():
    return {n: cargar_modelo(n) for n in ("arbol_decision", "random_forest")}


def test_evaluate_fixture_no_escribe(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch, origen="fixture")
    assert main(["evaluate"]) == 1
    assert not Path("reports").exists()


def test_cadena_completa_escribe_los_reportes(real_04):
    assert main(["evaluate"]) == 0
    for nombre in TIPOS_REPORTE:
        assert (Path("reports") / nombre).exists(), nombre
    m = json.loads(Path("reports/metrics.json").read_text(encoding="utf-8"))
    assert m["datos_origen"] == "real" and m["meta"]["parcial"] is False and m["meta"]["semilla"] == 42
    assert {"mayoritaria", "reglas", "arbol_decision", "random_forest"} <= set(m["test"])
    assert m["tarea"] == {"aprendizaje": "supervisado", "tarea": m["tarea"]["tarea"], "clase_positiva": "con_error"}
    assert isinstance(m["comparacion"]["ml_supera_reglas"], bool) and isinstance(m["comparacion"]["ic_excluye_cero"], bool)
    for r in m["test"].values():  # forma que valida la interfaz web (esMetricas)
        assert r["matriz"]["etiquetas"] == ["sin_error", "con_error"] and isinstance(r["ic95"], dict) and isinstance(r["indefinidas"], list)
    for tabla in ("datos", "metricas_test", "tasas_modelo", "tasas_tipo", "tasas_modelo_tipo", "reglas_por_tipo", "hiperparametros"):
        assert (Path("reports/tablas") / f"{tabla}.csv").exists() and (Path("reports/tablas") / f"{tabla}.md").exists()


def test_evaluate_aborta_si_hash_no_coincide(real_04):
    """RF-5: modelos de otra partición o de otros datos no se evalúan."""
    ruta_split = Path("configs/split.yaml")
    original = ruta_split.read_text(encoding="utf-8")
    s = yaml.safe_load(original)
    s["hash_descripciones"] = "0" * 64
    ruta_split.write_text(yaml.safe_dump(s), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()
    ruta_split.write_text(original, encoding="utf-8")
    ruta_meta = Path("models/metadatos.json")
    meta = json.loads(ruta_meta.read_text(encoding="utf-8"))
    meta["arbol_decision"]["hash_entrenamiento_real"] = "f" * 64
    ruta_meta.write_text(json.dumps(meta), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()
    meta["arbol_decision"]["hash_entrenamiento_real"] = json.loads(ruta_meta.read_text(encoding="utf-8"))["random_forest"]["hash_entrenamiento_real"]
    meta["arbol_decision"]["hash_split"] = "0" * 64
    ruta_meta.write_text(json.dumps(meta), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()


def test_evaluate_aborta_si_split_sin_congelar(real_04):
    s = yaml.safe_load(Path("configs/split.yaml").read_text(encoding="utf-8"))
    s["congelado"] = False
    Path("configs/split.yaml").write_text(yaml.safe_dump(s), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()


def test_evaluate_aborta_config_por_revisar(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch, revisado=False)
    assert main(["evaluate"]) == 1 and not Path("reports").exists()


def test_evaluate_aborta_con_modelos_de_datos_no_reales(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    ruta = Path("models/metadatos.json")
    meta = json.loads(ruta.read_text(encoding="utf-8"))
    meta["random_forest"]["datos_origen"] = "fixture"
    ruta.write_text(json.dumps(meta), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()


def test_evaluate_aborta_con_reglas_calibradas_fuera_de_train(real_04):
    ruta = Path("configs/reglas.yaml")
    ruta.parent.mkdir(exist_ok=True)
    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "configs" / "reglas.yaml").read_text(encoding="utf-8"))
    cfg["calibrado"] = {"fecha": "2026-01-01", "familias_train": [cargar_split()["familias_test"][0]], "valores": {"tolerancia_relativa": 0.01}}
    ruta.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert main(["evaluate"]) == 1 and not Path("reports").exists()


def test_escribir_reportes_log_y_repeticion(real_04):
    df, split = cargar_conjunto(), cargar_split()
    m, err = construir_metricas(df, split, _modelos(), cargar_entrenamiento())
    escribir_reportes(m, err, real_04)
    escribir_reportes(m, err, real_04)
    lineas = [json.loads(l) for l in (real_04 / "reports/evaluaciones.log").read_text(encoding="utf-8").splitlines()]
    assert len(lineas) == 2 and set(lineas[0]) == {"fecha_utc", "hash_split", "hash_metadatos", "repeticion"}
    assert lineas[0]["repeticion"] is False and lineas[1]["repeticion"] is True


def test_manifiesto_campos(real_04):
    man = manifiesto(real_04)
    assert {"generado_utc", "python", "paquetes", "semilla", "entradas", "tolerancias", "sistema"} <= set(man)
    assert set(man["entradas"]) == {"configs/split.yaml", "data/features/features.csv", "data/annotations/anotaciones_finales.csv",
                                    "data/descriptions/descriptions.jsonl", "models/metadatos.json"}
    assert all(len(v) == 64 for v in man["entradas"].values()) and man["paquetes"]["scikit-learn"] == "1.6.1"


def test_tablas_desde_metrics_y_json_sin_nan(real_04):
    m, err = construir_metricas(cargar_conjunto(), cargar_split(), _modelos(), cargar_entrenamiento())
    json.dumps(m, allow_nan=False)
    tablas = tablas_desde_metricas(m)
    escribir_reportes(m, err, real_04)
    for nombre, (cols, filas) in tablas.items():
        leida = pd.read_csv(real_04 / "reports/tablas" / f"{nombre}.csv")
        assert list(leida.columns) == cols and len(leida) == len(filas)
    tm = pd.read_csv(real_04 / "reports/tablas/tasas_modelo.csv")
    assert set(tm["fuente"]) == {"anotacion", "reglas"} and set(tm["modelo"]) == {"FIXTURE_M1", "FIXTURE_M2", "FIXTURE_M3"}


def test_parcial_marca_meta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    escribir_escenario_04(tmp_path, origen="real")
    ruta = Path("data/annotations/anotaciones_finales.csv")
    f = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    f.loc[f.index[-2:], "etiqueta_final"] = ""
    f.to_csv(ruta, index=False)
    # la partición exige etiquetas completas; con parcial se parte de las ya anotadas
    assert main(["split", "--congelar"]) == 1
    df = cargar_conjunto(parcial=True)
    assert df.attrs["parcial"] is True and df.attrs["total_analisis"] - len(df) == 2


def test_matriz_md_contenido(real_04):
    m, _ = construir_metricas(cargar_conjunto(), cargar_split(), _modelos(), cargar_entrenamiento())
    md = generar_matriz_md(m)
    mejor = m["mejor_modelo"]["nombre"]
    (tn, fp), (fn, tp) = m["test"][mejor]["matriz"]["absoluta"]
    assert f"| sin_error | {tn} | {fp} |" in md and f"| con_error | {fn} | {tp} |" in md
    assert "Matriz absoluta" in md and "Matriz normalizada" in md and "Etiqueta real" in md and "Etiqueta predicha" in md
    assert "Falso positivo" in md and "Falso negativo" in md and "no se cuantifica" in md
    c = m["test"][mejor]["por_clase"]["con_error"]
    assert f"{tp} / ({tp} + {fp})" in md and f"{c['f1']:.4f}" in md
    assert md.rstrip().endswith("## Mejoras propuestas")  # sección vacía para una persona
