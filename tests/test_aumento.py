import json
from argparse import Namespace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ia5.aumento import generar_sinteticos, inyectar
from ia5.cli import main
from ia5.config import cargar_entrenamiento, cargar_reglas, cargar_split
from ia5.entrenamiento import (
    RUTA_SINTETICOS, cargar_conjunto, cargar_modelo, comando_train, filas_entrenamiento, pliegues_indices, combinar,
)
from ia5.evaluacion import construir_metricas
from ia5.rasgos import COLUMNAS_X, calcular_rasgos
from tests.conftest import FIXTURES, escribir_escenario_04

RAIZ = Path(__file__).resolve().parent.parent
COLUMNAS_REALES = {"FIXTURE_C1": "PRECIO_USD", "FIXTURE_C2": "FECHA_REGISTRO", "FIXTURE_C3": "COMBUSTIBLE", "FIXTURE_C4": "COD_ZONA"}


@pytest.fixture
def aum_04(split_04):
    """Escenario 04 con columnas que existen en el perfil de juguete, para poder inyectar y recalcular features."""
    ruta = Path("data/descriptions/descriptions.jsonl")
    regs = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]
    for r in regs:
        r["columna"] = r["nombre_original"] = COLUMNAS_REALES[r["columna"]]
    ruta.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in regs), encoding="utf-8")
    import shutil
    shutil.copy(RAIZ / "configs" / "reglas.yaml", Path("configs") / "reglas.yaml")
    return split_04


@pytest.fixture
def perfil():
    return json.loads((FIXTURES / "FIXTURE_perfil_juguete.json").read_text(encoding="utf-8"))


def _gen(split):
    return generar_sinteticos(cargar_conjunto(), split, cargar_entrenamiento()["aumento"], cargar_reglas())


def test_solo_sin_error_de_train(aum_04):
    df, sint = cargar_conjunto(), _gen(aum_04)
    origen = df.set_index("id_descripcion")
    assert len(sint) > 0
    assert (origen.loc[sint["id_descripcion_origen"], "y"] == 0).all()
    assert set(sint["familia_origen"]) <= set(aum_04["familias_train"]) and not set(sint["familia_origen"]) & set(aum_04["familias_test"])


def test_rotulos(aum_04):
    sint = _gen(aum_04)
    assert (sint["sintetico"] == 1).all() and (sint["etiqueta_final"] == "con_error").all() and (sint["y"] == 1).all()
    assert (sint["familia_id"] == sint["familia_origen"]).all() and (sint["datos_origen"] == "fixture").all()
    for _, f in sint.iterrows():
        assert f[f"err_{f['tipo_inyectado']}"] == 1 and sum(f[c] for c in sint.columns if c.startswith("err_")) == 1
    assert sint["id_descripcion"].is_unique and sint["id_descripcion"].str.startswith("SINT_").all()


def test_features_recalculadas(aum_04):
    df, sint = cargar_conjunto(), _gen(aum_04)
    reg = {json.loads(l)["id_descripcion"]: json.loads(l) for l in Path("data/descriptions/descriptions.jsonl").read_text(encoding="utf-8").splitlines()}
    perfil = json.loads((Path("data/profiles") / "FIXTURE_F01" / "FIXTURE_2024.json").read_text(encoding="utf-8"))
    cfg = cargar_reglas()
    cambiaron = 0
    for _, f in sint.head(25).iterrows():
        r = reg[f["id_descripcion_origen"]]
        esperado = calcular_rasgos(f["descripcion"], perfil, r["columna"], None, cfg)
        assert all(f[k] == pytest.approx(v) for k, v in esperado.items())
        origen = df.set_index("id_descripcion").loc[f["id_descripcion_origen"]]
        cambiaron += any(abs(f[k] - origen[k]) > 1e-9 for k in COLUMNAS_X)
    assert cambiaron > 0  # la inyección altera al menos una feature


