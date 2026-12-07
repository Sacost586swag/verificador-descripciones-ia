import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

RUTA_DESCRIPCIONES = Path("data/descriptions/descriptions.jsonl")
ESTADOS = ("ok", "fallo", "fallo_idioma", "omitido_datos_personales")
CONDICIONES = ("con_perfil", "sin_perfil")
ORIGENES = ("real", "fixture")

_TEXTO = lambda v: isinstance(v, str)  # noqa: E731
_NULO_O = lambda ok: lambda v: v is None or ok(v)  # noqa: E731
_ENTERO = lambda v: isinstance(v, int) and not isinstance(v, bool)  # noqa: E731
_NUMERO = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
_BOOL = lambda v: isinstance(v, bool)  # noqa: E731
_TEXTO_NO_VACIO = lambda v: isinstance(v, str) and v != ""  # noqa: E731

# (campo, predicado, esperado): orden = orden de las líneas del jsonl (design.md de la spec 02)
_ESQUEMA = (
    ("id_descripcion", lambda v: isinstance(v, str) and re.fullmatch(r"[0-9a-f]{16}", v), "16 hex"),
    ("familia_id", _TEXTO_NO_VACIO, "un texto"),
    ("archivo_id", _TEXTO_NO_VACIO, "un texto"),
    ("columna", _TEXTO_NO_VACIO, "un texto"),
    ("nombre_original", _TEXTO_NO_VACIO, "un texto"),
    ("modelo_alias", _TEXTO_NO_VACIO, "un texto"),
    ("modelo_id", _NULO_O(_TEXTO), "un texto o null"),
    ("modelo_version", _NULO_O(_TEXTO), "un texto o null"),
    ("proveedor", _NULO_O(_TEXTO), "un texto o null"),
    ("temperatura_solicitada", _NULO_O(_NUMERO), "un número o null"),
    ("temperatura_efectiva", _NULO_O(_NUMERO), "un número o null"),
    ("condicion", lambda v: v in CONDICIONES, f"uno de {CONDICIONES}"),
    ("description_words", _ENTERO, "un entero"),
    ("prompt", _TEXTO, "un texto"),
    ("system_message", _TEXTO, "un texto"),
    ("descripcion", _TEXTO, "un texto"),
    ("estado", lambda v: v in ESTADOS, f"uno de {ESTADOS}"),
    ("mensaje_error", _NULO_O(_TEXTO), "un texto o null"),
    ("intentos", _ENTERO, "un entero"),
    ("fecha_utc", _TEXTO_NO_VACIO, "un texto ISO 8601"),
    ("autoddg_commit", _TEXTO_NO_VACIO, "un texto"),
    ("autoddg_muestreo", _NULO_O(_BOOL), "true, false o null"),
    ("semilla_muestra", _ENTERO, "un entero"),
    ("piloto", _BOOL, "true o false"),
    ("analisis", _BOOL, "true o false"),
    ("datos_origen", lambda v: v in ORIGENES, f"uno de {ORIGENES}"),
)
CAMPOS_DESCRIPCION = tuple(c for c, _, _ in _ESQUEMA)


class ErrorRegistro(Exception):
    """Línea corrupta (`linea` >= 1) o registro inválido (`linea` == 0)."""

    def __init__(self, linea: int, mensaje: str = ""):
        super().__init__(mensaje or f"registro corrupto en la línea {linea}")
        self.linea = linea


def id_descripcion(familia_id: str, archivo_id: str, columna: str, modelo_alias: str, condicion: str) -> str:
    return hashlib.sha256("|".join((familia_id, archivo_id, columna, modelo_alias, condicion)).encode("utf-8")).hexdigest()[:16]


def validar_descripcion(reg: dict) -> list[str]:
    errores = []
    for campo, ok, esperado in _ESQUEMA:
        if campo not in reg:
            errores.append(f"{campo}: es obligatorio")
        elif not ok(reg[campo]):
            errores.append(f"{campo}: debe ser {esperado}, no {reg[campo]!r}")
    return errores


def leer_descripciones(ruta: Path = RUTA_DESCRIPCIONES) -> list[dict]:
    if not Path(ruta).exists():
        return []
    regs = []
    for n, linea in enumerate(Path(ruta).read_text(encoding="utf-8").splitlines(), start=1):
        if not linea.strip():
            continue
        try:
            reg = json.loads(linea)
        except json.JSONDecodeError as e:
            raise ErrorRegistro(n, f"{ruta}: línea {n} corrupta ({e.msg})") from e
        if not isinstance(reg, dict):
            raise ErrorRegistro(n, f"{ruta}: línea {n} no es un objeto JSON")
        regs.append(reg)
    return regs


def anadir_descripcion(registro: dict, ruta: Path = RUTA_DESCRIPCIONES) -> None:
    errores = validar_descripcion(registro)
    if errores:
        raise ErrorRegistro(0, "registro inválido: " + "; ".join(errores))
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def ultimo_por_id(regs: list[dict]) -> dict[str, dict]:
    """La última línea con un id gana: así un `ok` posterior reemplaza a un `fallo` anterior."""
    return {r["id_descripcion"]: r for r in regs}


def descripciones_analisis(ruta: Path = RUTA_DESCRIPCIONES) -> list[dict]:
    return [r for r in ultimo_por_id(leer_descripciones(ruta)).values() if r["estado"] == "ok" and r["analisis"] is True]


def reescribir_descripciones(regs: list[dict], ruta: Path = RUTA_DESCRIPCIONES) -> None:
    ruta = Path(ruta)
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=ruta.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            for r in regs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def verificar_registro(ruta: Path = RUTA_DESCRIPCIONES, piloto: dict | None = None, modelos=None) -> dict:
    """Integridad del jsonl (T02-20). Lanza ErrorRegistro si hay una línea corrupta.

    Los conteos van por id (última línea de cada id). `piloto_completo`: para alguna condición, todas las columnas de
    piloto.json y todos los `modelos` (por defecto, los vistos en las líneas piloto) tienen su última línea en `ok`.
    """
    regs = leer_descripciones(ruta)
    ultimos = ultimo_por_id(regs)
    oks = Counter(r["id_descripcion"] for r in regs if r["estado"] == "ok")
    resultado = {
        "n_lineas": len(regs), "n_ids": len(ultimos),
        "por_modelo": dict(Counter(r["modelo_alias"] for r in ultimos.values())),
        "por_familia": dict(Counter(r["familia_id"] for r in ultimos.values())),
        "por_estado": dict(Counter(r["estado"] for r in ultimos.values())),
        "duplicados_ok": sum(n - 1 for n in oks.values() if n > 1),
        "no_ok": [i for i, r in ultimos.items() if r["estado"] != "ok"],
        "errores_esquema": [f"línea {n}: {e}" for n, r in enumerate(regs, start=1) for e in validar_descripcion(r)],
        "piloto_completo": None,
    }
    if piloto is not None:
        lineas = [r for r in ultimos.values() if r["piloto"]]
        aliases = set(modelos) if modelos else {r["modelo_alias"] for r in lineas}
        columnas = {(c["familia_id"], c["columna"]) for c in piloto["columnas"]}
        resultado["piloto_completo"] = bool(aliases) and any(
            {(r["familia_id"], r["columna"], r["modelo_alias"]) for r in lineas if r["condicion"] == cond and r["estado"] == "ok"}
            >= {(f, c, m) for f, c in columnas for m in aliases}
            for cond in {r["condicion"] for r in lineas})
    return resultado
