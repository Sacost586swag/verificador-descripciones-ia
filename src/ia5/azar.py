import numpy as np

SEMILLA = 42


def rng(semilla: int = SEMILLA) -> np.random.Generator:
    return np.random.default_rng(semilla)
