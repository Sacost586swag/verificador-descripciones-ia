"""Ninguna clave ni credencial en lo versionado (REP-005). Se revisa el código y los documentos del proyecto, no las herramientas
de terceros de `.kiro/skills`."""
import re
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
PATRONES = [re.compile(p) for p in (
    r"sk-[A-Za-z0-9_\-]{20,}", r"sk-or-v1-[A-Za-z0-9]{10,}", r"ghp_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{20,}",
    r"AKIA[0-9A-Z]{16}", r"AIza[0-9A-Za-z_\-]{35}", r"xox[baprs]-[A-Za-z0-9\-]{10,}",
    r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    r"(?i)(api[_-]?key|password|passwd|secret)\s*[:=]\s*['\"][A-Za-z0-9/+_\-]{16,}['\"]")]
REVISAR = ("src/", "tests/", "configs/", "docs/", "web/src/", "README.md", ".env.example", "pyproject.toml", "requirements.txt")


def _versionados() -> list[str]:
    r = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=RAIZ)
    if r.returncode != 0:
        pytest.skip("no es un repositorio git")
    return [f for f in r.stdout.splitlines() if f.startswith(REVISAR)]


def test_sin_patrones_de_clave():
    hallazgos = []
    for f in _versionados():
        ruta = RAIZ / f
        if not ruta.is_file() or ruta.stat().st_size > 5_000_000 or f == "tests/test_secretos.py":
            continue
        try:
            texto = ruta.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for p in PATRONES:
            if p.search(texto):
                hallazgos.append(f"{f}: {p.pattern}")
    assert not hallazgos, "posible clave o credencial versionada:\n" + "\n".join(hallazgos)


def test_env_ignorado_y_no_versionado():
    assert re.search(r"(?m)^\.env\s*$", (RAIZ / ".gitignore").read_text(encoding="utf-8"))
    assert ".env" not in subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=RAIZ).stdout.splitlines()


def test_env_example_sin_valores_secretos():
    lineas = [l for l in (RAIZ / ".env.example").read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#")]
    valores = dict(l.split("=", 1) for l in lineas)
    assert valores["OPENROUTER_API_KEY"] == ""  # solo nombres de variable, sin valor
    for nombre, valor in valores.items():
        if "KEY" in nombre or "TOKEN" in nombre or "SECRET" in nombre:
            assert valor in ("", "ollama"), f"{nombre} trae un valor: .env.example solo documenta nombres"


def test_datos_originales_no_versionados():
    versionados = subprocess.run(["git", "ls-files"], capture_output=True, text=True, cwd=RAIZ).stdout.splitlines()
    assert not [v for v in versionados if v.startswith(("data/raw/", "data/processed/"))]
