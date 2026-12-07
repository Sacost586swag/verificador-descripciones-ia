import json
from pathlib import Path

import pandas as pd

from ia5.anotacion import (
    COLUMNAS_CLAVE, COLUMNAS_HOJA, armar_clave, armar_hoja, resumen_perfil_verdad, seleccionar_doble,
)
from ia5.cli import main
from ia5.registro import leer_descripciones

FIXTURES = Path(__file__).parent / "fixtures"
ANOT = Path("data/annotations")


def descripciones():
    return leer_descripciones(FIXTURES / "FIXTURE_descripciones.jsonl")


# --- hoja ciega (T03-15)
def test_hoja_columnas_permitidas(perfil):
    descs = descripciones()
    clave = armar_clave(descs)
    perfiles = {(d["familia_id"], d["archivo_id"]): perfil for d in descs}
    hoja = armar_hoja(clave, descs, perfiles, list(clave["id_item"]))
    assert list(hoja.columns) == list(COLUMNAS_HOJA)
    assert set(hoja.columns) & {"modelo_alias", "modelo_id", "condicion", "veredicto", "resultados"} == set()
    assert not any(c.startswith("x_") for c in hoja.columns)
    assert (hoja["etiqueta"] == "").all() and (hoja["anotador"] == "").all() and (hoja["descripcion"] != "").all()


def test_hoja_barajado_reproducible():
    descs = descripciones()
    a, b = armar_clave(descs), armar_clave(descs)
    assert list(a["id_descripcion"]) == list(b["id_descripcion"]) != [d["id_descripcion"] for d in descs]
    assert list(a["id_item"]) == [f"item_{k:04d}" for k in range(1, 11)] and list(a.columns) == list(COLUMNAS_CLAVE)


def test_hoja_doble_20():
    descs = descripciones()
    clave = armar_clave(descs)
    doble = seleccionar_doble(clave, descs)
    assert len(doble) == 2 and doble == seleccionar_doble(clave, descs)
    familia = {r["id_descripcion"]: r["familia_id"] for r in descs}
    por_item = dict(zip(clave["id_item"], clave["id_descripcion"]))
    assert len({familia[por_item[i]] for i in doble}) == 2


def test_hoja_doble_solo_analisis():
    descs = [{**d, "analisis": d["piloto"]} for d in descripciones()]  # solo 3 con analisis
    clave = armar_clave(descs)
    doble = seleccionar_doble(clave, descs)
    assert len(doble) == 1  # ceil(0,2 * 3)
    por_item = dict(zip(clave["id_item"], clave["id_descripcion"]))
    assert {d["id_descripcion"] for d in descs if d["analisis"]} >= {por_item[i] for i in doble}


def test_hoja_resumen_perfil(perfil):
    r = resumen_perfil_verdad(perfil, "PRECIO_USD")
    for esperado in ("82000", "4500", "USD", "Columna temporal principal FECHA_REGISTRO: 2024-01-03 a 2024-12-28"):
        assert esperado in r
    assert "FIXTURE prompt" not in r
    assert "GASOLINA" in resumen_perfil_verdad(perfil, "COMBUSTIBLE") and "31.6" in resumen_perfil_verdad(perfil, "COLOR_2")
    assert "incompleta" in resumen_perfil_verdad(perfil, "COLOR_2")


def test_hoja_clave_aparte(corpus_tmp):
    assert main(["annotation-sheet", "--anotador", "A"]) == 0
    clave = pd.read_csv(ANOT / "clave_anotacion.csv", dtype=str, keep_default_na=False)
    assert list(clave.columns) == list(COLUMNAS_CLAVE) and len(clave) == 10
    hoja = pd.read_csv(ANOT / "hojas" / "A.csv", dtype=str, keep_default_na=False)
    assert list(hoja.columns) == list(COLUMNAS_HOJA) and len(hoja) == 10
    texto = (ANOT / "hojas" / "A.csv").read_text(encoding="utf-8")
    assert not any(i in texto for i in clave["id_descripcion"])
    doble = json.loads((ANOT / "doble.json").read_text(encoding="utf-8"))
    assert doble["semilla"] == 42 and len(doble["id_items"]) == 2 and set(doble) == {"semilla", "fecha_utc", "id_items"}


def test_hoja_piloto(corpus_tmp):
    assert main(["annotation-sheet", "--anotador", "P", "--piloto"]) == 0
    assert len(pd.read_csv(ANOT / "hojas" / "P.csv")) == 3


def test_hoja_no_sobrescribe(corpus_tmp):
    assert main(["annotation-sheet", "--anotador", "A"]) == 0
    hoja_a, clave, doble = (ANOT / "hojas" / "A.csv").read_bytes(), (ANOT / "clave_anotacion.csv").read_bytes(), (ANOT / "doble.json").read_bytes()
    assert main(["annotation-sheet", "--anotador", "A"]) == 1
    assert (ANOT / "hojas" / "A.csv").read_bytes() == hoja_a and (ANOT / "clave_anotacion.csv").read_bytes() == clave
    assert main(["annotation-sheet", "--anotador", "B", "--doble"]) == 0
    assert (ANOT / "clave_anotacion.csv").read_bytes() == clave and (ANOT / "doble.json").read_bytes() == doble
    b = pd.read_csv(ANOT / "hojas" / "B.csv", dtype=str)
    assert sorted(b["id_item"]) == sorted(json.loads(doble)["id_items"])


def test_hoja_sin_descripciones_no_crea_nada(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["annotation-sheet", "--anotador", "A"]) == 1
    assert not (tmp_path / "data").exists() and "descripciones" in capsys.readouterr().err


def test_hoja_anotador_invalido(corpus_tmp):
    assert main(["annotation-sheet", "--anotador", "../x"]) == 1 and not ANOT.exists()
