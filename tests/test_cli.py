import subprocess
import sys

import pytest

from ia5.cli import SUBCOMANDOS, main

NOMBRES = (
    "download normalize profile generate rules annotation-sheet merge-annotations "
    "features split augment train evaluate figures predict reproduce"
).split()


def test_help_lista_15(capsys):
    with pytest.raises(SystemExit) as salida:
        main(["--help"])
    assert salida.value.code == 0
    texto = capsys.readouterr().out
    for nombre in NOMBRES:
        assert nombre in texto
    assert len(SUBCOMANDOS) == 15
    assert list(SUBCOMANDOS) == NOMBRES


def test_stub_no_implementado(capsys):
    assert main(["reproduce"]) == 1
    assert "no implementado" in capsys.readouterr().err


def test_modulo_ejecutable():
    resultado = subprocess.run([sys.executable, "-m", "ia5", "--help"], capture_output=True)
    assert resultado.returncode == 0
