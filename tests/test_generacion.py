import json
from pathlib import Path

import pytest

from ia5.cli import main
from ia5.clientes import ClienteRegistrador
from ia5.config import cargar_models
from ia5.generacion import combinaciones, es_espanol, generar, pendientes
from ia5.prompts_es import cargar_prompts
from ia5.registro import RUTA_DESCRIPCIONES, id_descripcion, leer_descripciones, ultimo_por_id, validar_descripcion
from tests.fixtures.FIXTURE_cliente_falso import ClienteFalso
from tests.fixtures.FIXTURE_entorno import instalar_fixture

ENTORNO = {"OPENROUTER_BASE_URL": "http://h", "OPENROUTER_API_KEY": "clave-secreta-1", "OLLAMA_BASE_URL": "http://h", "OLLAMA_API_KEY": "x"}
RAIZ = Path(__file__).parent.parent
INGLES = "This column contains the value of the amount of the records shown in the test table for the tool."


def cfg_prueba(aliases=("claude", "openrouter", "ollama"), reintentos=3):
    cfg = cargar_models(RAIZ / "configs/models.yaml")
    cfg["modelos"] = [{**m, "model_id": f"m-{m['alias']}"} for m in cfg["modelos"] if m["alias"] in aliases]
    cfg["reintentos"] = reintentos
    return cfg


def columnas(*familias):
    return [{"familia_id": f, "archivo_id": f"{f}_2025", "columna": "MARCA", "nombre_original": "MARCA"} for f in familias]


class Montaje:
    """Un ClienteFalso por alias y la fábrica que los entrega a un AutoDDG real."""

    def __init__(self, respuestas=None, cfg=None):
        self.cfg = cfg or cfg_prueba()
        self.clientes = {m["alias"]: ClienteFalso((respuestas or {}).get(m["alias"]), modelo=f"version-{m['alias']}") for m in self.cfg["modelos"]}

    def fabrica(self, cliente, modelo):
        from autoddg import AutoDDG

        return AutoDDG(client=ClienteRegistrador(self.clientes[modelo["alias"]]), model_name=modelo["model_id"],
                       description_words=self.cfg["description_words"])

    def llamadas(self):
        return sum(len(c.llamadas) for c in self.clientes.values())

    def generar(self, cols, condicion="con_perfil", **kw):
        kw.setdefault("dormir", lambda s: None)
        return generar(self.cfg, cargar_prompts(RAIZ / "configs/prompts_es.yaml"), condicion, columnas=cols, confirmar=kw.pop("confirmar", True), entorno=kw.pop("entorno", ENTORNO),
                       fabrica_autoddg=self.fabrica, datos_origen="fixture", **kw)


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for f in ("fam_a", "fam_b"):
        instalar_fixture(tmp_path, f, f"{f}_2025")
    return tmp_path


def test_es_espanol():
    assert es_espanol("Esta columna contiene el valor de la cantidad de los registros.", 0.15)
    assert not es_espanol(INGLES, 0.15)
    assert not es_espanol("", 0.15) and not es_espanol("123 456", 0.15)


def test_combinaciones_y_pendientes(entorno):
    cfg = cfg_prueba()
    combos = combinaciones(cfg, "con_perfil", columnas("fam_a", "fam_b"), ["claude", "ollama"])
    assert len(combos) == 4 and {c["modelo"] for c in combos} == {"claude", "ollama"}
    assert combos[0]["id_descripcion"] == id_descripcion("fam_a", "fam_a_2025", "MARCA", "claude", "con_perfil")
    assert pendientes(combos) == combos  # sin archivo: todo pendiente


def test_sin_confirmar_no_llama(entorno, capsys):
    m = Montaje()
    r = m.generar(columnas("fam_a", "fam_b"), confirmar=False)
    assert m.llamadas() == 0
    assert r["pendientes"] == 6 and r["llamadas_max"] == 6 * (m.cfg["reintentos"] + 1)
    assert not RUTA_DESCRIPCIONES.exists()
    assert "--si" in capsys.readouterr().out


