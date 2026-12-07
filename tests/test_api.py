"""API local (spec 05). Sin red ni claves: los modelos y los servicios externos se sustituyen por dobles FIXTURE."""
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

import ia5.api.rutas.metricas as ruta_metricas
import ia5.prediccion as pred
from ia5.anotacion import COLUMNAS_HOJA, _escribir_csv
from ia5.api import almacen
from ia5.api.app import crear_app
from ia5.api.rutas.anotacion import CLAVES_ITEM
from tests.conftest import D_ERR, D_OK, RAIZ

CSV = ("FECHA;PRECIO;COMBUSTIBLE\n01/03/2023;1234,50;GASOLINA\n15/03/2023;2000,00;DIESEL\n20/04/2023;3500,25;GASOLINA\n").encode()
ID_CORPUS = "corpus:FIXTURE_matriculas:FIXTURE_2024"


@pytest.fixture
def cliente(corpus_tmp):
    return TestClient(crear_app(), raise_server_exceptions=False)


def _subir(c, datos=CSV, **campos):
    return c.post("/api/perfil", files={"archivo": ("t.csv", datos, "text/csv")}, data=campos)


class PipeFalso:
    classes_ = [0, 1]

    def predict_proba(self, X):
        return np.tile([0.2, 0.8], (len(X), 1))


# --- salud -----------------------------------------------------------------------------------------------------
def test_salud_sin_modelos_ni_metricas(cliente):
    r = cliente.get("/api/salud").json()
    assert r["modelos"] == ["reglas"] and r["hay_metricas"] is False and isinstance(r["generacion_disponible"], bool)
    assert r["datos_origen"] == "fixture"  # las descripciones de corpus_tmp son FIXTURE: la interfaz muestra el aviso


