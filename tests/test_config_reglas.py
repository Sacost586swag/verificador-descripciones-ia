import json
from pathlib import Path

import pytest
import yaml

from ia5.config import ErrorConfig, cargar_reglas

CLAVES = ("ventana_contexto", "palabras_clave", "tolerancia_relativa", "distancia_max", "min_cifras_significativas",
          "max_unicos_discreto_categorico", "unidades_canonicas", "palabras_tipo", "claves_enumeracion",
          "rejilla_tolerancia_relativa", "calibrado")
TABLA = {"familia_id", "archivo_id", "sha256_origen", "n_filas", "n_columnas", "codificacion", "separador",
         "normalizacion", "columna_temporal_principal", "columnas", "excluidas", "datos_origen"}
# objeto de columna del diseño de la spec 01
COLUMNA = {"clave", "nombre_original", "tipo_logico", "tipo_origen", "es_codigo", "unidad", "n_nulos", "pct_nulos",
           "n_unicos", "cardinalidad_rel", "numerico", "fecha", "valores_unicos", "valores_unicos_completos", "texto"}


def test_reglas_yaml_valido():
    cfg = cargar_reglas()
    assert set(CLAVES) <= set(cfg)
    assert cfg["tolerancia_relativa"] == 0.01
    assert cfg["calibrado"] is None


def _yaml_sin(tmp_path, clave=None, **cambios):
    cfg = yaml.safe_load(Path("configs/reglas.yaml").read_text(encoding="utf-8"))
    cfg.pop(clave, None)
    cfg.update(cambios)
    ruta = tmp_path / "reglas.yaml"
    ruta.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return ruta


def test_falta_clave_informa_ruta(tmp_path):
    with pytest.raises(ErrorConfig, match="palabras_clave"):
        cargar_reglas(_yaml_sin(tmp_path, "palabras_clave"))


def test_tolerancia_negativa_rechazada(tmp_path):
    with pytest.raises(ErrorConfig, match="tolerancia_relativa"):
        cargar_reglas(_yaml_sin(tmp_path, tolerancia_relativa=-0.1))


def test_fixture_perfil_esquema_spec01():
    p = json.loads(Path("tests/fixtures/FIXTURE_perfil_juguete.json").read_text(encoding="utf-8"))
    assert set(p) == TABLA and p["datos_origen"] == "fixture"
    assert all(set(c) == COLUMNA for c in p["columnas"])


def test_reglas_yaml_marca_por_decidir():
    assert "POR DECIDIR" in Path("configs/reglas.yaml").read_text(encoding="utf-8")
