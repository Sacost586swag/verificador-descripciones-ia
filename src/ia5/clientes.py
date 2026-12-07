import os
from collections.abc import Iterable, Mapping
from types import SimpleNamespace


class ClienteNoDisponible(Exception):
    """El mensaje nombra la variable o el programa que falta, nunca su valor."""


def _faltan_variables(modelo: dict, entorno: Mapping[str, str]) -> list[str]:
    return [v for v in (modelo.get("base_url_env"), modelo.get("api_key_env")) if v and not entorno.get(v)]


def crear_cliente(modelo: dict, entorno: Mapping[str, str] = os.environ, tiempo_limite_s: float = 120.0):
    """Cliente listo para `AutoDDG(client=...)`. AutoDDG y openai se importan aquí (diferido)."""
    if modelo["cliente"] == "claude_code":
        from autoddg import ClaudeCodeClient

        try:
            return ClaudeCodeClient(timeout=tiempo_limite_s)
        except FileNotFoundError as e:
            raise ClienteNoDisponible("el programa 'claude' (Claude Code) no está en el PATH") from e
    faltan = _faltan_variables(modelo, entorno)
    if faltan:
        raise ClienteNoDisponible(f"{modelo['alias']}: faltan variables de entorno: {', '.join(faltan)}")
    import openai

    # max_retries=0: los reintentos los cuenta generar() para que `intentos` y `llamadas_max` sean exactos
    return openai.OpenAI(base_url=entorno[modelo["base_url_env"]], api_key=entorno[modelo["api_key_env"]],
                         timeout=tiempo_limite_s, max_retries=0)


def comprobar_clientes(cfg_models: dict, entorno: Mapping[str, str] = os.environ) -> list[dict]:
    # shortcut: no comprueba el PATH de `claude` ni su sesión (sin red); crear_cliente avisa si falta.
    estado = []
    for m in cfg_models["modelos"]:
        falta = _faltan_variables(m, entorno)
        if m["model_id"] is None:
            falta.append("model_id (POR DECIDIR, T02-08)")
        avisos = ["model_id POR VERIFICAR (T02-08)"] if m.get("model_id_por_verificar") else []
        estado.append({"alias": m["alias"], "disponible": not falta, "falta": falta, "avisos": avisos})
    return estado


class ClienteRegistrador:
    """Envuelve un cliente tipo `openai.OpenAI` y guarda `response.model` y los kwargs de la última llamada.

    AutoDDG descarta `response.model` (docs/autoddg_interfaz.md §7): solo se captura envolviendo el cliente.
    """

    def __init__(self, cliente):
        self._cliente = cliente
        self.ultima_respuesta_modelo: str | None = None
        self.ultimos_kwargs: dict | None = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._crear))

    def _crear(self, **kwargs):
        self.ultimos_kwargs, self.ultima_respuesta_modelo = kwargs, None
        respuesta = self._cliente.chat.completions.create(**kwargs)
        self.ultima_respuesta_modelo = getattr(respuesta, "model", None)
        return respuesta


def temperatura_efectiva(modelo: dict, temperatura: float) -> float | None:
    return temperatura if modelo["temperatura_aplica"] else None


def version_modelo(modelo: dict, registrador: ClienteRegistrador | None) -> str | None:
    """OpenAI-compatible: `model` de la respuesta. Claude Code no expone versión: la de la config (POR VERIFICAR, T02-09)."""
    if modelo["cliente"] == "claude_code" or registrador is None:
        return modelo.get("version")
    return registrador.ultima_respuesta_modelo or modelo.get("version")


def ocultar_secretos(texto: str, entorno: Mapping[str, str], nombres: Iterable[str]) -> str:
    for valor in sorted({entorno.get(n) or "" for n in nombres} - {""}, key=len, reverse=True):
        texto = texto.replace(valor, "***")
    return texto
