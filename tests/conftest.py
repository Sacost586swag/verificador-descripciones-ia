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


_PROTEGIDOS = ("reports", "models", "data/annotations", "configs/split.yaml")


def _instantanea() -> dict:
    out = {}
    for p in _PROTEGIDOS:
        ruta = RAIZ / p
        if ruta.is_file():
            out[p] = (ruta.stat().st_mtime_ns,)
        elif ruta.is_dir():
            out[p] = tuple(sorted((str(f.relative_to(ruta)), f.stat().st_mtime_ns) for f in ruta.rglob("*") if f.is_file()))
        else:
            out[p] = None
    return out


@pytest.fixture(scope="session", autouse=True)
def _rutas_reales_intactas():
    """Ninguna prueba toca reports/, models/, data/annotations/ ni configs/split.yaml reales."""
    antes = _instantanea()
    yield
    assert _instantanea() == antes, "una prueba modificó rutas reales protegidas (reports/models/annotations/split)"


def escribir_escenario_04(raiz: Path, n_familias: int = 15, n_por_familia: int = 12, revisado: bool = True,
                          origen: str = "fixture", coherente: bool = False) -> dict:
    """Escribe en `raiz` un proyecto de juguete FIXTURE para el spec 04 y devuelve las listas generadas."""
    import numpy as np
    import pandas as pd

    from ia5.anotacion import COLUMNAS_FINALES
    from ia5.catalogo import COLUMNAS_ERR, TIPOS_ERROR
    from ia5.rasgos import COLUMNAS_META, COLUMNAS_X
    from ia5.registro import id_descripcion

    rng = np.random.default_rng(0)
    perfil = json.loads((FIXTURES / "FIXTURE_perfil_juguete.json").read_text(encoding="utf-8"))
    familias = [f"FIXTURE_F{i + 1:02d}" for i in range(n_familias)]
    modelos = ("FIXTURE_M1", "FIXTURE_M2", "FIXTURE_M3")
    n_cols = max(n_por_familia // len(modelos), 1)
    descripciones, feats, finales, reglas = [], [], [], []
    for fi, fam in enumerate(familias):
        ruta = raiz / "data" / "profiles" / fam / "FIXTURE_2024.json"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps({**perfil, "familia_id": fam}, ensure_ascii=False), encoding="utf-8")
        for i in range(n_por_familia):
            col, mod = f"FIXTURE_C{i // len(modelos) + 1}", modelos[i % len(modelos)]
            y = int((i * 5 + fi) % 3 == 0)
            if coherente:  # columnas del perfil de juguete y texto que depende de la etiqueta
                col = ("PRECIO_USD", "FECHA_REGISTRO", "COMBUSTIBLE", "COD_ZONA")[(i // len(modelos)) % 4]
            ide = id_descripcion(fam, "FIXTURE_2024", col, mod, "con_perfil")
            descripciones.append({
                "id_descripcion": ide, "familia_id": fam, "archivo_id": "FIXTURE_2024", "columna": col, "nombre_original": col,
                "modelo_alias": mod, "modelo_id": mod, "modelo_version": None, "proveedor": None,
                "temperatura_solicitada": None, "temperatura_efectiva": None, "condicion": "con_perfil",
                "description_words": 100, "prompt": "FIXTURE prompt", "system_message": "FIXTURE sistema",
                "descripcion": (f"{D_ERR if y else D_OK} Registro {chr(65 + i % 5)}" if coherente
                                else f"FIXTURE descripción {fam} {col} {mod}"), "estado": "ok", "mensaje_error": None, "intentos": 1,
                "fecha_utc": "2026-01-01T00:00:00+00:00", "autoddg_commit": "FIXTURE", "autoddg_muestreo": False,
                "semilla_muestra": 42, "piloto": False, "analisis": True, "datos_origen": origen})
            x = {c: float(rng.random()) for c in COLUMNAS_X}
            x["x_n_cifras_sin_respaldo"] = 2.0 * y + (i % 2)
            x["x_frac_cifras_sin_respaldo"] = 0.5 * y + 0.1 * float(rng.random())
            feats.append({"id_descripcion": ide, "familia_id": fam, "columna_id": f"{fam}:{col}", "modelo_alias": mod,
                          "datos_origen": origen, "sintetico": 0, **x})
            tipo = TIPOS_ERROR[i % len(TIPOS_ERROR)]
            fila = {c: "" for c in COLUMNAS_FINALES} | {
                "id_descripcion": ide, "otro_error": 0, "etiqueta_final": "con_error" if y else "sin_error",
                "n_anotadores": 1, "doble": 0, "fuente_etiqueta": "unico",
                "fragmento_error_final": "FIXTURE fragmento" if y else ""}
            fila.update({c: int(y and c == f"err_{tipo}") for c in COLUMNAS_ERR})
            finales.append(fila)
            acierto = (y == 1 and rng.random() < 0.6) or (y == 0 and rng.random() < 0.1)
            reglas.append({"id_descripcion": ide, "veredicto": "con_error" if acierto else "sin_error", "resultados": [
                {"tipo": t, "regla_id": f"{t}.x" if acierto and t == tipo else None, "activada": bool(acierto and t == tipo),
                 "evaluable": not (t == "UNIDADES" and i % 4 == 0), "fragmentos": [], "valor_citado": None,
                 "valor_esperado": None, "explicacion": ""} for t in TIPOS_ERROR]})
    for sub in ("data/descriptions", "data/annotations", "data/features", "configs"):
        (raiz / sub).mkdir(parents=True, exist_ok=True)
    (raiz / "data/descriptions/descriptions.jsonl").write_text(
        "".join(json.dumps(d, ensure_ascii=False) + "\n" for d in descripciones), encoding="utf-8")
    pd.DataFrame(finales, columns=list(COLUMNAS_FINALES)).to_csv(raiz / "data/annotations/anotaciones_finales.csv", index=False)
    pd.DataFrame(feats, columns=list(COLUMNAS_META + COLUMNAS_X)).to_csv(raiz / "data/features/features.csv", index=False)
    (raiz / "data/features/reglas.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in reglas), encoding="utf-8")
    cfg = yaml.safe_load((RAIZ / "configs" / "entrenamiento.yaml").read_text(encoding="utf-8"))
    cfg["arbol_decision"] = {"criterion": ["gini"], "max_depth": [2, 3], "min_samples_leaf": [1, 3], "min_samples_split": [2],
                             "class_weight": [None, "balanced"], "ccp_alpha": [0.0]}
    cfg["random_forest"] = {"n_estimators": [20], "max_depth": [3], "min_samples_leaf": [1, 3], "max_features": ["sqrt"],
                            "class_weight": [None]}
    cfg["bootstrap"]["B"], cfg["permutacion"]["n_repeats"] = 50, 2
    cfg["particion"]["min_por_clase"] = 2
    cfg["aumento"]["proporciones"] = [0.5]
    cfg["revision"] = ({"estado": "revisado", "revisado_por": "FIXTURE_persona", "fecha": "2026-01-01"} if revisado
                       else {"estado": "POR REVISAR", "revisado_por": None, "fecha": None})
    (raiz / "configs/entrenamiento.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    if coherente:  # reglas y features salen del código real, no de números sueltos: así `reproduce` puede regenerarlos
        from ia5.rasgos import ejecutar_features
        from ia5.reglas import ejecutar_rules
        shutil.copy(RAIZ / "configs" / "reglas.yaml", raiz / "configs" / "reglas.yaml")
        assert Path.cwd().resolve() == Path(raiz).resolve(), "el escenario coherente se escribe con cwd = raiz"
        assert ejecutar_rules() == 0 and ejecutar_features() == 0
    return {"familias": familias, "modelos": list(modelos), "n_por_familia": n_por_familia}


@pytest.fixture
def escenario_04(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    escribir_escenario_04(tmp_path)
    return tmp_path


@pytest.fixture
def split_04(escenario_04):
    """Escenario 04 con `configs/split.yaml` congelado en tmp_path."""
    from ia5.config import cargar_entrenamiento, cargar_split
    from ia5.particion import cargar_etiquetas_familias, escribir_split, proponer_particion

    s = proponer_particion(cargar_etiquetas_familias(), dict(cargar_entrenamiento()["particion"]))
    escribir_split(s, congelar=True)
    return cargar_split()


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
