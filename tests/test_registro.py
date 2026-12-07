import os

import pytest

from ia5.registro import (
    CAMPOS_DESCRIPCION, ErrorRegistro, anadir_descripcion, descripciones_analisis, id_descripcion,
    leer_descripciones, reescribir_descripciones, ultimo_por_id, validar_descripcion,
)


def reg(columna="MARCA", modelo="claude", condicion="con_perfil", estado="ok", **extra):
    r = {
        "id_descripcion": id_descripcion("fam", "arch", columna, modelo, condicion),
        "familia_id": "fam", "archivo_id": "arch", "columna": columna, "nombre_original": columna.title(),
        "modelo_alias": modelo, "modelo_id": "m", "modelo_version": None, "proveedor": None,
        "temperatura_solicitada": None, "temperatura_efectiva": None, "condicion": condicion,
        "description_words": 100, "prompt": "p", "system_message": "s", "descripcion": "FIXTURE texto",
        "estado": estado, "mensaje_error": None, "intentos": 1, "fecha_utc": "2026-01-01T00:00:00+00:00",
        "autoddg_commit": "f286ac6", "autoddg_muestreo": False, "semilla_muestra": 42, "piloto": False,
        "analisis": True, "datos_origen": "fixture",
    }
    return {**r, **extra}


def test_id_estable():
    a = id_descripcion("f", "a", "C", "claude", "con_perfil")
    assert a == id_descripcion("f", "a", "C", "claude", "con_perfil")
    assert len(a) == 16 and int(a, 16) >= 0
    assert a != id_descripcion("f", "a", "C", "claude", "sin_perfil")


def test_esquema():
    assert validar_descripcion(reg()) == []
    sin_prompt = {k: v for k, v in reg().items() if k != "prompt"}
    assert any("prompt" in e for e in validar_descripcion(sin_prompt))
    assert any("estado" in e for e in validar_descripcion(reg(estado="raro")))
    assert set(CAMPOS_DESCRIPCION) == set(reg())


def test_anadir_y_leer(tmp_path):
    ruta = tmp_path / "d.jsonl"
    a, b = reg("A"), reg("B")
    anadir_descripcion(a, ruta)
    anadir_descripcion(b, ruta)
    assert leer_descripciones(ruta) == [a, b]
    assert ruta.read_bytes().endswith(b"\n")
    assert leer_descripciones(tmp_path / "no_existe.jsonl") == []


def test_anadir_invalido_no_escribe(tmp_path):
    ruta = tmp_path / "d.jsonl"
    with pytest.raises(ErrorRegistro) as e:
        anadir_descripcion(reg(estado="raro"), ruta)
    assert e.value.linea == 0 and "estado" in str(e.value)
    assert not ruta.exists()


def test_linea_corrupta(tmp_path):
    ruta = tmp_path / "d.jsonl"
    anadir_descripcion(reg("A"), ruta)
    anadir_descripcion(reg("B"), ruta)
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    ruta.write_text(lineas[0] + "\n" + lineas[1][:30] + "\n", encoding="utf-8")
    with pytest.raises(ErrorRegistro) as e:
        leer_descripciones(ruta)
    assert e.value.linea == 2


def test_ultima_linea_gana(tmp_path):
    ruta = tmp_path / "d.jsonl"
    anadir_descripcion(reg(estado="fallo", mensaje_error="x", descripcion=""), ruta)
    anadir_descripcion(reg(estado="ok"), ruta)
    r = reg()
    assert ultimo_por_id(leer_descripciones(ruta))[r["id_descripcion"]]["estado"] == "ok"
    assert len(descripciones_analisis(ruta)) == 1


def test_analisis_excluye_no_ok_y_analisis_false(tmp_path):
    ruta = tmp_path / "d.jsonl"
    anadir_descripcion(reg("A", estado="fallo", descripcion="", mensaje_error="x"), ruta)
    anadir_descripcion(reg("B", analisis=False), ruta)
    anadir_descripcion(reg("C"), ruta)
    assert [r["columna"] for r in descripciones_analisis(ruta)] == ["C"]


def test_reescribir_atomico(tmp_path, monkeypatch):
    ruta = tmp_path / "d.jsonl"
    anadir_descripcion(reg("A"), ruta)
    antes = ruta.read_bytes()

    def falla(*a, **k):
        raise OSError("disco lleno")

    monkeypatch.setattr(os, "replace", falla)
    with pytest.raises(OSError):
        reescribir_descripciones([reg("B")], ruta)
    assert ruta.read_bytes() == antes
    assert [p.name for p in tmp_path.iterdir()] == ["d.jsonl"]  # sin temporales
    monkeypatch.undo()
    reescribir_descripciones([reg("B")], ruta)
    assert [r["columna"] for r in leer_descripciones(ruta)] == ["B"]
