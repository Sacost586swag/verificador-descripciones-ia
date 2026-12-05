import json
from datetime import date
import shutil
from pathlib import Path

import pandas as pd
import yaml

from ia5.cli import main
from ia5.descarga import RUTA_MANIFIESTO, ruta_raw
from ia5.muestreo import ruta_muestra
from ia5.perfilado import columna_perfil, ruta_perfil

FIXTURES = Path(__file__).parent / "fixtures"
FAMILIA, ARCHIVO = "familia_demo", "demo_2025"
FECHA, AVALUO = "FECHA_COMPRA_DD_MM_AAAA", "AVALUO"
RESUMEN = Path("data/profiles/resumen_corpus.json")


def _entorno(tmp_path, monkeypatch, fecha_verificacion=date(2026, 12, 4)):
    monkeypatch.chdir(tmp_path)
    cfg = yaml.safe_load((FIXTURES / "FIXTURE_sources.yaml").read_text(encoding="utf-8"))
    fam = cfg["familias"][0]
    fam.update(columnas_excluidas=[], alias_columnas={}, columnas_codigo=["CANTON"], tipos_forzados={},
               columna_temporal_principal=FECHA, fecha_verificacion=fecha_verificacion)
    fam["archivos"][0].update(descarga="manual", formato_fecha={FECHA: "DD/MM/AAAA"},
                              columnas_decimales={AVALUO: {"decimal": ",", "miles": None}})
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "sources.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    destino = ruta_raw(FAMILIA, ARCHIVO)
    destino.parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "FIXTURE_vehiculos.csv", destino)
    assert main(["normalize", "--familia", FAMILIA]) == 0


def _perfil():
    return json.loads(ruta_perfil(FAMILIA, ARCHIVO).read_text(encoding="utf-8"))


def test_profile_escribe(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    assert main(["profile", "--familia", FAMILIA]) == 0
    assert "units.yaml" in capsys.readouterr().err  # sin units.yaml: aviso, ninguna unidad confirmada
    perfil = _perfil()
    assert perfil["n_filas"] == 25 and perfil["sha256_origen"] == json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))[0]["sha256"]
    assert all(c["unidad"] is None for c in perfil["columnas"])
    muestra = ruta_muestra(FAMILIA, ARCHIVO).read_bytes().decode("utf-8")
    assert muestra.splitlines()[0] == f"{FECHA},{AVALUO},CANTON,MARCA"
    assert len(pd.read_csv(ruta_muestra(FAMILIA, ARCHIVO), dtype=str)) == 20
    assert "RUC" not in muestra and not list(ruta_perfil(FAMILIA, ARCHIVO).parent.glob("*.part"))
    antes, antes_m = ruta_perfil(FAMILIA, ARCHIVO).read_bytes(), ruta_muestra(FAMILIA, ARCHIVO).read_bytes()
    assert main(["profile", "--familia", FAMILIA]) == 0
    assert ruta_perfil(FAMILIA, ARCHIVO).read_bytes() == antes and ruta_muestra(FAMILIA, ARCHIVO).read_bytes() == antes_m


def test_codigo_conserva_ceros(tmp_path, monkeypatch):
    _entorno(tmp_path, monkeypatch)
    assert main(["profile", "--familia", FAMILIA]) == 0
    canton = columna_perfil(_perfil(), "CANTON")
    assert canton["es_codigo"] is True and canton["numerico"] is None
    assert "0101" in {v["valor"] for v in canton["valores_unicos"]}


def test_sin_fuga_de_excluidas(tmp_path, monkeypatch):
    _entorno(tmp_path, monkeypatch)
    assert main(["profile", "--familia", FAMILIA]) == 0
    assert "1790" not in ruta_perfil(FAMILIA, ARCHIVO).read_text(encoding="utf-8")
    assert "1790" not in ruta_muestra(FAMILIA, ARCHIVO).read_text(encoding="utf-8")
    assert "RUC" not in [c["clave"] for c in _perfil()["columnas"]]


