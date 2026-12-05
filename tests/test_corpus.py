from pathlib import Path

import pytest

from ia5 import corpus
from ia5.config import cargar_sources

FIXTURES = Path(__file__).parent / "fixtures"


def _col(clave, n_unicos=3, tipo="categorico"):
    return {"clave": clave, "tipo_logico": tipo, "n_unicos": n_unicos}


def _perfil(fid, claves, excluidas=()):
    return {"familia_id": fid, "columnas": [_col(c) for c in claves], "excluidas": list(excluidas)}


def test_jaccard():
    assert corpus.jaccard({"A", "B", "C"}, {"A", "B", "D"}) == 0.5
    assert corpus.jaccard(set(), set()) == 0.0
    cabeceras = {"fam_a": {"A", "B", "C"}, "fam_b": {"A", "B", "D"}}
    (aviso,) = corpus.advertencias_similitud(cabeceras, 0.5)
    assert "fam_a" in aviso and "fam_b" in aviso
    assert corpus.advertencias_similitud(cabeceras, 0.6) == []


def test_resumen():
    cfg = cargar_sources(FIXTURES / "FIXTURE_sources.yaml")
    perfiles = {
        "familia_demo": _perfil("familia_demo", ["A", "B", "C"], [{"nombre_original": "RUC", "motivo": "patron_nombre"}]),
        "familia_b": _perfil("familia_b", ["X", "Y"]),
    }
    r = corpus.resumen_corpus(cfg, perfiles)
    assert (r["n_familias"], r["n_columnas_descriptibles"]) == (2, 5)
    assert r["por_familia"] == {"familia_b": 2, "familia_demo": 3}
    assert r["excluidas_por_motivo"] == {"patron_nombre": 1}
    assert any("15" in a for a in r["advertencias"]) and any("150" in a for a in r["advertencias"])
    assert r["fecha_utc"]


def test_columna_descriptible_exige_tipo_y_valores():
    perfil = {"familia_id": "f", "excluidas": [], "columnas": [
        _col("A"), _col("B", n_unicos=0), _col("C", tipo="otro")]}
    cfg = cargar_sources(FIXTURES / "FIXTURE_sources.yaml")
    assert corpus.resumen_corpus(cfg, {"f": perfil})["n_columnas_descriptibles"] == 1


def test_licencia_fuera():
    cfg = cargar_sources(FIXTURES / "FIXTURE_sources.yaml")
    r = corpus.resumen_corpus(cfg, {})
    assert any("familia_pendiente" in a and "POR VERIFICAR" in a for a in r["advertencias"])
    assert any("catastro_ruc_provincia" in a and "excluida" in a for a in r["advertencias"])
    assert any("familia_demo" in a and "sin perfil" in a for a in r["advertencias"])


def test_fecha_verificacion_pendiente():
    cfg = cargar_sources(FIXTURES / "FIXTURE_sources.yaml")
    cfg["familias"][0]["fecha_verificacion"] = None
    r = corpus.resumen_corpus(cfg, {"familia_demo": _perfil("familia_demo", ["A"])})
    assert any("familia_demo" in a and "licencia sin confirmar por una persona" in a for a in r["advertencias"])


def test_similitud_en_resumen():
    cfg = cargar_sources(FIXTURES / "FIXTURE_sources.yaml")
    perfiles = {"familia_demo": _perfil("familia_demo", ["A", "B", "C"]), "familia_b": _perfil("familia_b", ["A", "B", "C"])}
    r = corpus.resumen_corpus(cfg, perfiles)  # umbral_familia 0.8, Jaccard 1.0
    assert any("familia_b" in a and "familia_demo" in a for a in r["advertencias"])