def test_determinista(aum_04):
    pd.testing.assert_frame_equal(_gen(aum_04), _gen(aum_04))


def test_no_lee_test(aum_04):
    import shutil
    for fam in aum_04["familias_test"]:
        shutil.rmtree(Path("data/profiles") / fam)
    assert len(_gen(aum_04)) > 0  # no se piden perfiles de familias de test


def test_inyectar_por_tipo(perfil):
    r = np.random.default_rng(0)
    base = "Descripción original."
    assert "máximo" in inyectar(base, perfil, "PRECIO_USD", "CIFRAS", r)
    assert "vacío" in inyectar(base, perfil, "COMBUSTIBLE", "CIFRAS", r)
    assert inyectar(base, perfil, "PRECIO_USD", "UNIDADES", r).endswith("miles de dólares.")
    assert inyectar(base, perfil, "COMBUSTIBLE", "UNIDADES", r) is None  # sin unidad confirmada
    assert inyectar(base, perfil, "PRECIO_USD", "VALOR_INEXISTENTE", r) is None  # sin lista de valores
    assert "«" in inyectar(base, perfil, "COMBUSTIBLE", "VALOR_INEXISTENTE", r)
    assert "fecha" in inyectar(base, perfil, "PRECIO_USD", "TIPO_COLUMNA", r)
    assert inyectar(base, perfil, "COD_ZONA", "TIPO_COLUMNA", r).endswith("numérica continua.")
    out = inyectar(base, perfil, "FECHA_REGISTRO", "RANGO_FECHAS", r)
    assert out.startswith(base) and "desde" in out
    with pytest.raises(ValueError):
        inyectar(base, perfil, "PRECIO_USD", "NO_EXISTE", r)


def test_comando_augment_escribe_csv(aum_04):
    assert main(["augment"]) == 0
    s = pd.read_csv(RUTA_SINTETICOS)
    assert len(s) > 0 and set(s["tipo_inyectado"]) <= {"CIFRAS", "RANGO_FECHAS", "UNIDADES", "VALOR_INEXISTENTE", "TIPO_COLUMNA"}


def test_train_con_aumento_y_mismo_test(aum_04):
    """T04-17: el aumento solo entra al entrenamiento; la evaluación usa el mismo test real."""
    assert main(["augment"]) == 0 and main(["train"]) == 0 and main(["train", "--con-aumento"]) == 0
    meta = json.loads(Path("models/metadatos.json").read_text(encoding="utf-8"))
    assert {"arbol_decision", "random_forest", "arbol_decision_aug", "random_forest_aug"} <= set(meta)
    assert meta["random_forest_aug"]["variante"] == "aug" and meta["random_forest_aug"]["n_sinteticos"] > 0
    assert meta["random_forest_aug"]["hash_entrenamiento_real"] == meta["random_forest"]["hash_entrenamiento_real"]
    assert meta["random_forest_aug"]["hash_entrenamiento"] != meta["random_forest"]["hash_entrenamiento"]
    assert json.loads(Path("models/mejor_modelo.json").read_text(encoding="utf-8"))["nombre"] in ("arbol_decision", "random_forest")
    modelos = {n: cargar_modelo(n) for n in meta}
    m, _ = construir_metricas(cargar_conjunto(), cargar_split(), modelos, cargar_entrenamiento())
    assert m["aumento"]["disponible"] is True and m["aumento"]["mismo_test"] is True
    assert {"arbol_decision_aug", "random_forest_aug"} <= set(m["test"])
    assert "mejor_modelo" in m and m["mejor_modelo"]["nombre"] in ("arbol_decision", "random_forest")  # el aumento no se elige solo
    for n in ("arbol_decision", "random_forest"):
        assert m["aumento"]["modelos"][n]["base"] is not None and m["aumento"]["modelos"][n]["aug"] is not None


def test_train_con_aumento_sin_sinteticos_aborta(aum_04):
    assert main(["train", "--con-aumento"]) == 1
