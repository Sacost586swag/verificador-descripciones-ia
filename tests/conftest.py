import json
import shutil
from pathlib import Path

import pytest
import yaml

RAIZ = Path(__file__).resolve().parent.parent
FIXTURES = RAIZ / "tests" / "fixtures"

D_ERR = "Precio en miles de dólares. El máximo es 85 mil y el mínimo 4.500. Además, 31,6 % del total. Datos de 2017 a 2025."
D_OK = "Precio en dólares. El máximo es 82.000 y el mínimo 4.500. Datos de 2024."


@pytest.fixture
def perfil():
    return json.loads((FIXTURES / "FIXTURE_perfil_juguete.json").read_text(encoding="utf-8"))


@pytest.fixture
def cfg_reglas():
    return yaml.safe_load((RAIZ / "configs" / "reglas.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def unidad_usd():
    return {"unidad": "USD", "factor": 1.0}


@pytest.fixture
def corpus_tmp(tmp_path, monkeypatch):
    """Corpus de juguete en tmp_path: 2 familias, perfiles, units, reglas y 10 descripciones FIXTURE."""
    monkeypatch.chdir(tmp_path)
    perfil = json.loads((FIXTURES / "FIXTURE_perfil_juguete.json").read_text(encoding="utf-8"))
    for fam in ("FIXTURE_matriculas", "FIXTURE_ventas"):
        ruta = tmp_path / "data" / "profiles" / fam / "FIXTURE_2024.json"
        ruta.parent.mkdir(parents=True)
        ruta.write_text(json.dumps({**perfil, "familia_id": fam}, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "configs").mkdir()
    shutil.copy(RAIZ / "configs" / "reglas.yaml", tmp_path / "configs" / "reglas.yaml")
    shutil.copy(FIXTURES / "FIXTURE_sources.yaml", tmp_path / "configs" / "sources.yaml")
    unidades = [{"familia_id": fam, "columna": "PRECIO_USD", "unidad": "USD", "factor": 1, "estado": "confirmada",
                 "fuente": {"archivo": "FIXTURE_diccionario.xlsx", "hoja": "Diccionario", "referencia": "fila 1"}}
                for fam in ("FIXTURE_matriculas", "FIXTURE_ventas")]
    (tmp_path / "configs" / "units.yaml").write_text(yaml.safe_dump({"unidades": unidades}), encoding="utf-8")
    destino = tmp_path / "data" / "descriptions" / "descriptions.jsonl"
    destino.parent.mkdir(parents=True)
    shutil.copy(FIXTURES / "FIXTURE_descripciones.jsonl", destino)
    return tmp_path
