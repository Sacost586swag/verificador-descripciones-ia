"""Parámetros de la API local. Valores por defecto propuestos (T05-03); se pueden cambiar con variables de entorno."""
import os

TAMANO_MAX_MB_DEFECTO = 50
TTL_PERFIL_MIN_DEFECTO = 30
ORIGENES_CORS = ("http://127.0.0.1:5173", "http://localhost:5173")


def _entero(nombre: str, defecto: int) -> int:
    try:
        v = int(os.environ.get(nombre, defecto))
    except ValueError:
        return defecto
    return v if v > 0 else defecto


def tamano_max_mb() -> int:
    return _entero("IA5_TAMANO_MAX_MB", TAMANO_MAX_MB_DEFECTO)


def ttl_perfil_min() -> int:
    return _entero("IA5_TTL_PERFIL_MIN", TTL_PERFIL_MIN_DEFECTO)
