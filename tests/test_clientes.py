import pytest

from ia5.clientes import (
    ClienteNoDisponible, ClienteRegistrador, comprobar_clientes, crear_cliente, ocultar_secretos,
    temperatura_efectiva, version_modelo,
)
from ia5.config import cargar_models
from tests.fixtures.FIXTURE_cliente_falso import ClienteFalso

MENSAJES = [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]


@pytest.fixture
def cfg():
    return cargar_models()


def por_alias(cfg, alias):
    return next(m for m in cfg["modelos"] if m["alias"] == alias)


def test_falta_clave_no_disponible(cfg):
    entorno = {"OPENROUTER_BASE_URL": "http://h", "OLLAMA_BASE_URL": "http://h", "OLLAMA_API_KEY": "x"}
    estado = {e["alias"]: e for e in comprobar_clientes(cfg, entorno)}
    assert estado["openrouter"]["disponible"] is False
    assert "OPENROUTER_API_KEY" in estado["openrouter"]["falta"]
    assert estado["claude"]["disponible"] is True and estado["claude"]["falta"] == []


def test_model_id_null_informado(cfg):
    entorno = {"OPENROUTER_BASE_URL": "http://h", "OPENROUTER_API_KEY": "k"}
    e = next(e for e in comprobar_clientes(cfg, entorno) if e["alias"] == "openrouter")
    assert e["disponible"] is False
    assert e["falta"] == ["model_id (POR DECIDIR, T02-08)"]


def test_temperatura_claude_nula(cfg):
    assert temperatura_efectiva(por_alias(cfg, "claude"), 0.7) is None
    assert temperatura_efectiva(por_alias(cfg, "openrouter"), 0.7) == 0.7


def test_registrador_captura_version_y_temperatura(cfg):
    falso = ClienteFalso(modelo="m-1")
    reg = ClienteRegistrador(falso)
    reg.chat.completions.create(model="x", messages=MENSAJES, temperature=0.7)
    assert version_modelo(por_alias(cfg, "openrouter"), reg) == "m-1"
    assert reg.ultimos_kwargs["temperature"] == 0.7
    assert falso.llamadas[0]["model"] == "x"


def test_registrador_sirve_como_cliente_de_autoddg(cfg):
    from autoddg import AutoDDG

    falso = ClienteFalso(modelo="m-2")
    reg = ClienteRegistrador(falso)
    AutoDDG(client=reg, model_name="x", description_temperature=0.3).describe_dataset("a\n1\n")
    assert reg.ultima_respuesta_modelo == "m-2" and reg.ultimos_kwargs["temperature"] == 0.3


def test_version_claude_sale_de_la_config(cfg):
    assert version_modelo({**por_alias(cfg, "claude"), "version": "v-x"}, None) == "v-x"
    assert version_modelo(por_alias(cfg, "claude"), None) is None  # POR VERIFICAR (T02-09)


def test_crear_cliente_faltante_no_revela_valores(cfg):
    m = por_alias(cfg, "openrouter")
    with pytest.raises(ClienteNoDisponible) as e:
        crear_cliente(m, {"OPENROUTER_BASE_URL": "http://secreto.local"})
    assert "OPENROUTER_API_KEY" in str(e.value) and "secreto.local" not in str(e.value)


def test_crear_cliente_openai_sin_red(cfg):
    c = crear_cliente(por_alias(cfg, "ollama"), {"OLLAMA_BASE_URL": "http://127.0.0.1:11434/v1", "OLLAMA_API_KEY": "x"}, 5.0)
    assert str(c.base_url).startswith("http://127.0.0.1:11434") and c.max_retries == 0


def test_crear_cliente_claude_sin_cli(cfg, monkeypatch):
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(ClienteNoDisponible, match="claude"):
        crear_cliente(por_alias(cfg, "claude"), {})


def test_mensaje_error_sin_secretos():
    t = ocultar_secretos("401 key=abc123 url=http://h", {"OPENROUTER_API_KEY": "abc123"}, ["OPENROUTER_API_KEY", "OTRA"])
    assert "abc123" not in t and "***" in t
    assert ocultar_secretos("sin nada", {"K": ""}, ["K"]) == "sin nada"