def test_cli_sin_si_no_llama(monkeypatch, capsys):
    monkeypatch.chdir(RAIZ)  # lee configs/ y data/profiles/ versionados; sin --si no escribe ni llama
    antes = RUTA_DESCRIPCIONES.exists()
    assert main(["generate"]) == 0
    salida = capsys.readouterr().out
    assert "--si" in salida and "pendientes:" in salida and "llamadas_max:" in salida
    assert RUTA_DESCRIPCIONES.exists() == antes


def test_reanudacion_sin_duplicados(entorno, monkeypatch):
    cfg = cfg_prueba(("claude", "ollama"))
    cols = columnas("fam_a", "fam_b")
    m1 = Montaje(cfg=cfg)
    import ia5.generacion as g

    real, vistos = g.construir_entradas, []

    def interrumpe(familia_id, archivo_id, autoddg):
        vistos.append(familia_id)
        if familia_id == "fam_b":
            raise KeyboardInterrupt
        return real(familia_id, archivo_id, autoddg)

    monkeypatch.setattr(g, "construir_entradas", interrumpe)
    with pytest.raises(KeyboardInterrupt):
        m1.generar(cols)
    monkeypatch.setattr(g, "construir_entradas", real)
    assert m1.llamadas() == 2 and len(leer_descripciones()) == 2
    m2 = Montaje(cfg=cfg)
    r = m2.generar(cols)
    regs = leer_descripciones()
    assert m1.llamadas() + m2.llamadas() == 4 and r["ok"] == 2
    assert len({x["id_descripcion"] for x in regs}) == 4 and len(regs) == 4
    assert all(x["estado"] == "ok" for x in regs)


def test_reanudar_fallo_no_duplica_ok(entorno):
    cfg = cfg_prueba(("claude",), reintentos=1)
    m1 = Montaje({"claude": [RuntimeError("boom")]}, cfg)
    r1 = m1.generar(columnas("fam_a"))
    assert r1["fallo"] == 1
    m2 = Montaje(cfg=cfg)
    r2 = m2.generar(columnas("fam_a"))
    assert r2["ok"] == 1
    assert [x["estado"] for x in leer_descripciones()] == ["fallo", "ok"]
    assert [x["estado"] for x in ultimo_por_id(leer_descripciones()).values()] == ["ok"]
    m3 = Montaje(cfg=cfg)
    r3 = m3.generar(columnas("fam_a"))
    assert m3.llamadas() == 0 and r3["pendientes"] == 0 and len(leer_descripciones()) == 2


def test_fallo_tras_reintentos(entorno):
    cfg = cfg_prueba(("ollama",))
    m = Montaje({"ollama": [RuntimeError("clave-secreta-1 falló")] * 4}, cfg)
    esperas = []
    r = m.generar(columnas("fam_a"), dormir=esperas.append, entorno={**ENTORNO, "OLLAMA_API_KEY": "clave-secreta-1"})
    reg = leer_descripciones()[0]
    assert reg["estado"] == "fallo" and reg["intentos"] == cfg["reintentos"] + 1 == 4 and r["fallo"] == 1
    assert esperas == [cfg["espera_base_s"] * 2 ** i for i in range(3)]
    assert "RuntimeError" in reg["mensaje_error"] and "clave-secreta-1" not in reg["mensaje_error"]
    assert reg["descripcion"] == ""


def test_respuesta_vacia_cuenta_como_fallo(entorno):
    cfg = cfg_prueba(("ollama",), reintentos=1)
    m = Montaje({"ollama": [""]}, cfg)
    r = m.generar(columnas("fam_a"))
    assert r["fallo"] == 1 and leer_descripciones()[0]["mensaje_error"] == "respuesta vacía"


