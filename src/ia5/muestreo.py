from pathlib import Path

import pandas as pd

from ia5.azar import SEMILLA, rng


def tomar_muestra(df: pd.DataFrame, n: int = 20, semilla: int = SEMILLA) -> pd.DataFrame:
    return df.sample(n=min(n, len(df)), random_state=rng(semilla)).sort_index()


def ruta_muestra(familia_id: str, archivo_id: str) -> Path:
    return Path("data/samples") / familia_id / f"{archivo_id}_muestra.csv"
