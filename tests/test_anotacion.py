import json
from pathlib import Path

import pandas as pd
import pytest

from ia5.anotacion import (
    COLUMNAS_CLAVE, COLUMNAS_HOJA, armar_clave, armar_hoja, guardar_fila_atomica, kappa_cohen, leer_hoja,
    faltantes_etiqueta, resumen_perfil_verdad, seleccionar_doble, validar_fila,
)
from ia5.catalogo import COLUMNAS_ERR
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


# --- validación, kappa y guardado atómico (T03-17)
CERO = {c: "0" for c in ("err_RANGO_FECHAS", "err_UNIDADES", "err_VALOR_INEXISTENTE", "err_TIPO_COLUMNA", "err_CIFRAS",
                         "otro_error", "no_verificable", "duda")}


def fila_ok(**cambios):
    return {**{c: "" for c in COLUMNAS_HOJA}, "id_item": "item_0002", "familia_id": "F", "columna": "C", "descripcion": "d",
            "perfil_verdad": "p", **CERO, "etiqueta": "sin_error", "anotador": "ana", "fecha_anotacion": "2026-12-06", **cambios}


def test_kappa_acuerdo_total():
    assert kappa_cohen([1, 1, 0, 0], [1, 1, 0, 0]) == 1.0


def test_kappa_azar():
    assert kappa_cohen([1, 0, 1, 0], [1, 1, 0, 0]) == 0.0


def test_kappa_conocido():
    a, b = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0], [1, 1, 0, 0, 0, 0, 0, 0, 0, 1]
    assert kappa_cohen(a, b) == pytest.approx(0.22 / 0.42)


def test_kappa_indefinido_y_longitudes():
    assert kappa_cohen([0, 0, 0], [0, 0, 0]) is None and kappa_cohen([], []) is None
    with pytest.raises(ValueError):
        kappa_cohen([1], [1, 0])


def test_validacion_fila_correcta():
    assert validar_fila(fila_ok()) == []
    assert validar_fila(fila_ok(err_CIFRAS="1", etiqueta="con_error", fragmento_error="85 mil")) == []
    assert validar_fila(fila_ok(otro_error="1", etiqueta="con_error")) == []


def test_validacion_incoherente():
    errores = validar_fila(fila_ok(err_CIFRAS="1"))
    assert len(errores) == 1 and "etiqueta" in errores[0]
    assert any("etiqueta" in e for e in validar_fila(fila_ok(etiqueta="con_error")))


def test_validacion_valor_fuera_de_dominio():
    assert any("err_UNIDADES" in e for e in validar_fila(fila_ok(err_UNIDADES="2")))
    assert any("etiqueta" in e for e in validar_fila(fila_ok(etiqueta="quizas")))
    assert any("anotador" in e for e in validar_fila(fila_ok(anotador=" ")))
    assert any("fecha_anotacion" in e for e in validar_fila(fila_ok(fecha_anotacion="06/12/2026")))
    assert any("duda" in e for e in validar_fila(fila_ok(duda="")))


def escribir_hoja(ruta, n=3, sep=",", bom=False):
    filas = [{**{c: "" for c in COLUMNAS_HOJA}, "id_item": f"item_{k:04d}", "familia_id": "F", "columna": "C",
              "descripcion": f"Descripción «{k}», con coma;\ny salto", "perfil_verdad": "p"} for k in range(1, n + 1)]
    pd.DataFrame(filas, columns=list(COLUMNAS_HOJA)).to_csv(ruta, index=False, sep=sep, encoding="utf-8-sig" if bom else "utf-8",
                                                            lineterminator="\r\n" if bom else "\n")


def test_validacion_hoja_excel(tmp_path):
    escribir_hoja(tmp_path / "a.csv")
    escribir_hoja(tmp_path / "b.csv", sep=";", bom=True)
    a, b = leer_hoja(tmp_path / "a.csv"), leer_hoja(tmp_path / "b.csv")
    assert list(a.columns) == list(COLUMNAS_HOJA) and len(a) == 3
    assert a.equals(b)


