import re

import pandas as pd

from ia5.normalizacion import clave_canonica

# Regex por token sobre clave_canonica(nombre).lower(): "construccion" no coincide con "ruc".
PATRONES_NOMBRE_DEFECTO = [
    r"(^|_)ruc(_|$)",
    r"(^|_)cedula(_|$)",
    r"(^|_)identificacion(_|$)",
    r"(^|_)nombres?(_|$)",
    r"(^|_)apellidos?(_|$)",
    r"(^|_)razon_social(_|$)",
]

_CORREO = r"[^@\s]+@[^@\s]+\.[^@\s]+"
_VALOR_IDENTIFICADOR = re.compile(rf"\d{{10}}|\d{{13}}|{_CORREO}")
_TEXTO_DATO_PERSONAL = re.compile(rf"(?<!\d)(\d{{10}}|\d{{13}})(?!\d)|{_CORREO}")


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
        elif any(re.search(p, clave.lower()) for p in patrones):
            excluidas.append({"nombre_original": col, "motivo": "patron_nombre"})
    return excluidas


def comprobar_contenido(df: pd.DataFrame, umbral: float) -> None:
    for col in df.columns:
        valores = df[col].dropna().astype(str).str.strip()
        if len(valores) and valores.str.fullmatch(_VALOR_IDENTIFICADOR).mean() > umbral:
            raise ErrorIdentificador(col)


def texto_tiene_dato_personal(texto: str) -> bool:
    return _TEXTO_DATO_PERSONAL.search(texto) is not None