def test_fallo_idioma(entorno):
    cfg = cfg_prueba(("ollama",), reintentos=2)
    m = Montaje({"ollama": [INGLES]}, cfg)
    r = m.generar(columnas("fam_a"))
    reg = leer_descripciones()[0]
    assert r["fallo_idioma"] == 1 and reg["estado"] == "fallo_idioma" and reg["intentos"] == 3
    assert len(m.clientes["ollama"].llamadas) == 3


def test_idioma_se_recupera_en_un_reintento(entorno):
    cfg = cfg_prueba(("ollama",))
    m = Montaje({"ollama": [INGLES, ClienteFalso().respuestas[0]]}, cfg)
    r = m.generar(columnas("fam_a"))
    reg = leer_descripciones()[0]
    assert r["ok"] == 1 and reg["estado"] == "ok" and reg["intentos"] == 2 and reg["mensaje_error"] is None


def test_temperatura_efectiva_nula_claude(entorno):
    m = Montaje()
    m.generar(columnas("fam_a"))
    por_alias = {x["modelo_alias"]: x for x in leer_descripciones()}
    assert por_alias["claude"]["temperatura_efectiva"] is None
    assert por_alias["openrouter"]["temperatura_efectiva"] == m.cfg["temperatura"] == por_alias["openrouter"]["temperatura_solicitada"]
    assert por_alias["openrouter"]["modelo_version"] == "version-openrouter"
    assert por_alias["claude"]["modelo_version"] is None  # POR VERIFICAR (T02-09)


def test_modelo_omitido_sin_clave(entorno):
    m = Montaje()
    entorno_sin = {k: v for k, v in ENTORNO.items() if k != "OPENROUTER_API_KEY"}
    r = m.generar(columnas("fam_a"), entorno=entorno_sin)
    assert "openrouter" in r["modelos_omitidos"] and r["ok"] == 2
    assert {x["modelo_alias"] for x in leer_descripciones()} == {"claude", "ollama"}
    assert m.clientes["openrouter"].llamadas == []


def test_columnas_limite(entorno):
    m = Montaje()
    r = m.generar(columnas("fam_a", "fam_b"), columnas_limite=1)
    assert m.llamadas() == 3 and r["ok"] == 3


def test_campos_completos(entorno):
    m = Montaje()
    m.generar(columnas("fam_a"))
    regs = leer_descripciones()
    assert len(regs) == 3
    for r in regs:
        assert validar_descripcion(r) == []
        assert r["prompt"] and r["system_message"] and r["modelo_id"] and r["analisis"] is True
        assert r["datos_origen"] == "fixture" and r["piloto"] is False and r["autoddg_commit"].startswith("f286ac6")
        assert r["fecha_utc"].endswith("+00:00") and r["semilla_muestra"] == 42 and r["autoddg_muestreo"] is False
        assert "FIXTURE" in r["descripcion"] and "MARCA" in r["prompt"]


def test_sin_perfil_no_envia_perfil(entorno):
    m = Montaje()
    m.generar(columnas("fam_a"), condicion="sin_perfil")
    regs = leer_descripciones()
    assert all(r["condicion"] == "sin_perfil" and r["autoddg_muestreo"] is None and "perfil estadístico" not in r["prompt"] for r in regs)


def test_perfil_con_dato_personal_se_omite_sin_llamar(entorno):
    Montaje().generar(columnas("fam_a"))  # deja la caché del perfil de AutoDDG
    ruta = entorno / "data/processed/fam_a/fam_a_2025_perfil_autoddg.json"
    cache = json.loads(ruta.read_text(encoding="utf-8"))
    cache["texto_perfil"] += " Maximum 1790012345001."  # como si el perfil de AutoDDG citara un RUC
    ruta.write_text(json.dumps(cache), encoding="utf-8")
    RUTA_DESCRIPCIONES.unlink()
    m = Montaje()
    r = m.generar(columnas("fam_a"))
    assert r["omitido_datos_personales"] == 3 and m.llamadas() == 0
    assert "1790012345001" not in RUTA_DESCRIPCIONES.read_text(encoding="utf-8")
