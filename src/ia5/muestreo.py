from pathlib import Path

import pandas as pd

from ia5.azar import SEMILLA, rng
from ia5.exclusion import texto_tiene_dato_personal


def tomar_muestra(df: pd.DataFrame, n: int = 20, semilla: int = SEMILLA) -> pd.DataFrame:
    return df.sample(n=min(n, len(df)), random_state=rng(semilla)).sort_index()


def sin_dato_personal(muestra: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Descarta filas con 10 o 13 dígitos seguidos o un correo en cualquier celda (guarda de privacidad, regla 11).

    Se aplica DESPUÉS de tomar la muestra (semilla 42): la selección no cambia y solo se miran las 20 filas.
    """
    con_dato = muestra.apply(lambda col: col.map(lambda v: isinstance(v, str) and texto_tiene_dato_personal(v))).any(axis=1)
    return muestra[~con_dato], int(con_dato.sum())


def ruta_muestra(familia_id: str, archivo_id: str) -> Path:
    return Path("data/samples") / familia_id / f"{archivo_id}_muestra.csv"
