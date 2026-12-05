import io
import re
import unicodedata
from pathlib import Path

import pandas as pd


class ErrorLectura(Exception):
    """El CSV no se pudo decodificar con la codificación declarada, o tiene U+FFFD."""


class ErrorAlias(Exception):
    """Dos cabeceras de la misma tabla dan la misma clave canónica."""


def clave_canonica(nombre: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", nombre) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", "_", sin_tildes.upper()).strip("_")


def leer_csv(ruta: Path, codificacion: str, separador: str) -> pd.DataFrame:
    # utf-8 se lee como utf-8-sig: el archivo SRI 2026 trae BOM.
    codec = "utf-8-sig" if codificacion.lower().replace("_", "-") in ("utf-8", "utf8") else codificacion
    try:
        texto = Path(ruta).read_bytes().decode(codec)
        if "\ufffd" in texto:
            raise ValueError("contiene U+FFFD")
        df = pd.read_csv(io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False)
    except (ValueError, pd.errors.ParserError) as e:  # UnicodeDecodeError y EmptyDataError son ValueError
        raise ErrorLectura(f"{ruta}: no se pudo leer con codificación {codificacion!r} ({e})") from e
    return df.replace("", pd.NA)


def aplicar_alias(columnas: list[str], alias: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    claves, originales = [], {}
    for col in columnas:
        clave = clave_canonica(alias.get(col, col))
        if clave in originales:
            raise ErrorAlias(f"{originales[clave]!r} y {col!r} dan la misma clave {clave!r}")
        originales[clave] = col
        claves.append(clave)
    return claves, originales
