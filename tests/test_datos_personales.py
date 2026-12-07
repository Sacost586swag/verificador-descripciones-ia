import pytest

from ia5.config import cargar_models
from ia5.generacion import describir_columna, prompt_final, revisar_datos_personales
from ia5.prompts_es import aplicar_prompts, cargar_prompts
from ia5.registro import anadir_descripcion, validar_descripcion
from tests.fixtures.FIXTURE_cliente_falso import ClienteFalso

LIMPIO = {"texto_muestra": "MARCA,AVALUO\nKIA,100.5\n", "texto_perfil": "Rows: 2 (all rows profiled). Columns: 2.",
          "notas": "", "muestreo": False, "columnas": ["MARCA", "AVALUO"]}
COL = {"familia_id": "fam", "archivo_id": "fam_2025", "columna": "MARCA", "nombre_original": "MARCA"}


def test_cedula_detiene():
    assert revisar_datos_personales("cliente 0102030405 compró", []) == "patron:cedula"


def test_ruc_y_correo_detienen():
    assert revisar_datos_personales("x 1790012345001 y", []) == "patron:ruc"
    assert revisar_datos_personales("escribir a alguien@ejemplo.com", []) == "patron:correo"


def test_columna_excluida_detiene():
    assert revisar_datos_personales("MARCA,RAZON_SOCIAL,AVALUO\n", ["RAZON_SOCIAL"]) == "columna_excluida:RAZON_SOCIAL"
    assert revisar_datos_personales("MARCA,RAZON_SOCIAL\n", ["RAZÓN SOCIAL"]) == "columna_excluida:RAZÓN SOCIAL"


def test_texto_limpio():
    assert revisar_datos_personales("MARCA,NOMBRE_VIA,AVALUO\nKIA,10,5\n", ["NOMBRE"]) is None
    assert revisar_datos_personales("1234567890123456 no es cédula ni RUC", []) is None


def _montar(cliente, entradas):
    from autoddg import AutoDDG

    cfg, prompts = cargar_models(), cargar_prompts()
    modelo = {**cfg["modelos"][1], "model_id": "m-fixture"}
    a = AutoDDG(client=cliente, model_name="m-fixture")
    return a, cfg, prompts, modelo


def test_prompt_final_es_el_que_arma_autoddg():
    a, cfg, prompts, _ = _montar(ClienteFalso(), LIMPIO)
    aplicar_prompts(a, prompts, "MARCA")
    esperado, _ = a.describe_dataset(LIMPIO["texto_muestra"], LIMPIO["texto_perfil"], use_profile=True)
    assert prompt_final(a, LIMPIO, True) == esperado


def test_omitido_no_guarda_dato_personal(tmp_path):
    c = ClienteFalso()
    entradas = {**LIMPIO, "texto_perfil": "Rows: 2. Maximum 1790012345001."}
    a, cfg, prompts, modelo = _montar(c, entradas)
    reg = describir_columna(a, modelo, cfg, prompts, entradas, COL, "con_perfil", datos_origen="fixture")
    ruta = tmp_path / "d.jsonl"
    anadir_descripcion(reg, ruta)
    assert c.llamadas == []
    assert reg["estado"] == "omitido_datos_personales" and reg["mensaje_error"] == "patron:ruc"
    assert reg["prompt"] == "" and reg["descripcion"] == "" and reg["intentos"] == 0
    assert validar_descripcion(reg) == []
    assert "1790012345001" not in ruta.read_text(encoding="utf-8")
    assert len(ruta.read_text(encoding="utf-8").splitlines()) == 1


def test_columna_excluida_en_el_prompt_omite(tmp_path):
    c = ClienteFalso()
    entradas = {**LIMPIO, "texto_muestra": "MARCA,RAZON_SOCIAL\nKIA,x\n"}
    a, cfg, prompts, modelo = _montar(c, entradas)
    reg = describir_columna(a, modelo, cfg, prompts, entradas, COL, "con_perfil", datos_origen="fixture", columnas_excluidas=["RAZON_SOCIAL"])
    assert c.llamadas == [] and reg["mensaje_error"] == "columna_excluida:RAZON_SOCIAL"


def test_limpio_llama_una_vez():
    c = ClienteFalso()
    a, cfg, prompts, modelo = _montar(c, LIMPIO)
    reg = describir_columna(a, modelo, cfg, prompts, LIMPIO, COL, "con_perfil", datos_origen="fixture")
    assert len(c.llamadas) == 1 and reg["estado"] == "ok" and "FIXTURE" in reg["descripcion"]
