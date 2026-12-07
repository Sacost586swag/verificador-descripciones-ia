import shutil

import pytest

from ia5.cli import main
from ia5.config import cargar_models
from ia5.generacion import GeneracionAbortada, comprobar_congelado, congelar
from ia5.registro import anadir_descripcion, descripciones_analisis, id_descripcion, leer_descripciones
from tests.test_generacion import RAIZ, Montaje, cfg_prueba, columnas
from tests.test_registro import reg
from tests.fixtures.FIXTURE_entorno import instalar_fixture


@pytest.fixture
def espacio(tmp_path, monkeypatch):
    """Directorio de trabajo con copia de configs/ y la decisión escrita."""
    monkeypatch.chdir(tmp_path)
    shutil.copytree(RAIZ / "configs", tmp_path / "configs")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/decision_piloto.md").write_text("FIXTURE: criterio de decisión\n", encoding="utf-8")
    return tmp_path


def test_rechaza_condicion_distinta(espacio):
    for f in ("fam_a",):
        instalar_fixture(espacio, f, f"{f}_2025")
    m = Montaje(cfg={**cfg_prueba(), "congelado": True, "condicion_generacion": "con_perfil"})
    with pytest.raises(GeneracionAbortada, match="congelad"):
        m.generar(columnas("fam_a"), condicion="sin_perfil")
    assert m.llamadas() == 0
    comprobar_congelado(m.cfg, "con_perfil")  # la misma condición pasa
    comprobar_congelado({**m.cfg, "congelado": False}, "sin_perfil")  # sin congelar, cualquiera


def test_cli_condicion_distinta_codigo_1(espacio, capsys):
    ruta = espacio / "configs/models.yaml"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("congelado: false", "congelado: true"), encoding="utf-8")
    assert main(["generate", "--condicion", "sin_perfil"]) == 1
    assert "congelad" in capsys.readouterr().err


def test_congelar_sin_decision_falla(espacio):
    (espacio / "docs/decision_piloto.md").unlink()
    antes = (espacio / "configs/models.yaml").read_bytes()
    with pytest.raises(GeneracionAbortada, match="decision_piloto"):
        congelar("con_perfil")
    assert (espacio / "configs/models.yaml").read_bytes() == antes
    assert main(["generate", "--congelar", "con_perfil"]) == 1


def test_no_recongela_sin_forzar(espacio):
    congelar("sin_perfil")
    cfg = cargar_models()
    assert cfg["congelado"] is True and cfg["condicion_generacion"] == "sin_perfil"
    with pytest.raises(GeneracionAbortada, match="forzar"):
        congelar("con_perfil")
    congelar("con_perfil", forzar=True)
    assert cargar_models()["condicion_generacion"] == "con_perfil"


def test_piloto_otra_condicion_analisis_false(espacio):
    ruta = espacio / "data/descriptions/descriptions.jsonl"
    for i, cond in enumerate(["sin_perfil", "sin_perfil", "con_perfil", "con_perfil"]):
        anadir_descripcion(reg(f"C{i}", condicion=cond, piloto=True), ruta)
    anadir_descripcion(reg("D", condicion="sin_perfil", piloto=False), ruta)  # no piloto: no se toca
    antes = len(leer_descripciones(ruta))
    assert congelar("con_perfil", ruta_desc=ruta) == 2
    assert len(leer_descripciones(ruta)) == antes
    assert sorted(r["columna"] for r in descripciones_analisis(ruta)) == ["C2", "C3", "D"]
    assert congelar("con_perfil", forzar=True, ruta_desc=ruta) == 0  # idempotente


def test_comentarios_conservados(espacio):
    congelar("con_perfil")
    texto = (espacio / "configs/models.yaml").read_text(encoding="utf-8")
    assert "# POR DECIDIR (T02-08)" in texto and "# POR DECIDIR en el piloto (T02-17)" in texto
    assert "congelado: true" in texto and "condicion_generacion: con_perfil" in texto
    assert "# con_perfil | sin_perfil" in texto