def test_licencia_fuera(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    assert main(["profile", "--resumen"]) == 0
    assert "fuera del corpus: familia_pendiente: licencia POR VERIFICAR" in capsys.readouterr().out
    assert not Path("data/profiles/familia_pendiente").exists()
    r = json.loads(RESUMEN.read_text(encoding="utf-8"))
    assert r["n_familias"] == 1 and r["por_familia"] == {FAMILIA: 4}
    assert any("familia_pendiente" in a and "POR VERIFICAR" in a for a in r["advertencias"])


def test_fecha_verificacion_pendiente(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch, fecha_verificacion=None)
    assert main(["profile", "--resumen"]) == 0
    assert ruta_perfil(FAMILIA, ARCHIVO).exists()
    assert "licencia sin confirmar por una persona" in capsys.readouterr().out


def test_errores(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    assert main(["profile", "--familia", "catastro_ruc_provincia"]) == 2
    assert main(["profile", "--familia", "familia_pendiente"]) == 1
    assert main(["profile", "--familia", FAMILIA, "--resumen"]) == 1
    capsys.readouterr()
    RUTA_MANIFIESTO.unlink()
    assert main(["profile", "--familia", FAMILIA]) == 1
    assert "manifiesto" in capsys.readouterr().err


def test_muestra_descarta_dato_personal_embebido(tmp_path, monkeypatch, capsys):
    from ia5.normalizacion import ruta_procesado
    _entorno(tmp_path, monkeypatch)
    ruta = ruta_procesado(FAMILIA, ARCHIVO)
    df = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    df.loc[:9, "MARCA"] = "FIXTURE_ oferente RUC 0912345678001 y persona@ejemplo.test"
    df.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    capsys.readouterr()
    assert main(["profile", "--familia", FAMILIA]) == 0
    err = capsys.readouterr().err
    texto = ruta_muestra(FAMILIA, ARCHIVO).read_text(encoding="utf-8")
    assert "0912345678001" not in texto and "@" not in texto
    assert "descartadas por dato personal" in err and "0912345678001" not in err
    assert len(pd.read_csv(ruta_muestra(FAMILIA, ARCHIVO), dtype=str)) < 20


def test_profile_aborta_si_procesado_conserva_columna_ahora_excluida(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    ruta = Path("configs/sources.yaml")
    cfg = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    cfg["familias"][0]["columnas_excluidas"] = ["MARCA"]  # la persona excluye MARCA tras normalizar
    ruta.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    capsys.readouterr()
    assert main(["profile", "--familia", FAMILIA]) == 1
    salida = capsys.readouterr()
    assert f"normalize --familia {FAMILIA}" in salida.err and "MARCA" in salida.err
    assert not ruta_perfil(FAMILIA, ARCHIVO).exists() and not ruta_muestra(FAMILIA, ARCHIVO).exists()


def test_profile_aborta_si_patron_global_actual_alcanza_columna_procesada(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    ruta = Path("configs/sources.yaml")
    cfg = yaml.safe_load(ruta.read_text(encoding="utf-8"))
    cfg["patrones_nombre_sensible"] = ["marca"]
    ruta.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert main(["profile", "--familia", FAMILIA]) == 1
    assert f"normalize --familia {FAMILIA}" in capsys.readouterr().err
    assert not ruta_perfil(FAMILIA, ARCHIVO).exists()


def test_profile_aborta_si_procesado_no_es_del_sha_del_manifiesto(tmp_path, monkeypatch, capsys):
    _entorno(tmp_path, monkeypatch)
    manifiesto = json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))
    manifiesto[0]["sha256"] = "0" * 64  # el crudo cambió después de normalizar
    RUTA_MANIFIESTO.write_text(json.dumps(manifiesto), encoding="utf-8")
    assert main(["profile", "--familia", FAMILIA]) == 1
    assert f"normalize --familia {FAMILIA}" in capsys.readouterr().err
    assert not ruta_perfil(FAMILIA, ARCHIVO).exists()
