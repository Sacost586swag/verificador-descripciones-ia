import json
from pathlib import Path

import matplotlib
import matplotlib.axes
import pytest

from ia5.cli import main
from ia5.config import cargar_entrenamiento, cargar_split
from ia5.entrenamiento import cargar_conjunto, cargar_modelo
from ia5.evaluacion import construir_metricas
from ia5.figuras import FIGURAS, figura_matriz, generar_figuras
from tests.test_evaluate_cli import _preparar


@pytest.fixture
def metricas(tmp_path, monkeypatch):
    _preparar(tmp_path, monkeypatch)
    modelos = {n: cargar_modelo(n) for n in ("arbol_decision", "random_forest")}
    m, _ = construir_metricas(cargar_conjunto(), cargar_split(), modelos, cargar_entrenamiento())
    return m


def test_exactamente_diez(metricas, tmp_path):
    rutas = generar_figuras(metricas, tmp_path / "f", dpi=60)
    assert sorted(p.name for p in rutas) == sorted(FIGURAS) and len(FIGURAS) == 10
    assert sorted(p.name for p in (tmp_path / "f").iterdir()) == sorted(FIGURAS)
    assert all(p.stat().st_size > 1000 for p in rutas)


def test_ejes_matriz(metricas, tmp_path, monkeypatch):
    x, y = [], []
    ox, oy = matplotlib.axes.Axes.set_xlabel, matplotlib.axes.Axes.set_ylabel
    monkeypatch.setattr(matplotlib.axes.Axes, "set_xlabel", lambda self, t, *a, **k: (x.append(t), ox(self, t, *a, **k))[1])
    monkeypatch.setattr(matplotlib.axes.Axes, "set_ylabel", lambda self, t, *a, **k: (y.append(t), oy(self, t, *a, **k))[1])
    generar_figuras(metricas, tmp_path / "f", dpi=40)
    assert x.count("Etiqueta predicha") >= 4 and y.count("Etiqueta real (anotación manual)") >= 4  # fig02, fig03 y dos en fig04


def test_valores_en_celdas_y_orden(metricas):
    mejor = metricas["mejor_modelo"]["nombre"]
    mx = metricas["test"][mejor]["matriz"]
    fig = figura_matriz(mx, mejor, "absoluta")
    ax = fig.axes[0]
    textos = [t.get_text() for t in ax.texts]
    assert textos == [str(mx["absoluta"][0][0]), str(mx["absoluta"][0][1]), str(mx["absoluta"][1][0]), str(mx["absoluta"][1][1])]
    assert [t.get_text() for t in ax.get_xticklabels()] == ["sin_error", "con_error"]
    assert [t.get_text() for t in ax.get_yticklabels()] == ["sin_error", "con_error"]
    norm = [t.get_text() for t in figura_matriz(mx, mejor, "normalizada").axes[0].texts]
    assert len(norm) == 4 and all(t == "n/d" or "." in t for t in norm)


def test_celda_nula_se_dibuja_nd(metricas):
    mx = {"etiquetas": ["sin_error", "con_error"], "absoluta": [[3, 0], [0, 0]], "normalizada": [[1.0, 0.0], [None, None]]}
    assert [t.get_text() for t in figura_matriz(mx, "m", "normalizada").axes[0].texts][2:] == ["n/d", "n/d"]


def test_backend_agg():
    import ia5.figuras  # noqa: F401
    assert matplotlib.get_backend().lower() == "agg"


def test_fig10_sin_aumento_no_inventa_valores(metricas, tmp_path):
    assert metricas["aumento"]["disponible"] is False
    generar_figuras(metricas, tmp_path / "f", dpi=40)  # no falla y no dibuja barras


def test_figures_fixture_aborta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    Path("reports").mkdir()
    Path("reports/metrics.json").write_text(json.dumps({"datos_origen": "fixture", "meta": {"datos_origen": "fixture"}}), encoding="utf-8")
    assert main(["figures"]) == 1 and not Path("reports/figures").exists()


def test_figures_sin_metrics_aborta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["figures"]) == 1 and not Path("reports").exists()


def test_figures_reales_escribe(tmp_path, monkeypatch, metricas):
    Path("reports").mkdir()
    Path("reports/metrics.json").write_text(json.dumps(metricas), encoding="utf-8")
    assert main(["figures"]) == 0
    assert sorted(p.name for p in Path("reports/figures").iterdir()) == sorted(FIGURAS)
