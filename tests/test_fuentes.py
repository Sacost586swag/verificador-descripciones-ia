import json
from pathlib import Path

import yaml

from ia5.config import cargar_sources
from ia5.fuentes import escribir_fuentes_md, fuentes_md
from tests.conftest import FIXTURES, RAIZ


def test_fuentes_md_del_repositorio():
    cfg = cargar_sources(RAIZ / "configs" / "sources.yaml")
    manifiesto = json.loads((RAIZ / "data/profiles/manifiesto_fuentes.json").read_text(encoding="utf-8"))
    md = fuentes_md(cfg, manifiesto)
    assert "| vehiculos_nuevos | https://descargas.sri.gob.ec/download/datosAbiertos/SRI_Vehiculos_Nuevos_2025.csv" in md
    assert "catastro_ruc_provincia | (excluida:" in md and "empresas_fantasmas | (excluida:" in md  # no se publican sus enlaces
    assert md.count("\n| ") >= len(cfg["familias"])
    sha = next(m["sha256"] for m in manifiesto if (m["familia_id"], m["archivo_id"]) == ("vehiculos_nuevos", "vehiculos_nuevos_2025"))
    assert f"`{sha[:16]}`" in md


def test_escribir_fuentes_md_sin_sources_no_escribe(tmp_path):
    assert escribir_fuentes_md(tmp_path) is False and not (tmp_path / "reports").exists()


def test_escribir_fuentes_md(tmp_path):
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs/sources.yaml").write_text((FIXTURES / "FIXTURE_sources.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    assert escribir_fuentes_md(tmp_path) is True
    assert "familia_demo" in (tmp_path / "reports/tablas/fuentes.md").read_text(encoding="utf-8")
