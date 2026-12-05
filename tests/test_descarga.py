import hashlib
import io
import json
import shutil
import urllib.error
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from ia5.cli import main
from ia5.descarga import (
    RUTA_MANIFIESTO,
    ErrorDescarga,
    FuenteExcluida,
    descargar,
    registrar_manifiesto,
    ruta_raw,
)

FIXTURE = Path(__file__).parent / "fixtures" / "FIXTURE_sources.yaml"
CONTENIDO = "FECHA;VALOR\n01/03/2023;1234,50\n".encode("latin-1")
ESPERAS = (0, 0, 0)


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))
    (tmp_path / "origen.csv").write_bytes(CONTENIDO)
    cfg["familias"][0]["archivos"][0]["url"] = (tmp_path / "origen.csv").as_uri()
    return cfg


def _manifiesto():
    return json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))


def _sin_red(*args, **kwargs):
    raise AssertionError("urlopen no debe llamarse")


def test_descarga_y_manifiesto(cfg):
    entradas = descargar(cfg, "familia_demo", esperas=ESPERAS)
    destino = ruta_raw("familia_demo", "demo_2025")
    assert destino == Path("data/raw/familia_demo/demo_2025.csv")
    assert destino.read_bytes() == CONTENIDO
    assert _manifiesto() == entradas
    (e,) = entradas
    assert e["familia_id"] == "familia_demo" and e["archivo_id"] == "demo_2025"
    assert e["url"] == cfg["familias"][0]["archivos"][0]["url"]
    assert e["bytes"] == len(CONTENIDO) == destino.stat().st_size
    assert e["sha256"] == hashlib.sha256(CONTENIDO).hexdigest()
    assert e["codificacion"] == "latin-1"
    assert datetime.fromisoformat(e["fecha_utc"].replace("Z", "+00:00")).utcoffset().total_seconds() == 0
    assert list(destino.parent.iterdir()) == [destino]  # sin temporales


def test_excluida_no_toca_red(cfg, monkeypatch, tmp_path):
    monkeypatch.setattr("urllib.request.urlopen", _sin_red)
    with pytest.raises(FuenteExcluida):
        descargar(cfg, "empresas_fantasmas")
    (tmp_path / "configs").mkdir()
    shutil.copy(FIXTURE, tmp_path / "configs" / "sources.yaml")
    assert main(["download", "--familia", "empresas_fantasmas"]) == 2
    assert not Path("data").exists()


def test_todas_omite_excluidas_y_manual(cfg, monkeypatch):
    llamadas = []
    monkeypatch.setattr("urllib.request.urlopen", lambda url, **kw: llamadas.append(url) or io.BytesIO(CONTENIDO))
    entradas = descargar(cfg, esperas=ESPERAS)
    assert [e["archivo_id"] for e in entradas] == ["demo_2025"]
    assert len(llamadas) == 1


def test_reintentos(cfg, monkeypatch):
    llamadas = []

    def falla_dos_veces(url, **kw):
        llamadas.append(url)
        if len(llamadas) < 3:
            raise urllib.error.URLError("caido")
        return io.BytesIO(CONTENIDO)

    monkeypatch.setattr("urllib.request.urlopen", falla_dos_veces)
    assert len(descargar(cfg, "familia_demo", esperas=ESPERAS)) == 1
    assert len(llamadas) == 3

    RUTA_MANIFIESTO.unlink()
    shutil.rmtree("data/raw")
    llamadas.clear()

    def siempre_falla(url, **kw):
        llamadas.append(url)
        raise urllib.error.URLError("caido")

    monkeypatch.setattr("urllib.request.urlopen", siempre_falla)
    with pytest.raises(ErrorDescarga):
        descargar(cfg, "familia_demo", esperas=ESPERAS)
    assert len(llamadas) == 4
    assert not RUTA_MANIFIESTO.exists()
    assert not any(Path("data/raw").rglob("*.csv*"))


