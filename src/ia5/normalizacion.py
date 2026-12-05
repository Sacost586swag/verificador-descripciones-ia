import io
import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd


class ErrorLectura(Exception):
    """El CSV no se pudo decodificar con la codificación declarada, o tiene U+FFFD."""


class ErrorDecimal(Exception):
    """Más valores no interpretables como decimal que la tolerancia (porcentaje)."""


class ErrorAlias(Exception):
    """Dos cabeceras de la misma tabla dan la misma clave canónica."""


class ErrorFecha(Exception):
    """Fechas sin interpretar sobre la tolerancia, o que contradicen el formato declarado."""

    def __init__(self, mensaje: str, ejemplos: list[str]):
        super().__init__(f"{mensaje}: {ejemplos}")
        self.ejemplos = ejemplos


# formato -> (regex, posiciones de dia, mes y anio en los grupos). Dia y mes aceptan 1-2 digitos (SRI).
_FORMATOS_FECHA = {
    "DD/MM/AAAA": (re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$"), (1, 2, 3)),
    "MM/DD/AAAA": (re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$"), (2, 1, 3)),
    "AAAA-MM-DD": (re.compile(r"^(\d{4})-(\d{2})-(\d{2})$"), (3, 2, 1)),
}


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


def normalizar_fecha(serie: pd.Series, formato: str, tolerancia: int) -> pd.Series:
    """Pasa a ISO con el formato declarado; nunca autodetecta DD/MM frente a MM/DD."""
    patron, (i_dia, i_mes, i_anio) = _FORMATOS_FECHA[formato]
    resultado, fallos, contradicen = [], [], []
    for valor in serie:
        iso = pd.NA
        if not pd.isna(valor):
            m = patron.match(str(valor))
            if m and "/" in formato and int(m[i_mes]) > 12:
                contradicen.append(str(valor))
            else:
                try:
                    if not m:
                        raise ValueError
                    iso = date(int(m[i_anio]), int(m[i_mes]), int(m[i_dia])).isoformat()
                except ValueError:
                    fallos.append(str(valor))
        resultado.append(iso)
    if contradicen:
        raise ErrorFecha(f"valores que contradicen el formato {formato}", contradicen[:10])
    if len(fallos) > tolerancia:
        raise ErrorFecha(f"{len(fallos)} fechas sin interpretar con {formato} (tolerancia {tolerancia})", fallos[:10])
    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_decimal(serie: pd.Series, decimal: str, miles: str | None, tolerancia: float) -> pd.Series:
    """Texto a float con separadores declarados. `tolerancia` es el porcentaje de fallos sobre no nulos."""
    texto = serie.astype("string")
    if miles:
        texto = texto.str.replace(miles, "", regex=False)
    if decimal != ".":
        # Un "." suelto no es separador declarado: sin esto "1.234" se leería como 1.234 en silencio.
        texto = texto.str.replace(".", "!", regex=False).str.replace(decimal, ".", regex=False)
    numeros = pd.to_numeric(texto, errors="coerce").astype(float)
    n_fallos = int((numeros.isna() & serie.notna()).sum())
    pct = 100 * n_fallos / serie.notna().sum() if n_fallos else 0.0
    if pct > tolerancia:
        raise ErrorDecimal(f"{n_fallos} valores no interpretables ({pct:.2f} %) superan la tolerancia de {tolerancia} %")
    return numeros
