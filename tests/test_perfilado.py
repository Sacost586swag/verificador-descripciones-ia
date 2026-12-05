import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from ia5 import config, perfilado

FIXTURES = Path(__file__).parent / "fixtures"
UMBRALES = {"max_unicos_discreto": 20, "max_cardinalidad_rel_discreto": 0.05, "max_cardinalidad_rel_codigo": 0.05}
FAMILIA = {
    "familia_id": "familia_demo", "archivo_principal": "demo_2025", "max_valores_unicos": 50,
    "umbrales_tipo": UMBRALES, "columnas_codigo": ["CANTON"], "tipos_forzados": {"OBS": "texto_libre"},
    "columna_temporal_principal": "FECHA",
}
ARCHIVO = {"archivo_id": "demo_2025", "codificacion": "utf-8", "separador": ","}
REGISTRO = {
    "fechas": {"FECHA": {"formato_origen": "DD/MM/AAAA", "n_fallos": 0}}, "decimales": {},
    "alias_aplicados": {"MONTO": "Monto (USD)"}, "excluidas": [{"nombre_original": "RUC", "motivo": "patron_nombre"}],
}
SHA = "a" * 64


@pytest.fixture
def tabla():
    return pd.read_csv(FIXTURES / "FIXTURE_tabla_juguete.csv", dtype=str)


def perfilar(df, familia=FAMILIA, units=None, registro=REGISTRO):
    return perfilado.perfilar(df, familia, ARCHIVO, units or {}, SHA, registro)


def col(perfil, clave):
    return perfilado.columna_perfil(perfil, clave)


def test_estadisticos(tabla):
    p = perfilar(tabla)
    m = col(p, "MONTO")
    assert (p["n_filas"], p["n_columnas"], p["sha256_origen"]) == (10, 5, SHA)
    assert (m["n_nulos"], m["pct_nulos"], m["n_unicos"], m["cardinalidad_rel"]) == (0, 0.0, 10, 1.0)
    assert m["tipo_logico"] == "numerico_discreto" and m["nombre_original"] == "Monto (USD)"
    n = m["numerico"]
    assert (n["min"], n["max"], n["media"], n["mediana"], n["desv"]) == (1, 10, 5.5, 5.5, 3.02765)
    assert (n["cuantiles"]["p05"], n["cuantiles"]["p95"]) == (1.45, 9.55)
    assert m["texto"] is None and m["fecha"] is None and m["valores_unicos"] is None
    assert p["columna_temporal_principal"] == "FECHA" and p["excluidas"] == REGISTRO["excluidas"]


def test_codigo_no_numerico(tabla):
    c = col(perfilar(tabla), "CANTON")
    assert c["es_codigo"] is True and c["numerico"] is None and c["tipo_origen"] == "config"
    assert c["valores_unicos"][:2] == [{"valor": "0101", "frecuencia": 3}, {"valor": "0102", "frecuencia": 3}]
    assert c["valores_unicos"][2:] == [{"valor": "0103", "frecuencia": 2}, {"valor": "0104", "frecuencia": 1}, {"valor": "0105", "frecuencia": 1}]
    assert c["valores_unicos_completos"] is True


def test_fecha(tabla):
    f = col(perfilar(tabla), "FECHA")
    assert f["tipo_logico"] == "fecha"
    assert f["fecha"] == {"min": "2025-01-05", "max": "2025-12-31", "formato_origen": "DD/MM/AAAA"}


def test_columna_vacia(tabla):
    p = perfilar(tabla)
    v = col(p, "VACIA")
    assert (v["n_unicos"], v["n_nulos"], v["pct_nulos"], v["cardinalidad_rel"]) == (0, 10, 100.0, 0)
    assert v["numerico"] is None and v["fecha"] is None and v["texto"] is None and v["valores_unicos"] is None
    json.loads(perfilado.dumps_determinista(p), parse_constant=lambda c: pytest.fail(c))


def test_unicos_acotados(tabla):
    familia = {**FAMILIA, "columnas_codigo": ["CANTON", "COD"], "max_valores_unicos": 3}
    df = tabla.assign(COD=["a", "b", "c", "d"] * 2 + ["a", "b"])
    p = perfilar(df, familia)
    assert col(p, "COD")["valores_unicos"] is None and col(p, "COD")["valores_unicos_completos"] is False
    assert col(p, "CANTON")["valores_unicos"] is None  # 5 valores > 3
    o = col(perfilar(tabla), "OBS")
    assert o["tipo_logico"] == "texto_libre" and o["valores_unicos"] is None and o["valores_unicos_completos"] is False
    assert o["texto"]["long_min"] == 7 and o["texto"]["long_max"] == 19


def test_unidad():
    units = config.cargar_units(FIXTURES / "FIXTURE_units.yaml")
    familia = {**FAMILIA, "familia_id": "vehiculos_nuevos", "columnas_codigo": [], "tipos_forzados": {}}
    df = pd.DataFrame({"AVALUO": ["10.5", "20.25", "30"], "CILINDRAJE": ["1000", "1500", "2000"]})
    p = perfilar(df, familia, units)
    assert col(p, "AVALUO")["unidad"] == "USD"
    assert col(p, "CILINDRAJE")["unidad"] is None  # POR VERIFICAR
    assert col(p, "AVALUO")["numerico"]["media"] == 20.25


def test_determinismo(tabla):
    a, b = perfilado.dumps_determinista(perfilar(tabla)), perfilado.dumps_determinista(perfilar(tabla))
    assert a == b and a.endswith("\n") and not a.endswith("\n\n")


def test_perfil_archivo_grande_sin_muestreo(tmp_path):
    n = 250_000
    ruta = tmp_path / "grande.csv"
    pd.DataFrame({"MONTO": [str(i % 1000) for i in range(n - 1)] + ["99999"],
                  "RELLENO": [f"texto de relleno {i:07d}" for i in range(n)]}).to_csv(ruta, index=False)
    assert ruta.stat().st_size > 5_000_000
    p = perfilar(pd.read_csv(ruta, dtype=str), {**FAMILIA, "columnas_codigo": [], "tipos_forzados": {}})
    assert p["n_filas"] == n
    assert col(p, "MONTO")["numerico"]["max"] == 99999


def test_cargar_perfil_y_columna(tabla, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "configs").mkdir()
    shutil.copy(FIXTURES / "FIXTURE_sources.yaml", tmp_path / "configs" / "sources.yaml")
    p = perfilar(tabla)
    ruta = perfilado.ruta_perfil("familia_demo", "demo_2025")
    assert ruta == Path("data/profiles/familia_demo/demo_2025.json")
    ruta.parent.mkdir(parents=True)
    ruta.write_text(perfilado.dumps_determinista(p), encoding="utf-8", newline="\n")
    assert perfilado.cargar_perfil("familia_demo", "demo_2025") == p
    assert perfilado.cargar_perfil("familia_demo") == p  # archivo principal de sources
    with pytest.raises(KeyError, match="NO_EXISTE"):
        perfilado.columna_perfil(p, "NO_EXISTE")