def test_manual_se_omite(cfg, monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", _sin_red)
    cfg["familias"][0]["archivos"][0]["descarga"] = "manual"
    assert descargar(cfg, "familia_demo", esperas=ESPERAS) == []
    assert not RUTA_MANIFIESTO.exists()


def test_sha_distinto(cfg, capsys, tmp_path):
    archivo = cfg["familias"][0]["archivos"][0]
    primero = descargar(cfg, "familia_demo", esperas=ESPERAS)[0]["sha256"]
    manifiesto_antes = RUTA_MANIFIESTO.read_text(encoding="utf-8")
    nuevo = b"FECHA;VALOR\n02/03/2023;1,00\n"
    (tmp_path / "origen.csv").write_bytes(nuevo)
    archivo["sha256_esperado"] = primero
    capsys.readouterr()

    assert descargar(cfg, "familia_demo", esperas=ESPERAS) == []
    salida = capsys.readouterr()
    err = salida.err
    assert "sin cambios: familia_demo/demo_2025" in salida.out
    assert primero in err and hashlib.sha256(nuevo).hexdigest() in err
    assert RUTA_MANIFIESTO.read_text(encoding="utf-8") == manifiesto_antes
    assert ruta_raw("familia_demo", "demo_2025").read_bytes() == CONTENIDO
    assert list(ruta_raw("familia_demo", "demo_2025").parent.iterdir()) == [ruta_raw("familia_demo", "demo_2025")]

    (e,) = descargar(cfg, "familia_demo", aceptar_cambio=True, esperas=ESPERAS)
    assert e["sha256"] == hashlib.sha256(nuevo).hexdigest()
    assert "sha256_esperado" not in e
    assert _manifiesto() == [e]
    assert ruta_raw("familia_demo", "demo_2025").read_bytes() == nuevo


def test_registrar_manifiesto_ordena_y_compara_previo(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def entrada(f, a, sha):
        return {"familia_id": f, "archivo_id": a, "url": "u", "fecha_utc": "2026-12-04T00:00:00+00:00",
                "bytes": 1, "sha256": sha, "codificacion": "utf-8"}

    assert registrar_manifiesto(entrada("b", "x", "1"))
    assert registrar_manifiesto(entrada("a", "z", "2"))
    assert registrar_manifiesto(entrada("a", "y", "3"))
    assert [(e["familia_id"], e["archivo_id"]) for e in _manifiesto()] == [("a", "y"), ("a", "z"), ("b", "x")]
    assert registrar_manifiesto(entrada("a", "y", "3"))  # mismo SHA: actualiza
    assert not registrar_manifiesto(entrada("a", "y", "9"))
    err = capsys.readouterr().err
    assert "3" in err and "9" in err
    assert next(e for e in _manifiesto() if e["archivo_id"] == "y")["sha256"] == "3"
    assert registrar_manifiesto(entrada("a", "y", "9"), aceptar_cambio=True)
    assert next(e for e in _manifiesto() if e["archivo_id"] == "y")["sha256"] == "9"


def test_cli_download_ok_y_error(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "sources.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")
    assert main(["download", "--familia", "familia_demo"]) == 0
    assert ruta_raw("familia_demo", "demo_2025").exists()
    assert main(["download", "--familia", "no_existe"]) == 1
    (tmp_path / "origen.csv").unlink()
    ruta_raw("familia_demo", "demo_2025").unlink()
    RUTA_MANIFIESTO.unlink()
    assert main(["download", "--familia", "familia_demo"]) == 1


def test_un_fallo_no_aborta_el_resto(cfg, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    base = cfg["familias"][0]["archivos"][0]
    roto = {**base, "archivo_id": "demo_2024", "url": (tmp_path / "no_existe.csv").as_uri()}
    cfg["familias"][0]["archivos"].insert(0, roto)
    (tmp_path / "configs").mkdir()
    (tmp_path / "configs" / "sources.yaml").write_text(yaml.safe_dump(cfg), encoding="utf-8")

    assert main(["download", "--familia", "familia_demo"]) == 1
    salida = capsys.readouterr()
    assert "demo_2024" in salida.err and "no_existe.csv" in salida.err
    assert str(ruta_raw("familia_demo", "demo_2024")).replace("\\", "/") in salida.err.replace("\\", "/")
    assert "descargado: familia_demo/demo_2025" in salida.out
    assert [e["archivo_id"] for e in _manifiesto()] == ["demo_2025"]
    assert ruta_raw("familia_demo", "demo_2025").read_bytes() == CONTENIDO


def test_todas_avisa_excluidas(cfg, capsys):
    descargar(cfg, esperas=ESPERAS)
    assert "excluida: empresas_fantasmas omitida" in capsys.readouterr().err


def test_manifiesto_se_escribe_con_lf(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    registrar_manifiesto({"familia_id": "a", "archivo_id": "x", "url": "u", "fecha_utc": "2026-12-04T00:00:00+00:00",
                          "bytes": 1, "sha256": "1", "codificacion": "utf-8"})
    assert b"\r" not in RUTA_MANIFIESTO.read_bytes()