def test_validacion_cabecera_ajena_aborta(tmp_path):
    (tmp_path / "x.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="x.csv"):
        leer_hoja(tmp_path / "x.csv")


def test_guardar_fila_atomica(tmp_path):
    ruta = tmp_path / "A.csv"
    escribir_hoja(ruta)
    antes = leer_hoja(ruta)
    base = {**antes.loc[1].to_dict(), **CERO, "anotador": "ana", "fecha_anotacion": "2026-12-06", "etiqueta": "sin_error"}
    guardar_fila_atomica(ruta, {**base, "err_CIFRAS": "1", "etiqueta": "con_error", "fragmento_error": "85 mil"})
    despues = leer_hoja(ruta)
    assert despues.loc[1, "etiqueta"] == "con_error" and despues.loc[1, "err_CIFRAS"] == "1"
    assert despues.drop(index=1).equals(antes.drop(index=1)) and list(despues["id_item"]) == list(antes["id_item"])
    bytes_antes = ruta.read_bytes()
    with pytest.raises(ValueError, match="err_UNIDADES"):
        guardar_fila_atomica(ruta, {**base, "err_UNIDADES": "2"})
    with pytest.raises(ValueError, match="item_9999"):
        guardar_fila_atomica(ruta, {**base, "id_item": "item_9999"})
    with pytest.raises(ValueError, match="descripcion"):
        guardar_fila_atomica(ruta, {**base, "descripcion": "otra"})
    assert ruta.read_bytes() == bytes_antes


# --- merge-annotations (T03-17)

def anotar(anotador, id_item, con_error=False, tipo="err_CIFRAS", **extra):
    """Rellena una fila de una hoja de tmp_path como lo haría una persona (solo en pruebas, datos FIXTURE)."""
    ruta = ANOT / "hojas" / f"{anotador}.csv"
    fila = leer_hoja(ruta).set_index("id_item").loc[id_item].to_dict()
    fila.update(CERO, id_item=id_item, anotador=anotador, fecha_anotacion="2026-12-06", etiqueta="con_error" if con_error else "sin_error",
                fragmento_error="fragmento" if con_error else "", **({tipo: "1"} if con_error else {}))
    guardar_fila_atomica(ruta, {**fila, **extra})


def doble_ids():
    return json.loads((ANOT / "doble.json").read_text(encoding="utf-8"))["id_items"]


@pytest.fixture
def hojas(corpus_tmp):
    """Hoja A completa (10 ítems) y hoja B con los 2 del 20 % doble; ambas con un `con_error` en el primer ítem doble."""
    assert main(["annotation-sheet", "--anotador", "A"]) == 0
    assert main(["annotation-sheet", "--anotador", "B", "--doble"]) == 0
    primero, doble = doble_ids()[0], doble_ids()
    for fila in leer_hoja(ANOT / "hojas" / "A.csv")["id_item"]:
        anotar("A", fila, con_error=fila == primero)
    for fila in doble:
        anotar("B", fila, con_error=fila == primero)
    return doble


def leer_finales():
    return pd.read_csv(ANOT / "anotaciones_finales.csv", dtype=str, keep_default_na=False)


def reporte():
    return json.loads((ANOT / "reporte_acuerdo.json").read_text(encoding="utf-8"))


def test_merge_acuerdo_y_unico(hojas):
    assert main(["merge-annotations"]) == 0
    f = leer_finales()
    assert len(f) == 10 and (f["fuente_etiqueta"] == "acuerdo").sum() == 2 and (f["fuente_etiqueta"] == "unico").sum() == 8
    doble = f[f["doble"] == "1"]
    assert len(doble) == 2 and (doble["n_anotadores"] == "2").all() and (f[f["doble"] == "0"]["n_anotadores"] == "1").all()
    assert sorted(doble["etiqueta_final"]) == ["con_error", "sin_error"] and (f["etiqueta_final"] != "").all()
    r = reporte()
    assert r["kappa_etiqueta"] == 1.0 and r["acuerdo_observado"] == 1.0 and r["n_doble"] == 2
    assert r["matriz_2x2"] == [[1, 0], [0, 1]] and r["kappa_por_tipo"]["CIFRAS"] == 1.0
    assert r["kappa_por_tipo"]["UNIDADES"] == "indefinido" and r["n_pendientes"] == 0 and r["n_sin_etiqueta_final"] == 0
    assert list(f.columns) == [
        "id_descripcion", *COLUMNAS_ERR, "otro_error", "etiqueta_final", "n_anotadores", "doble", "fuente_etiqueta",
        "fragmento_error_final", "notas_resolucion"]


def test_merge_desacuerdo_sin_resolucion(hojas):
    anotar("B", hojas[0], con_error=False)  # A dice con_error
    assert main(["merge-annotations"]) == 0
    des = pd.read_csv(ANOT / "desacuerdos.csv", dtype=str, keep_default_na=False)
    assert len(des) == 1 and des.loc[0, "id_item"] == hojas[0] and des.loc[0, "etiqueta_a"] == "con_error" and des.loc[0, "etiqueta_b"] == "sin_error"
    assert des.loc[0, "anotador_a"] == "A" and des.loc[0, "res_etiqueta"] == ""
    f = leer_finales()
    fila = f[f["id_descripcion"] == des.loc[0, "id_descripcion"]].iloc[0]
    assert fila["etiqueta_final"] == "" and fila["fuente_etiqueta"] == "" and fila["doble"] == "1"
    assert reporte()["n_sin_etiqueta_final"] == 1


def test_merge_conserva_resolucion(hojas):
    anotar("B", hojas[0], con_error=False)
    assert main(["merge-annotations"]) == 0
    ruta = ANOT / "desacuerdos.csv"
    des = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    des.loc[0, [c for c in des.columns if c.startswith("res_")]] = "0"
    des.loc[0, ["res_etiqueta", "res_err_CIFRAS", "resolucion", "notas_resolucion"]] = ["con_error", "1", "consenso A y B", "se confirmó el máximo"]
    des.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    for _ in range(2):  # repetir la fusión no borra lo que escribió una persona
        assert main(["merge-annotations"]) == 0
        nueva = pd.read_csv(ruta, dtype=str, keep_default_na=False)
        assert nueva.loc[0, "resolucion"] == "consenso A y B" and nueva.loc[0, "res_etiqueta"] == "con_error"
        f = leer_finales()
        fila = f[f["id_descripcion"] == nueva.loc[0, "id_descripcion"]].iloc[0]
        assert fila["fuente_etiqueta"] == "resolucion" and fila["etiqueta_final"] == "con_error" and fila["err_CIFRAS"] == "1"
        assert fila["notas_resolucion"] == "se confirmó el máximo" and reporte()["n_sin_etiqueta_final"] == 0


def test_merge_resolucion_incoherente_aborta(hojas, capsys):
    anotar("B", hojas[0], con_error=False)
    assert main(["merge-annotations"]) == 0
    ruta = ANOT / "desacuerdos.csv"
    des = pd.read_csv(ruta, dtype=str, keep_default_na=False)
    des.loc[0, "res_etiqueta"] = "con_error"  # sin res_err_*: incompleta
    des.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    antes = leer_finales().to_csv()
    assert main(["merge-annotations"]) == 1 and "resolución" in capsys.readouterr().err
    assert leer_finales().to_csv() == antes


def test_merge_pendiente_sin_etiqueta(hojas):
    ruta = ANOT / "hojas" / "A.csv"
    hoja = leer_hoja(ruta)
    sin_doble = next(i for i in hoja["id_item"] if i not in hojas)
    hoja.loc[hoja["id_item"] == sin_doble, [*CERO, "etiqueta", "fragmento_error", "anotador", "fecha_anotacion"]] = ""
    hoja.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    assert main(["merge-annotations"]) == 0
    f = leer_finales()
    pendiente = f[f["id_descripcion"] == pd.read_csv(ANOT / "clave_anotacion.csv", dtype=str).set_index("id_item").loc[sin_doble, "id_descripcion"]]
    assert pendiente["etiqueta_final"].iloc[0] == "" and pendiente["n_anotadores"].iloc[0] == "0"
    assert reporte()["n_pendientes"] == 1 and reporte()["n_sin_etiqueta_final"] == 1


def test_merge_kappa_indefinido_json(hojas):
    anotar("A", hojas[0], con_error=False)
    anotar("B", hojas[0], con_error=False)
    assert main(["merge-annotations"]) == 0
    texto = (ANOT / "reporte_acuerdo.json").read_text(encoding="utf-8")
    assert '"kappa_etiqueta": "indefinido"' in texto and reporte()["acuerdo_observado"] == 1.0


def test_merge_id_desconocido_aborta(hojas, capsys):
    ruta = ANOT / "hojas" / "A.csv"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("item_0002", "item_9999", 1), encoding="utf-8")
    assert main(["merge-annotations"]) == 1
    err = capsys.readouterr().err
    assert "item_9999" in err and "fila" in err
    assert not (ANOT / "anotaciones_finales.csv").exists() and not (ANOT / "desacuerdos.csv").exists()


