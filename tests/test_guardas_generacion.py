import shutil
import subprocess
import sys
import textwrap

import pytest

import ia5.generacion as g
from ia5.cli import main
from ia5.generacion import GeneracionAbortada, generar
from ia5.piloto import RUTA_PILOTO, columnas_piloto, seleccionar_piloto
from ia5.perfilado import cargar_perfil
from ia5.prompts_es import cargar_prompts
from ia5.registro import RUTA_DESCRIPCIONES
from tests.fixtures.FIXTURE_entorno import instalar_fixture
from tests.test_generacion import ENTORNO, RAIZ, Montaje, cfg_prueba, columnas


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for f in ("fam_a", "fam_b"):
        instalar_fixture(tmp_path, f, f"{f}_2025")
    return tmp_path


def _masa(m, **kw):
    return generar(m.cfg, cargar_prompts(RAIZ / "configs/prompts_es.yaml"), "con_perfil", entorno=ENTORNO, fabrica_autoddg=m.fabrica,
                   dormir=lambda s: None, datos_origen="fixture", **kw)


def test_masa_sin_limite_aborta(entorno, monkeypatch):
    monkeypatch.setattr(g, "columnas_corpus", lambda: columnas("fam_a", "fam_b"))
    m = Montaje()
    assert m.cfg["max_llamadas"] == 0
    with pytest.raises(GeneracionAbortada, match="6") as e:
        _masa(m, confirmar=True)
    assert "max_llamadas" in str(e.value) and "--columnas" in str(e.value)
    assert m.llamadas() == 0 and not RUTA_DESCRIPCIONES.exists()
    assert _masa(m, confirmar=False)["pendientes"] == 6  # el ensayo solo informa
    m.cfg["max_llamadas"] = 5
    with pytest.raises(GeneracionAbortada):
        _masa(m, confirmar=True)
    m.cfg["max_llamadas"] = 6
    assert _masa(m, confirmar=True)["ok"] == 6


def test_limite_explicito_no_es_masa(entorno, monkeypatch):
    monkeypatch.setattr(g, "columnas_corpus", lambda: columnas("fam_a", "fam_b"))
    m = Montaje()
    assert _masa(m, confirmar=True, columnas_limite=1)["ok"] == 3


def test_cli_masa_sin_limite_sale_1(entorno, monkeypatch, capsys):
    shutil.copytree(RAIZ / "configs", entorno / "configs")
    monkeypatch.setattr(g, "columnas_corpus", lambda: columnas("fam_a", "fam_b"))
    monkeypatch.setattr(g, "crear_cliente", lambda *a, **k: pytest.fail("no debe crear clientes"))
    assert main(["generate", "--si"]) == 1
    assert "max_llamadas" in capsys.readouterr().err


def test_commit_distinto_aborta_antes_de_llamar(entorno, monkeypatch):
    m = Montaje()
    for valor in (None, "0" * 40):
        monkeypatch.setattr(g, "commit_autoddg", lambda v=valor: v)
        with pytest.raises(GeneracionAbortada, match="commit"):
            m.generar(columnas("fam_a"))
    assert m.llamadas() == 0
    _masa(m, confirmar=False, columnas=columnas("fam_a"))  # el ensayo no lo exige


def test_comprobar_clientes_avisa_id_de_claude(capsys):
    assert main(["generate", "--comprobar-clientes"]) == 0
    claude = next(l for l in capsys.readouterr().out.splitlines() if l.startswith("claude:"))
    assert "POR VERIFICAR" in claude and "T02-08" in claude


def test_piloto_sin_si_no_escribe_piloto_json(entorno, monkeypatch):
    for i in range(7):
        instalar_fixture(entorno, f"fam_{i}", f"fam_{i}_2025")
    perfiles = [cargar_perfil(f"fam_{i}", f"fam_{i}_2025") for i in range(7)]
    monkeypatch.setattr("ia5.piloto.perfiles_corpus", lambda: perfiles)
    m = Montaje()
    r = generar(m.cfg, cargar_prompts(RAIZ / "configs/prompts_es.yaml"), "con_perfil", piloto=True, confirmar=False, entorno=ENTORNO,
                fabrica_autoddg=m.fabrica, datos_origen="fixture")
    assert r["pendientes"] == 60 and not RUTA_PILOTO.exists()
    assert len(columnas_piloto()) == 20 and RUTA_PILOTO.exists()  # con guardar (por defecto) sí lo crea
    assert columnas_piloto(guardar=False) == columnas_piloto()
    assert seleccionar_piloto(perfiles)


def test_ningun_modulo_importa_autoddg_u_openai_al_cargar():
    codigo = textwrap.dedent("""
        import importlib, pkgutil, sys

        class Bloqueo:
            def find_spec(self, nombre, ruta=None, destino=None):
                if nombre.split(".")[0] in {"autoddg", "openai", "datamart_profiler", "dotenv"}:
                    raise ImportError(f"import de nivel superior prohibido: {nombre}")

        sys.meta_path.insert(0, Bloqueo())
        import ia5
        for m in pkgutil.walk_packages(ia5.__path__, "ia5."):
            if not m.name.endswith("__main__"):  # ejecutaría el CLI
                importlib.import_module(m.name)
        print("ok")
    """)
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", codigo], capture_output=True, text=True, cwd=RAIZ)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr[-800:]
