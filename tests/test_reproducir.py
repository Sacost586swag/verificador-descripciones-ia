"""`reproduce`: sin red, sin claves, sin AutoDDG. Datos FIXTURE relabelados `real` SOLO dentro de tmp_path (camino feliz)."""
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest
import yaml

from ia5.cli import main
from ia5.config import cargar_entrenamiento
from ia5.entrenamiento import comando_train
from ia5.particion import cargar_etiquetas_familias, escribir_split, proponer_particion
from ia5.reproducir import _entradas_ia_vacias, comparar
from tests.conftest import RAIZ, escribir_escenario_04


@pytest.fixture(scope="module")
def plantilla(tmp_path_factory):
    """Proyecto de juguete coherente con `evaluate` y `figures` ya ejecutados (lo que estaría versionado). Se construye una vez."""
    raiz = tmp_path_factory.mktemp("reproduce_base")
    anterior = os.getcwd()
    os.chdir(raiz)
    try:
        escribir_escenario_04(raiz, origen="real", coherente=True)
        escribir_split(proponer_particion(cargar_etiquetas_familias(), dict(cargar_entrenamiento()["particion"])), congelar=True)
        assert comando_train(Namespace(parcial=False, con_aumento=False)) == 0
        assert main(["evaluate"]) == 0 and main(["figures"]) == 0
    finally:
        os.chdir(anterior)
    return raiz


@pytest.fixture
def reportes(plantilla, tmp_path, monkeypatch):
    destino = tmp_path / "proyecto"
    shutil.copytree(plantilla, destino)
    monkeypatch.chdir(destino)
    return destino

def _hashes(raiz: Path) -> dict:
    return {str(p.relative_to(raiz)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(raiz.rglob("*")) if p.is_file()}


@pytest.fixture
def sin_red_ni_claves(monkeypatch):
    for k in ("OPENROUTER_API_KEY", "OLLAMA_BASE_URL", "OLLAMA_API_KEY", "OPENROUTER_BASE_URL"):
        monkeypatch.delenv(k, raising=False)

    def prohibido(*a, **k):
        raise AssertionError("reproduce intentó abrir una conexión de red")

    monkeypatch.setattr(socket, "socket", prohibido)
    monkeypatch.setattr(socket, "create_connection", prohibido)


def test_reproduce_ok_sin_red_ni_claves_y_sin_tocar_nada(reportes, sin_red_ni_claves, capsys):
    antes = _hashes(reportes)
    assert main(["reproduce"]) == 0
    salida = capsys.readouterr().out
    assert "reproduce: OK" in salida and "fig02_matriz_absoluta.png" in salida and "fig03_matriz_normalizada.png" in salida
    assert "matriz_confusion.md" in salida
    assert _hashes(reportes) == antes  # sin --actualizar no se escribe nada en el proyecto


def test_reproduce_no_importa_autoddg():
    codigo = "import sys, ia5.cli, ia5.reproducir; assert 'autoddg' not in sys.modules, 'reproduce importa AutoDDG'"
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, cwd=RAIZ)
    assert r.returncode == 0, r.stderr


def test_detecta_metrica_alterada(reportes, capsys):
    ruta = Path("reports/metrics.json")
    m = json.loads(ruta.read_text(encoding="utf-8"))
    m["test"]["random_forest"]["por_clase"]["con_error"]["f1"] = (m["test"]["random_forest"]["por_clase"]["con_error"]["f1"] or 0) + 0.05
    m["test"]["arbol_decision"]["matriz"]["absoluta"][0][0] += 1  # un conteo: tolerancia 0
    ruta.write_text(json.dumps(m), encoding="utf-8")
    assert main(["reproduce"]) == 1
    salida = capsys.readouterr().out
    assert "DIFERENCIAS" in salida and "test.random_forest.por_clase.con_error.f1" in salida and "matriz.absoluta[0][0]" in salida


def test_detecta_features_alterados(reportes, capsys):
    ruta = Path("data/features/features.csv")
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    cab = lineas[0].split(",")
    campos = lineas[1].split(",")
    campos[cab.index("x_n_cifras")] = "99"
    lineas[1] = ",".join(campos)
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    assert main(["reproduce"]) == 1
    assert "features.csv[0].x_n_cifras" in capsys.readouterr().out


def test_faltan_entradas_no_se_inventan(reportes, capsys):
    shutil.rmtree("models")
    assert main(["reproduce"]) == 1
    err = capsys.readouterr().err
    assert "models/metadatos.json" in err and "no se inventan" in err


