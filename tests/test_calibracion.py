import json
from pathlib import Path

import yaml

import ia5.reglas as reglas
from ia5.cli import main

TEXTO_SIN = "El máximo es 83.230"  # 1,5 % sobre el real: solo coincide con tolerancia >= 0,02
TEXTO_CON = "El máximo es 90.200"  # 10 % sobre el real: nunca coincide


def preparar(split: dict | None):
    """Dos familias, cada una con PRECIO_USD de m1 (TEXTO_SIN) y m2 (TEXTO_CON), todas etiquetadas."""
    ruta = Path("data/descriptions/descriptions.jsonl")
    regs = [json.loads(l) for l in ruta.read_text(encoding="utf-8").splitlines()]
    regs = [r for r in regs if r["columna"] == "PRECIO_USD"]
    for r in regs:
        r["descripcion"] = TEXTO_SIN if r["modelo_alias"] == "m1" else TEXTO_CON
    ruta.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in regs), encoding="utf-8")
    Path("data/annotations").mkdir(parents=True)
    Path("data/annotations/anotaciones_finales.csv").write_text(
        "id_descripcion,etiqueta_final\n" + "".join(
            f"{r['id_descripcion']},{'sin_error' if r['modelo_alias'] == 'm1' else 'con_error'}\n" for r in regs),
        encoding="utf-8")
    if split is not None:
        Path("configs/split.yaml").write_text(yaml.safe_dump(split), encoding="utf-8")
    return regs


def calibrado():
    return yaml.safe_load(Path("configs/reglas.yaml").read_text(encoding="utf-8"))["calibrado"]


def test_calibrar_sin_split_aborta(corpus_tmp):
    preparar(None)
    antes = Path("configs/reglas.yaml").read_bytes()
    assert main(["rules", "--calibrar"]) == 1
    assert Path("configs/reglas.yaml").read_bytes() == antes


def test_calibrar_split_no_congelado_aborta(corpus_tmp, capsys):
    preparar({"congelado": False, "familias_train": ["FIXTURE_matriculas"], "familias_test": ["FIXTURE_ventas"]})
    antes = Path("configs/reglas.yaml").read_bytes()
    assert main(["rules", "--calibrar"]) == 1
    assert "configs/split.yaml no está congelado" in capsys.readouterr().err
    assert Path("configs/reglas.yaml").read_bytes() == antes


def test_calibrar_solo_familias_train(corpus_tmp, monkeypatch):
    preparar({"congelado": True, "familias_train": ["FIXTURE_matriculas"], "familias_test": ["FIXTURE_ventas"]})
    vistas = []
    original = reglas.evaluar_reglas
    monkeypatch.setattr(reglas, "evaluar_reglas", lambda d, p, *a, **k: (vistas.append(p["familia_id"]), original(d, p, *a, **k))[1])
    assert main(["rules", "--calibrar"]) == 0
    assert set(vistas) == {"FIXTURE_matriculas"}
    assert calibrado()["familias_train"] == ["FIXTURE_matriculas"]


def test_calibrar_elige_mejor_f1(corpus_tmp):
    preparar({"congelado": True, "familias_train": ["FIXTURE_matriculas"], "familias_test": ["FIXTURE_ventas"]})
    antes = Path("configs/reglas.yaml").read_text(encoding="utf-8")
    assert main(["rules", "--calibrar"]) == 0
    c = calibrado()
    assert c["valores"]["tolerancia_relativa"] == 0.02 and c["valores"]["f1"] == 1.0  # 0,05 empata: gana el menor
    despues = Path("configs/reglas.yaml").read_text(encoding="utf-8")
    assert despues.startswith(antes.split("calibrado:")[0]) and "tolerancia_relativa: 0.01" in despues


def test_calibrar_sin_etiquetas_no_escribe(corpus_tmp, capsys):
    preparar({"congelado": True, "familias_train": ["FIXTURE_matriculas"], "familias_test": []})
    Path("data/annotations/anotaciones_finales.csv").write_text("id_descripcion,etiqueta_final\n", encoding="utf-8")
    assert main(["rules", "--calibrar"]) == 1
    assert calibrado() is None


def test_calibrar_tolerancia_empate_elige_el_menor(perfil, cfg_reglas):
    caso = {"id_descripcion": "a", "descripcion": "Precio en dólares.", "perfil": perfil, "columna": "PRECIO_USD",
            "unidad": None, "familia_id": "FIXTURE_matriculas"}
    r = reglas.calibrar_tolerancia([caso], {"a": 0}, cfg_reglas)
    assert r["tolerancia_relativa"] == 0.0 and len(r["rejilla"]) == 5
