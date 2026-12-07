import copy
import re
from pathlib import Path

from ia5.config import cargar_models, cargar_yaml, validar_models

RUTA = Path("configs/models.yaml")


def _cfg():
    return copy.deepcopy(cargar_yaml(RUTA))


def test_models_real_valido():
    cfg = cargar_yaml(RUTA)
    assert validar_models(cfg) == []
    assert {m["alias"] for m in cfg["modelos"]} == {"claude", "openrouter", "ollama"}
    assert cargar_models(RUTA) == cfg


def test_model_id_por_decidir_es_null():
    por_alias = {m["alias"]: m for m in cargar_yaml(RUTA)["modelos"]}
    assert por_alias["openrouter"]["model_id"] is None
    assert por_alias["ollama"]["model_id"] is None


def test_errores_con_ruta():
    cfg = _cfg()
    cfg["condicion_generacion"] = "x"
    cfg["modelos"][1]["cliente"] = "otro"
    errores = validar_models(cfg)
    assert any("condicion_generacion" in e for e in errores)
    assert any("modelos[1].cliente" in e for e in errores)


def test_claude_no_aplica_temperatura():
    cfg = _cfg()
    cfg["modelos"][0]["temperatura_aplica"] = True
    assert any("modelos[0].temperatura_aplica" in e for e in validar_models(cfg))


def test_sin_secretos():
    cfg = _cfg()
    for m in cfg["modelos"]:
        for campo in ("base_url_env", "api_key_env"):
            assert m[campo] is None or re.fullmatch(r"[A-Z][A-Z0-9_]*", m[campo])
    texto = RUTA.read_text(encoding="utf-8")
    assert "sk-" not in texto and not re.search(r"://[^\s@/]+@", texto)
    cfg["modelos"][1]["api_key_env"] = "sk-abc123"
    assert any("modelos[1].api_key_env" in e for e in validar_models(cfg))


def test_max_llamadas_y_aviso_de_id():
    cfg = _cfg()
    assert cfg["max_llamadas"] == 0 and cfg["modelos"][0]["model_id_por_verificar"] is True
    cfg["max_llamadas"] = -1
    cfg["modelos"][0]["model_id_por_verificar"] = "si"
    errores = validar_models(cfg)
    assert any("max_llamadas" in e for e in errores) and any("modelos[0].model_id_por_verificar" in e for e in errores)
