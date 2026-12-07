import json
from datetime import datetime

import pytest

from ia5.config import cargar_models
from ia5.perfilado import cargar_perfil
from ia5.piloto import RUTA_PILOTO, cargar_piloto, columnas_piloto, guardar_piloto, seleccionar_piloto
from ia5.prompts_es import cargar_prompts
from ia5.registro import leer_descripciones
from ia5.tipos import TIPOS_LOGICOS
from tests.fixtures.FIXTURE_entorno import instalar_fixture
from tests.test_generacion import ENTORNO, RAIZ, Montaje, cfg_prueba


def perfiles_juguete(n_familias=5, n_columnas=8):
    return [{"familia_id": f"fam_{i}", "archivo_id": f"fam_{i}_2025",
             "columnas": [{"clave": f"C{j}", "tipo_logico": TIPOS_LOGICOS[(i + j) % 4], "n_unicos": 5} for j in range(n_columnas)]}
            for i in range(n_familias)]


def test_mismo_piloto_semilla_42():
    assert seleccionar_piloto(perfiles_juguete()) == seleccionar_piloto(perfiles_juguete())
    assert seleccionar_piloto(perfiles_juguete(), semilla=7) != seleccionar_piloto(perfiles_juguete())


def test_veinte_columnas():
    piloto = seleccionar_piloto(perfiles_juguete())
    assert len(piloto) == 20
    assert len({(c["familia_id"], c["columna"]) for c in piloto}) == 20
    assert len(seleccionar_piloto(perfiles_juguete(1, 5))) == 5  # menos candidatas que n: todas


def test_cobertura_familias():
    piloto = seleccionar_piloto(perfiles_juguete())
    assert {c["familia_id"] for c in piloto} == {f"fam_{i}" for i in range(5)}
    assert len({c["tipo_logico"] for c in piloto}) == 4


def test_mas_de_veinte_familias_cubre_veinte_distintas():
    piloto = seleccionar_piloto(perfiles_juguete(30, 3))
    assert len({c["familia_id"] for c in piloto}) == 20


def test_guardar_y_cargar(tmp_path):
    ruta = tmp_path / "d" / "piloto.json"
    piloto = seleccionar_piloto(perfiles_juguete())
    guardar_piloto(piloto, ruta)
    d = cargar_piloto(ruta)
    assert d["semilla"] == 42 and d["columnas"] == piloto and datetime.fromisoformat(d["fecha_utc"])
    assert RUTA_PILOTO.as_posix() == "data/descriptions/piloto.json"


def test_piloto_reutiliza_json(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for i in range(7):
        instalar_fixture(tmp_path, f"fam_{i}", f"fam_{i}_2025")
    perfiles = [cargar_perfil(f"fam_{i}", f"fam_{i}_2025") for i in range(7)]
    guardar_piloto(seleccionar_piloto(perfiles))
    elegidas = {(c["familia_id"], c["columna"]) for c in cargar_piloto()["columnas"]}
    assert len(elegidas) == 20 and len(columnas_piloto()) == 20
    m = Montaje(cfg=cfg_prueba())
    from ia5.generacion import generar

    r = generar(m.cfg, cargar_prompts(RAIZ / "configs/prompts_es.yaml"), "sin_perfil", piloto=True, confirmar=True, entorno=ENTORNO,
                fabrica_autoddg=m.fabrica, dormir=lambda s: None, datos_origen="fixture")
    regs = leer_descripciones()
    assert r["ok"] == 60 and len(regs) == 60 and all(x["piloto"] is True and x["condicion"] == "sin_perfil" for x in regs)
    assert {(x["familia_id"], x["columna"]) for x in regs} == elegidas