def test_salud_origen_real_sin_datos(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert TestClient(crear_app()).get("/api/salud").json()["datos_origen"] == "real"


def test_salud_lista_modelos_entrenados(cliente):
    Path("models").mkdir()
    Path("models/metadatos.json").write_text(json.dumps({"arbol_decision": {"datos_origen": "real"}, "random_forest": {"datos_origen": "real"}}))
    Path("models/mejor_modelo.json").write_text(json.dumps({"nombre": "random_forest"}))
    assert cliente.get("/api/salud").json()["modelos"] == ["reglas", "mejor", "arbol_decision", "random_forest"]


# --- perfil, corpus y columnas ---------------------------------------------------------------------------------
def test_subir_perfil_columnas_y_verificar(cliente):
    r = _subir(cliente, columna_temporal="FECHA")
    assert r.status_code == 200
    cuerpo = r.json()
    assert {c["clave"] for c in cuerpo["columnas"]} == {"FECHA", "PRECIO", "COMBUSTIBLE"} and cuerpo["n_filas"] == 3
    cols = cliente.get(f"/api/perfiles/{cuerpo['perfil_id']}/columnas").json()
    assert next(c for c in cols if c["clave"] == "PRECIO")["tipo_logico"].startswith("numerico")
    v = cliente.post("/api/verificar", json={"perfil_id": cuerpo["perfil_id"], "columna": "PRECIO", "verificador": "reglas",
                                             "descripcion": "El máximo es 9.999."})
    assert v.status_code == 200 and v.json()["etiqueta"] == "con_error"  # máximo real: 3.500,25
    assert any(a.startswith("UNIDADES no se evaluó") for a in v.json()["advertencias"])  # CSV subido sin unidad indicada


def test_subir_formato_de_fecha_contradictorio_422(cliente):
    r = _subir(cliente, formato_fecha="MM/DD/AAAA")
    assert r.status_code == 422 and "FECHA" in r.json()["detail"]


def test_subir_demasiado_grande_413(cliente, monkeypatch):
    monkeypatch.setenv("IA5_TAMANO_MAX_MB", "1")
    r = _subir(cliente, b"A;B\n" + b"x;1\n" * 400_000)
    assert r.status_code == 413 and "1 MB" in r.json()["detail"]


def test_subida_no_se_guarda_en_disco(cliente, tmp_path):
    antes = {p.name for p in tmp_path.rglob("*")}
    _subir(cliente)
    assert {p.name for p in tmp_path.rglob("*")} == antes


def test_perfil_expira(cliente, monkeypatch):
    ahora = [1000.0]
    monkeypatch.setattr(almacen.ALMACEN, "_reloj", lambda: ahora[0])
    pid = _subir(cliente).json()["perfil_id"]
    assert cliente.get(f"/api/perfiles/{pid}/columnas").status_code == 200
    ahora[0] += 31 * 60
    r = cliente.get(f"/api/perfiles/{pid}/columnas")
    assert r.status_code == 404 and "expiró" in r.json()["detail"]


def test_corpus_y_columnas_del_corpus(cliente):
    tablas = cliente.get("/api/corpus").json()
    assert [t["familia_id"] for t in tablas] == ["FIXTURE_matriculas", "FIXTURE_ventas"] and tablas[0]["n_filas"] == 1000
    cols = cliente.get(f"/api/perfiles/{ID_CORPUS}/columnas").json()
    assert "PRECIO_USD" in {c["clave"] for c in cols}


def test_ids_peligrosos_no_arman_rutas(cliente):
    for malo in ("corpus:..:x", "corpus:a/b:c", "corpus:solo"):
        assert cliente.get(f"/api/perfiles/{malo}/columnas").status_code in (404, 422)
    assert cliente.get("/api/descripciones", params={"familia_id": "../x", "columna": "A"}).status_code == 422


# --- verificar -------------------------------------------------------------------------------------------------
def test_verificar_corpus_fragmentos_y_unidad(cliente):
    r = cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": D_ERR, "verificador": "reglas"})
    assert r.status_code == 200
    c = r.json()
    assert set(c) == {"etiqueta", "probabilidad", "umbral", "verificador", "reglas", "features", "advertencias", "datos_origen"}
    assert c["etiqueta"] == "con_error" and c["probabilidad"] is None
    assert any(f for x in c["reglas"] if x["activada"] for f in x["fragmentos"] if D_ERR[f["inicio"]:f["fin"]] == f["texto"])
    assert next(x for x in c["reglas"] if x["tipo"] == "UNIDADES")["activada"] is True  # USD confirmada en units.yaml
    ok = cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": D_OK, "verificador": "reglas"}).json()
    assert ok["etiqueta"] == "sin_error"


def test_verificar_con_modelo(cliente, monkeypatch):
    monkeypatch.setattr(pred, "_modelo", lambda v, d: ("random_forest", PipeFalso(), {"umbral": 0.5, "datos_origen": "fixture"}))
    c = cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": D_ERR}).json()
    assert c["etiqueta"] == "con_error" and c["probabilidad"] == pytest.approx(0.8) and c["umbral"] == 0.5
    assert c["verificador"] == "random_forest" and c["datos_origen"] == "fixture"


def test_verificar_sin_modelos_503_ofrece_reglas(cliente):
    r = cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": D_OK})
    assert r.status_code == 503 and "reglas" in r.json()["detail"]


@pytest.mark.parametrize("cuerpo,estado", [
    ({"perfil_id": ID_CORPUS, "columna": "NOEXISTE", "descripcion": "x", "verificador": "reglas"}, 404),
    ({"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": "", "verificador": "reglas"}, 422),
    ({"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": "x", "verificador": "gpt"}, 422),
    ({"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": "x", "extra": 1}, 422),
    ({"columna": "PRECIO_USD", "descripcion": "x", "verificador": "reglas"}, 422),
    ({"perfil_id": "abcdef", "columna": "PRECIO_USD", "descripcion": "x", "verificador": "reglas"}, 404)])
def test_verificar_errores(cliente, cuerpo, estado):
    r = cliente.post("/api/verificar", json=cuerpo)
    assert r.status_code == estado and isinstance(r.json()["detail"], str)  # siempre texto en español, nunca lista


def test_verificar_unidad_indicada_en_csv_subido(cliente):
    pid = _subir(cliente).json()["perfil_id"]
    cuerpo = {"perfil_id": pid, "columna": "PRECIO", "verificador": "reglas", "descripcion": "Valores en miles de dólares.", "unidad": "USD"}
    r = cliente.post("/api/verificar", json=cuerpo).json()
    assert next(x for x in r["reglas"] if x["tipo"] == "UNIDADES")["evaluable"] is True


# --- descripciones ---------------------------------------------------------------------------------------------
def test_descripciones_guardadas_sin_claves(cliente):
    r = cliente.get("/api/descripciones", params={"familia_id": "FIXTURE_matriculas", "columna": "PRECIO_USD"}).json()
    assert r and set(r[0]) == {"id_descripcion", "modelo_alias", "descripcion", "datos_origen"} and r[0]["datos_origen"] == "fixture"
    assert cliente.get("/api/descripciones", params={"familia_id": "otra", "columna": "X"}).json() == []


def test_generar_con_csv_subido_422(cliente):
    pid = _subir(cliente).json()["perfil_id"]
    r = cliente.post("/api/descripciones/generar", json={"perfil_id": pid, "columna": "PRECIO", "modelo_alias": "claude"})
    assert r.status_code == 422 and "corpus" in r.json()["detail"]


def test_generar_sin_configuracion_o_sin_claves_503(cliente, monkeypatch):
    cuerpo = {"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "modelo_alias": "openrouter"}
    r = cliente.post("/api/descripciones/generar", json=cuerpo)
    assert r.status_code == 503 and "no está configurada" in r.json()["detail"]  # corpus_tmp no trae models.yaml
    shutil.copy(RAIZ / "configs/models.yaml", "configs/models.yaml")
    shutil.copy(RAIZ / "configs/prompts_es.yaml", "configs/prompts_es.yaml")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    r = cliente.post("/api/descripciones/generar", json=cuerpo)
    assert r.status_code == 503 and "OPENROUTER_API_KEY" in r.json()["detail"] and "descripción guardada" in r.json()["detail"]
    assert cliente.post("/api/descripciones/generar", json={**cuerpo, "modelo_alias": "inventado"}).status_code == 422


# --- métricas --------------------------------------------------------------------------------------------------
def test_metricas_404_sin_archivo_y_sin_relleno(cliente):
    r = cliente.get("/api/metricas")
    assert r.status_code == 404 and "evaluate" in r.json()["detail"]


def test_metricas_devuelve_el_archivo(cliente):
    Path("reports").mkdir()
    Path("reports/metrics.json").write_text(json.dumps({"datos_origen": "fixture", "meta": {"parcial": False}}), encoding="utf-8")
    assert cliente.get("/api/metricas").json()["datos_origen"] == "fixture"
    assert cliente.get("/api/salud").json() | {} and cliente.get("/api/salud").json()["hay_metricas"] is True
    assert cliente.get("/api/salud").json()["datos_origen"] == "fixture"


# --- anotación -------------------------------------------------------------------------------------------------
def _hoja(anotador="ana", n=2):
    filas = [{c: "" for c in COLUMNAS_HOJA} | {"id_item": f"I{i}", "familia_id": "F", "columna": "PRECIO_USD", "descripcion": f"Texto {i}",
                                               "perfil_verdad": "Resumen"} for i in range(n)]
    ruta = Path("data/annotations/hojas") / f"{anotador}.csv"
    _escribir_csv(pd.DataFrame(filas, columns=list(COLUMNAS_HOJA)), ruta)
    Path("data/annotations/clave_anotacion.csv").write_text("id_item,id_descripcion,modelo_alias,condicion,piloto\nI0,x,SECRETO_MODELO,con_perfil,0\n",
                                                           encoding="utf-8")


def _anot(item="I0", anotador="ana", **cambios):
    base = {"anotador": anotador, "id_item": item, "err_RANGO_FECHAS": False, "err_UNIDADES": False, "err_VALOR_INEXISTENTE": False,
            "err_TIPO_COLUMNA": False, "err_CIFRAS": False, "otro_error": False, "etiqueta": "sin_error"}
    return base | cambios


def test_anotacion_ciega_y_flujo(cliente):
    _hoja()
    r = cliente.get("/api/anotacion/siguiente", params={"anotador": "ana"})
    assert r.status_code == 200 and set(r.json()) == set(CLAVES_ITEM) and r.json()["progreso"] == {"hechos": 0, "total": 2}
    assert "SECRETO_MODELO" not in r.text and "modelo" not in r.text.lower()  # nunca lee la clave ni muestra el modelo
    g = cliente.post("/api/anotacion", json=_anot(err_CIFRAS=True, etiqueta="con_error", fragmento_error="x"))
    assert g.status_code == 200 and g.json() == {"guardado": True, "progreso": {"hechos": 1, "total": 2}}
    assert cliente.get("/api/anotacion/siguiente", params={"anotador": "ana"}).json()["id_item"] == "I1"
    cliente.post("/api/anotacion", json=_anot("I1"))
    fin = cliente.get("/api/anotacion/siguiente", params={"anotador": "ana"}).json()
    assert fin["terminado"] is True and fin["progreso"] == {"hechos": 2, "total": 2}
    hoja = pd.read_csv("data/annotations/hojas/ana.csv", dtype=str, keep_default_na=False)
    assert hoja.loc[0, "etiqueta"] == "con_error" and hoja.loc[0, "err_CIFRAS"] == "1" and hoja.loc[0, "anotador"] == "ana"


def test_anotacion_incoherente_desconocido_y_sin_hoja(cliente):
    _hoja()
    assert cliente.post("/api/anotacion", json=_anot(err_CIFRAS=True, etiqueta="sin_error")).status_code == 422
    assert cliente.post("/api/anotacion", json=_anot("NOEXISTE")).status_code == 404
    r = cliente.get("/api/anotacion/siguiente", params={"anotador": "otra"})
    assert r.status_code == 404 and "annotation-sheet" in r.json()["detail"]


@pytest.mark.parametrize("anotador", ["../x", "a/b", ".oculto", "x" * 41, "a b"])
def test_anotador_invalido_no_arma_rutas(cliente, anotador):
    assert cliente.get("/api/anotacion/siguiente", params={"anotador": anotador}).status_code == 422
    assert cliente.post("/api/anotacion", json=_anot(anotador=anotador)).status_code == 422


# --- seguridad -------------------------------------------------------------------------------------------------
def test_cors_solo_origen_local(cliente):
    ok = cliente.get("/api/salud", headers={"Origin": "http://127.0.0.1:5173"})
    assert ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
    assert "access-control-allow-origin" not in cliente.get("/api/salud", headers={"Origin": "http://evil.example"}).headers


def test_error_interno_no_expone_rastros_ni_rutas(cliente, tmp_path, monkeypatch):
    class Roto:
        def exists(self):
            raise RuntimeError(f"fallo en {tmp_path}")

    monkeypatch.setattr(ruta_metricas, "RUTA", Roto())
    r = cliente.get("/api/metricas")
    assert r.status_code == 500 and str(tmp_path) not in r.text and "Traceback" not in r.text and "RuntimeError" not in r.text


def test_respuestas_sin_rutas_absolutas(cliente, tmp_path):
    textos = [cliente.get("/api/corpus").text, cliente.get("/api/salud").text, cliente.get(f"/api/perfiles/{ID_CORPUS}/columnas").text,
              cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS, "columna": "PRECIO_USD", "descripcion": D_ERR, "verificador": "reglas"}).text]
    assert all(str(tmp_path) not in t and "C:\\" not in t for t in textos)


def test_validacion_pydantic_devuelve_texto(cliente):
    r = cliente.post("/api/verificar", json={"perfil_id": ID_CORPUS})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str) and "columna" in r.json()["detail"]


def test_sirve_web_dist_si_existe(corpus_tmp):
    Path("web/dist").mkdir(parents=True)
    Path("web/dist/index.html").write_text("<html>IA5</html>", encoding="utf-8")
    c = TestClient(crear_app())
    assert "IA5" in c.get("/").text and c.get("/api/salud").status_code == 200  # la API no queda tapada por los estáticos
