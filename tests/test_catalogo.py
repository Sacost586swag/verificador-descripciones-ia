import re
from pathlib import Path

from ia5.catalogo import CATALOGO, COLUMNAS_ERR, TIPOS_ERROR

GUIA = Path("docs/guia_anotacion.md").read_text(encoding="utf-8")


def _seccion(inicio: str, fin: str) -> str:
    return GUIA.split(inicio, 1)[1].split(fin, 1)[0]


def test_codigos_iguales_a_guia():
    s5 = _seccion("## 5. Los cinco tipos de error", "### Fuera del catálogo")
    assert set(re.findall(r"^### ([A-Z_]+)$", s5, re.M)) == set(TIPOS_ERROR)


def test_columnas_err_iguales_a_guia():
    s7 = _seccion("## 7. Columnas del CSV de anotación", "Reglas de validación")
    assert tuple(re.findall(r"^\| `(err_[A-Z_]+)`", s7, re.M)) == COLUMNAS_ERR


def test_catalogo_tiene_definicion():
    assert set(CATALOGO) == set(TIPOS_ERROR)
    assert all(v["nombre"] and v["definicion"] for v in CATALOGO.values())


def test_columnas_err_en_hoja():
    from ia5.anotacion import COLUMNAS_HOJA
    assert [c for c in COLUMNAS_HOJA if c.startswith("err_")] == list(COLUMNAS_ERR)
