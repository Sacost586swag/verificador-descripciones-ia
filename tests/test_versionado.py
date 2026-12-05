import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent


@pytest.mark.skipif(shutil.which("git") is None, reason="git no está en PATH")
@pytest.mark.parametrize("ruta,ignorada", [
    ("data/raw/x", True),
    ("data/processed/x", True),
    ("data/profiles/x.json", False),
    ("data/samples/x.csv", False),
])
def test_rutas_ignoradas_por_git(ruta, ignorada):
    # una llamada por ruta: con varias, `check-ignore -q` devuelve 0 si alguna se ignora
    r = subprocess.run(["git", "check-ignore", "-q", ruta], cwd=RAIZ)
    assert r.returncode == (0 if ignorada else 1)
