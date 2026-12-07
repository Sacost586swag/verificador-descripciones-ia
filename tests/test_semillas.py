"""Toda la aleatoriedad del código lleva semilla explícita (REP-003)."""
import re
from pathlib import Path

import pytest

from ia5 import azar

SRC = Path(__file__).resolve().parent.parent / "src" / "ia5"
PROHIBIDOS = [
    (re.compile(r"random_state\s*=\s*None"), "random_state=None"),
    (re.compile(r"\bnp\.random\.(seed|rand|randn|randint|random|choice|shuffle|permutation|normal|uniform)\s*\("), "np.random global sin generador"),
    (re.compile(r"(?<![\w.])random\.(random|randint|choice|shuffle|sample|seed|uniform)\s*\("), "módulo random sin semilla"),
    (re.compile(r"default_rng\(\s*\)"), "default_rng() sin semilla"),
    (re.compile(r"RandomState\(\s*\)"), "RandomState() sin semilla"),
    (re.compile(r"\.sample\([^)]*\)(?![^\n]*random_state)"), ".sample() de pandas sin random_state"),
    (re.compile(r"\bshuffle\s*=\s*True(?![^\n]*random_state)"), "shuffle=True sin random_state en la misma sentencia"),
]


def _archivos():
    return sorted(SRC.rglob("*.py"))


def test_hay_codigo_que_revisar():
    assert len(_archivos()) > 20


@pytest.mark.parametrize("patron,nombre", PROHIBIDOS)
def test_sin_aleatoriedad_sin_semilla(patron, nombre):
    hallazgos = []
    for ruta in _archivos():
        for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
            if patron.search(linea) and not linea.lstrip().startswith("#"):
                hallazgos.append(f"{ruta.relative_to(SRC.parent.parent).as_posix()}:{n}: {linea.strip()}")
    assert not hallazgos, f"{nombre}:\n" + "\n".join(hallazgos)


def test_semilla_unica_y_generador_reproducible():
    assert azar.SEMILLA == 42
    assert azar.rng().integers(0, 10**9) == azar.rng(42).integers(0, 10**9)
    assert azar.rng(1).integers(0, 10**9) != azar.rng(2).integers(0, 10**9)


def test_la_semilla_de_la_configuracion_es_la_misma():
    import yaml
    cfg = yaml.safe_load((SRC.parent.parent / "configs" / "entrenamiento.yaml").read_text(encoding="utf-8"))
    assert cfg["semilla"] == cfg["bootstrap"]["semilla"] == cfg["permutacion"]["semilla"] == cfg["aumento"]["semilla"] == azar.SEMILLA
