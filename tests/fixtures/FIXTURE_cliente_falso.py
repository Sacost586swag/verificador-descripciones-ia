"""FIXTURE: cliente OpenAI falso para pruebas. Sin red ni claves. Nada de esto es evidencia del experimento."""
from types import SimpleNamespace

TEXTO_FIXTURE = (
    "FIXTURE: esta columna contiene el valor de la cantidad de los registros que se muestran en la tabla de prueba, "
    "y se usa para comprobar el flujo de la generación."
)


class ClienteFalso:
    """Imita `openai.OpenAI(...).chat.completions.create`. `respuestas` son textos o excepciones, en orden;
    al agotarse se repite la última. `llamadas` guarda los kwargs recibidos."""

    def __init__(self, respuestas: list | None = None, modelo: str = "fixture-modelo"):
        self.respuestas = list(respuestas) if respuestas else [TEXTO_FIXTURE]
        self.modelo = modelo
        self.llamadas: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._crear))

    def _crear(self, **kwargs):
        self.llamadas.append(kwargs)
        r = self.respuestas[min(len(self.llamadas) - 1, len(self.respuestas) - 1)]
        if isinstance(r, BaseException):
            raise r
        return SimpleNamespace(
            model=self.modelo,
            choices=[SimpleNamespace(message=SimpleNamespace(role="assistant", content=r))],
            usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2),
        )

    def texto(self, i: int = -1) -> str:
        """Todo el texto enviado en la llamada i (sistema + usuario)."""
        return "\n".join(m["content"] for m in self.llamadas[i]["messages"])