def test_merge_validacion_aborta_con_fila_y_columna(hojas, capsys):
    anotar("A", hojas[0], con_error=True)
    ruta = ANOT / "hojas" / "A.csv"
    hoja = leer_hoja(ruta)
    hoja.loc[hoja["id_item"] == hojas[0], "err_UNIDADES"] = "2"
    hoja.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    assert main(["merge-annotations"]) == 1
    err = capsys.readouterr().err
    assert "err_UNIDADES" in err and "fila" in err and hojas[0] in err and not (ANOT / "anotaciones_finales.csv").exists()


def test_merge_columna_fija_modificada(hojas, capsys):
    ruta = ANOT / "hojas" / "A.csv"
    hoja = leer_hoja(ruta)
    hoja.loc[0, "descripcion"] = "Texto editado a mano"
    hoja.to_csv(ruta, index=False, encoding="utf-8", lineterminator="\n")
    assert main(["merge-annotations"]) == 1
    assert "descripcion" in capsys.readouterr().err and not (ANOT / "anotaciones_finales.csv").exists()


def test_merge_piloto(corpus_tmp):
    assert main(["annotation-sheet", "--anotador", "P", "--piloto"]) == 0
    items = list(leer_hoja(ANOT / "hojas" / "P.csv")["id_item"])
    clave = pd.read_csv(ANOT / "clave_anotacion.csv", dtype=str).set_index("id_item")
    modelos = [clave.loc[i, "modelo_alias"] for i in items]
    assert set(modelos) == {"m1", "m2"}
    elegidos = [next(i for i in items if clave.loc[i, "modelo_alias"] == m) for m in ("m1", "m2")]  # el tercero queda pendiente
    for i in elegidos:
        anotar("P", i, con_error=clave.loc[i, "modelo_alias"] == "m1")
    assert main(["merge-annotations", "--piloto"]) == 0
    r = json.loads((ANOT / "resumen_piloto.json").read_text(encoding="utf-8"))
    assert r["n_items"] == 2 and r["n_pendientes"] == 1 and r["tasa_con_error"] == pytest.approx(0.5)
    assert r["por_modelo"] == {"m1": {"n": 1, "tasa_con_error": 1.0}, "m2": {"n": 1, "tasa_con_error": 0.0}}
    assert not (ANOT / "anotaciones_finales.csv").exists()


def test_faltantes_etiqueta():
    finales = pd.DataFrame({"id_descripcion": ["a", "b", "c"], "etiqueta_final": ["con_error", "", "sin_error"]})
    assert faltantes_etiqueta(["a", "b", "c", "d"], finales) == ["b", "d"]
