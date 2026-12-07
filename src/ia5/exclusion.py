import re

import pandas as pd

from ia5.normalizacion import clave_canonica

# columnas_a_excluir envuelve cada patron (defecto y config) en (^|_)(?:p)(_|$) sobre la clave canonica:
# por token, nunca por subcadena ("construccion" no coincide con "ruc").
PATRONES_NOMBRE_DEFECTO = [
    r"ruc",
    r"cedulas?",
    r"identificacion(es)?",
    r"nombres?",
    r"apellidos?",
    r"razon_social",
]

_CORREO = r"[^@\s]+@[^@\s]+\.[^@\s]+"
_VALOR_IDENTIFICADOR = re.compile(rf"\d{{10}}|\d{{13}}|{_CORREO}")
# en un texto, 10 o 13 dígitos solo cuentan si no son parte de una cifra más larga
_PATRONES_TEXTO = (("ruc", re.compile(r"(?<!\d)\d{13}(?!\d)")), ("cedula", re.compile(r"(?<!\d)\d{10}(?!\d)")),
                   ("correo", re.compile(_CORREO)))


class ErrorIdentificador(Exception):
    """Una columna retenida parece contener cédulas, RUC o correos. El mensaje no lleva valores."""

    def __init__(self, columna: str):
        super().__init__(f"la columna {columna!r} contiene valores con formato de cédula, RUC o correo")
        self.columna = columna


def columnas_a_excluir(df: pd.DataFrame, familia: dict, patrones: list[str]) -> list[dict]:
    lista = {clave_canonica(c) for c in familia.get("columnas_excluidas") or []}
    permitidas = {clave_canonica(p["columna"]) for p in familia.get("columnas_permitidas") or []}
    excluidas = []
    for col in df.columns:
        clave = clave_canonica(col)
        if clave in permitidas:
            continue
        if clave in lista:
            excluidas.append({"nombre_original": col, "motivo": "lista"})
        elif any(re.search(rf"(^|_)(?:{p})(_|$)", clave, re.IGNORECASE) for p in patrones):
            excluidas.append({"nombre_original": col, "motivo": "patron_nombre"})
    return excluidas


def comprobar_contenido(df: pd.DataFrame, umbral: float) -> None:
    for col in df.columns:
        # ids leidos como float (912345678.0) se comparan como entero
        valores = df[col].dropna().map(lambda v: str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)).astype(str).str.strip()
        if len(valores) and valores.str.fullmatch(_VALOR_IDENTIFICADOR).mean() > umbral:
            raise ErrorIdentificador(col)


def motivo_dato_personal(texto: str) -> str | None:
    """'ruc', 'cedula' o 'correo' si el texto contiene ese formato (nunca el valor); None si está limpio."""
    return next((nombre for nombre, rx in _PATRONES_TEXTO if rx.search(texto)), None)


def texto_tiene_dato_personal(texto: str) -> bool:
    return motivo_dato_personal(texto) is not None
