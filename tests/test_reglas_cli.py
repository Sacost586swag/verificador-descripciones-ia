import builtins
import io
import json
import shutil
from pathlib import Path

from ia5.cli import main
from ia5.reglas import evaluar_reglas, veredicto
from tests.conftest import D_ERR, D_OK

SALIDA = Path("data/features/reglas.jsonl")


def test_veredicto(perfil, cfg_reglas, unidad_usd):
    assert veredicto(evaluar_reglas(D_ERR, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)) == "con_error"
    assert veredicto(evaluar_reglas(D_OK, perfil, "PRECIO_USD", unidad_usd, cfg_reglas)) == "sin_error"


def test_rules_escribe_jsonl(corpus_tmp):
    assert main(["rules"]) == 0
    filas = [json.loads(l) for l in SALIDA.read_text(encoding="utf-8").splitlines()]
    assert len(filas) == 10 and all(set(f) == {"id_descripcion", "resultados", "veredicto"} for f in filas)
    assert [f["id_descripcion"] for f in filas] == sorted(f["id_descripcion"] for f in filas)
    assert all(len(f["resultados"]) == 5 for f in filas)
    # el texto D_ERR de PRECIO_USD con unidad confirmada USD es con_error; D_OK es sin_error
    assert {f["veredicto"] for f in filas} == {"con_error", "sin_error"}


def test_rules_determinista(corpus_tmp):
    assert main(["rules"]) == 0
    primera = SALIDA.read_bytes()
    assert main(["rules"]) == 0
    assert SALIDA.read_bytes() == primera


def test_rules_no_lee_ni_escribe_anotaciones(corpus_tmp, monkeypatch):
    assert main(["rules"]) == 0
    sin_archivo = SALIDA.read_bytes()
    anot = Path("data/annotations")
    anot.mkdir(parents=True)
    (anot / "anotaciones_finales.csv").write_text("basura,sin,sentido\n", encoding="utf-8")
    abiertas = []
    original = io.open

    def espia(archivo, *a, **k):
        abiertas.append(str(archivo))
        return original(archivo, *a, **k)

    with monkeypatch.context() as m:
        m.setattr(builtins, "open", espia)
        m.setattr(io, "open", espia)
        assert main(["rules"]) == 0
    assert abiertas and not any("annotations" in a.replace("\\", "/") for a in abiertas)
    assert SALIDA.read_bytes() == sin_archivo
    assert (anot / "anotaciones_finales.csv").read_text(encoding="utf-8") == "basura,sin,sentido\n"


def test_rules_perfil_ausente(corpus_tmp, capsys):
    shutil.rmtree("data/profiles/FIXTURE_ventas")
    assert main(["rules"]) == 1
    assert "data/profiles/FIXTURE_ventas/FIXTURE_2024.json" in capsys.readouterr().err.replace("\\", "/")
    assert not SALIDA.exists()


def test_rules_enie_plegada_solo_con_h5_confirmada(corpus_tmp):
    ruta = Path("data/profiles/FIXTURE_matriculas/diagnostico.json")
    ruta.write_text(json.dumps({"anios": [], "hipotesis": [{"id": "H5", "estado": "confirmada"}]}), encoding="utf-8")
    from ia5.reglas import _plegar_enie
    assert _plegar_enie("FIXTURE_matriculas") is True and _plegar_enie("FIXTURE_ventas") is False


def test_rules_y_features_sin_descripciones_no_escriben(corpus_tmp, capsys):
    Path("data/descriptions/descriptions.jsonl").unlink()
    assert main(["rules"]) == 1 and main(["features"]) == 1
    assert "descripciones" in capsys.readouterr().err and not Path("data/features").exists()