def test_actualizar_reescribe_y_registra(reportes, capsys):
    assert main(["reproduce", "--actualizar"]) == 0
    r = json.loads(Path("reports/reproduccion.json").read_text(encoding="utf-8"))
    assert r["estado"] == "OK" and r["diferencias"] == [] and r["retrain"] is False


def test_retrain_reproduce_hiperparametros_y_metricas(reportes, capsys):
    assert main(["reproduce", "--retrain"]) == 0
    assert "con reentrenamiento" in capsys.readouterr().out


def test_retrain_detecta_hiperparametros_distintos(reportes, capsys):
    ruta = Path("models/metadatos.json")
    meta = json.loads(ruta.read_text(encoding="utf-8"))
    meta["random_forest"]["hiperparametros"]["n_estimators"] = 999
    ruta.write_text(json.dumps(meta), encoding="utf-8")
    assert main(["reproduce", "--retrain"]) == 1
    assert "models.random_forest.hiperparametros.n_estimators" in capsys.readouterr().out


# --- comparar --------------------------------------------------------------------------------------------------
def test_comparar_tolerancias_tipos_y_ausentes():
    assert comparar({"a": 1.0}, {"a": 1.0000004}) == []
    assert comparar({"a": 1.0}, {"a": 1.00001})[0]["clave"] == "a"
    assert comparar({"n": 3}, {"n": 4})[0]["tolerancia"] == 0  # los conteos son exactos
    assert comparar({"a": None}, {"a": 0.0}) and comparar({"a": True}, {"a": 1}) and comparar({"a": "x"}, {"a": "y"})
    assert comparar({"a": 1}, {}) == [{"clave": "a", "esperado": 1, "obtenido": "<ausente>", "tolerancia": None}]
    assert comparar([1, 2], [1, 2, 3])[0]["clave"] == ".len"
    assert comparar({"meta": {"generado_utc": "x", "git_commit": "a", "semilla": 42}}, {"meta": {"generado_utc": "y", "git_commit": "b", "semilla": 42}}) == []


# --- reproduce --check -----------------------------------------------------------------------------------------
def test_check_lista_lo_que_falta_y_bloquea_fixture(reportes, capsys):
    assert main(["reproduce", "--check"]) == 1
    salida = capsys.readouterr().out
    assert "FALTA  README.md" in salida and "FALTA  docs/declaracion_uso_ia.md" in salida
    assert "contiene datos FIXTURE" in salida  # los datos de juguete no pueden estar en reports/
    assert "OK     reports/metrics.json" in salida and "OK     reports/figures/fig02_matriz_absoluta.png" in salida


def test_check_requisitos_sin_version_fija(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    Path("requirements.txt").write_text("pandas==3.1.2\nnumpy\nautoddg @ git+https://x@abc\n-e .\n", encoding="utf-8")
    assert main(["reproduce", "--check"]) == 1
    assert "sin versión fija: ['numpy']" in capsys.readouterr().out


def test_check_detecta_declaracion_incompleta_del_repo():
    texto = (RAIZ / "docs/declaracion_uso_ia.md").read_text(encoding="utf-8")
    assert _entradas_ia_vacias(texto) > 0  # las personas aún no llenaron verificación ni aporte
    lleno = texto.replace("(vacío: lo llena el grupo)", "Ejecuté pytest y revisé los archivos")
    assert _entradas_ia_vacias(lleno) < _entradas_ia_vacias(texto)
    assert _entradas_ia_vacias("### UIA-NNN\n| Verificación por ejecución propia | (vacío) |") == 0  # la plantilla no cuenta

def test_check_env_example_versionado_no_es_env(tmp_path, capsys):
    """`.env.example` se versiona (es la plantilla); solo `.env` y los datos crudos están prohibidos."""
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    for ruta in (".env.example", "README.md"):
        (tmp_path / ruta).write_text("OPENROUTER_API_KEY=\n", encoding="utf-8")
    git("add", ".")
    from ia5.reproducir import comprobar_entregables
    comprobar_entregables(tmp_path)
    assert ".env está versionado" not in capsys.readouterr().out
    (tmp_path / ".env").write_text("OPENROUTER_API_KEY=x\n", encoding="utf-8")
    git("add", "-f", ".env")
    comprobar_entregables(tmp_path)
    assert ".env está versionado" in capsys.readouterr().out
