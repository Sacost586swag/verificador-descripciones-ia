"""Perfiles de CSV subidos: solo en memoria y con tiempo de vida (INT-014). Nada se escribe en disco."""
import threading
import time
import uuid

from ia5.api import ajustes


class Almacen:
    def __init__(self, reloj=time.monotonic):
        self._reloj, self._datos, self._cerrojo = reloj, {}, threading.Lock()

    def _purgar(self) -> None:
        ahora = self._reloj()
        for k in [k for k, (vence, _) in self._datos.items() if vence <= ahora]:
            del self._datos[k]

    def guardar(self, perfil: dict) -> str:
        with self._cerrojo:
            self._purgar()
            perfil_id = uuid.uuid4().hex
            self._datos[perfil_id] = (self._reloj() + ajustes.ttl_perfil_min() * 60, perfil)
            return perfil_id

    def obtener(self, perfil_id: str) -> dict | None:
        with self._cerrojo:
            self._purgar()
            entrada = self._datos.get(perfil_id)
            return entrada[1] if entrada else None

    def __len__(self) -> int:
        with self._cerrojo:
            self._purgar()
            return len(self._datos)


ALMACEN = Almacen()
