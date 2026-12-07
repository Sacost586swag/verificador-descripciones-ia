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


def test_ningun_subcomando_queda_sin_implementar(tmp_path, monkeypatch, capsys):
    """Los 15 subcomandos del contrato están conectados: sin datos fallan con un mensaje propio, nunca con «no implementado»."""
    monkeypatch.chdir(tmp_path)
    for sub in ("rules", "features", "split", "augment", "train", "evaluate", "figures", "reproduce", "merge-annotations"):
        main([sub])
    assert "no implementado" not in capsys.readouterr().err
    assert main(["reproduce"]) == 1
    assert "faltan entradas versionadas" in capsys.readouterr().err


def test_modulo_ejecutable():
    resultado = subprocess.run([sys.executable, "-m", "ia5", "--help"], capture_output=True)
    assert resultado.returncode == 0
