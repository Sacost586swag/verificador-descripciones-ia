"""Partición por familias sin fuga (spec 04, ENT-003/004/005/009/022).

Usa solo conteos y etiquetas finales. Nunca importa rasgos, reglas ni modelos, ni lee `models/`.
"""
import getpass
import hashlib
import itertools
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.model_selection import StratifiedGroupKFold

from ia5.azar import SEMILLA, rng
from ia5.config import ErrorConfig, cargar_entrenamiento
from ia5.normalizacion import _escribir
from ia5.registro import ErrorRegistro, descripciones_analisis

RUTA_SPLIT = Path("configs/split.yaml")
RUTA_FINALES = Path("data/annotations/anotaciones_finales.csv")


class ErrorParticion(Exception):
    def __init__(self, motivo: str, mejor_candidato: list[str] | None = None):
        super().__init__(motivo)
        self.motivo = motivo
        self.mejor_candidato = mejor_candidato


def hash_ids(ids) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def cargar_etiquetas_familias() -> pd.DataFrame:
    """`id_descripcion, familia_id, y` de las descripciones con `analisis: true`. Solo conteos y etiquetas."""
    regs = descripciones_analisis()
    if not regs:
        raise ErrorParticion("no hay descripciones con analisis=true y estado ok en data/descriptions/descriptions.jsonl")
    if not RUTA_FINALES.exists():
        raise ErrorParticion(f"faltan las anotaciones finales ({RUTA_FINALES.as_posix()}): ejecute merge-annotations")
    finales = pd.read_csv(RUTA_FINALES, dtype=str, keep_default_na=False)
    etiqueta = dict(zip(finales["id_descripcion"], finales["etiqueta_final"]))
    filas = [{"id_descripcion": r["id_descripcion"], "familia_id": r["familia_id"], "etiqueta": etiqueta.get(r["id_descripcion"], "")}
             for r in regs]
    df = pd.DataFrame(filas)
    sin = int((~df["etiqueta"].isin(["con_error", "sin_error"])).sum())
    if sin:
        raise ErrorParticion(f"faltan etiquetas finales en {sin} de {len(df)} descripciones; la partición no se arma con anotación incompleta")
    df["y"] = (df["etiqueta"] == "con_error").astype(int)
    return df[["id_descripcion", "familia_id", "y"]]


def resumen_familias(df: pd.DataFrame) -> dict[str, dict]:
    out = {}
    for fam, g in df.groupby("familia_id", sort=True):
        pos = int(g["y"].sum())
        out[str(fam)] = {"n": int(len(g)), "con_error": pos, "sin_error": int(len(g)) - pos}
    return out


def elegir_test(conteos: dict, criterios: dict, semilla: int = SEMILLA) -> list[str]:
    """Candidatos: combinaciones ordenadas de `n_familias_test` familias. Filtro por peso y clases mínimas. Se barajan con la
    semilla y se toma el primero. Sin candidatos, aborta con el más cercano al peso objetivo."""
    k, obj, tol, minimo = (criterios["n_familias_test"], criterios["proporcion_objetivo"], criterios["tolerancia"],
                           criterios["min_por_clase"])
    fams = sorted(f for f in conteos if f not in set(criterios.get("familias_no_test", [])))
    if len(fams) < k:
        raise ErrorParticion(f"hay {len(fams)} familias elegibles para test y se piden {k}")
    total = sum(c["n"] for c in conteos.values())
    tot_pos = sum(c["con_error"] for c in conteos.values())
    tot_neg = total - tot_pos
    candidatos, mejor = [], None
    for comb in itertools.combinations(fams, k):
        n = sum(conteos[f]["n"] for f in comb)
        pos = sum(conteos[f]["con_error"] for f in comb)
        peso = n / total
        dist = abs(peso - obj)
        if mejor is None or dist < mejor[0]:
            mejor = (dist, comb)
        if dist > tol or min(pos, n - pos) < minimo or min(tot_pos - pos, tot_neg - (n - pos)) < minimo:
            continue
        candidatos.append(comb)
    if not candidatos:
        raise ErrorParticion(
            f"ninguna combinación de {k} familias deja el test con peso {obj}±{tol} y al menos {minimo} ejemplos de cada clase "
            f"en test y en el resto; la más cercana al peso es {list(mejor[1])}. Amplíe la tolerancia de forma explícita "
            "(--tolerancia) y regístrelo en docs/decision_particion.md",
            mejor_candidato=list(mejor[1]))
    return sorted(candidatos[int(rng(semilla).permutation(len(candidatos))[0])])


def calcular_pliegues(df_train: pd.DataFrame, min_por_clase: int, semilla: int = SEMILLA, n_splits: int = 5) -> list[dict]:
    d = df_train.sort_values(["familia_id", "id_descripcion"]).reset_index(drop=True)
    if d["familia_id"].nunique() < n_splits:
        raise ErrorParticion(f"hay {d['familia_id'].nunique()} familias de entrenamiento y se piden {n_splits} pliegues")
    y, g = d["y"].to_numpy(), d["familia_id"].to_numpy()
    sgkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=semilla)
    pliegues = []
    for k, (_, va) in enumerate(sgkf.split(np.zeros(len(d)), y, g)):
        pos = int(y[va].sum())
        neg = len(va) - pos
        if min(pos, neg) < min_por_clase:
            raise ErrorParticion(f"el pliegue {k} deja {pos} con_error y {neg} sin_error en validación (mínimo {min_por_clase})")
        pliegues.append({"pliegue": k, "familias_validacion": sorted(str(f) for f in set(g[va]))})
    return pliegues


def proponer_particion(df: pd.DataFrame, criterios: dict) -> dict:
    conteos = resumen_familias(df)
    test = elegir_test(conteos, criterios, SEMILLA)
    train = sorted(set(conteos) - set(test))
    n_splits = criterios.get("n_splits", 5)
    if len(train) < n_splits:
        raise ErrorParticion(f"quedan {len(train)} familias de entrenamiento y se necesitan al menos {n_splits}")
    pliegues = calcular_pliegues(df[df["familia_id"].isin(train)], criterios["min_por_clase"], SEMILLA, n_splits)
    n_test = sum(conteos[f]["n"] for f in test)
    return {
        "semilla": SEMILLA, "congelado": False, "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "criterios": {k: criterios[k] for k in ("n_familias_test", "proporcion_objetivo", "tolerancia", "min_por_clase")}
        | {"n_splits": n_splits, "familias_no_test": list(criterios.get("familias_no_test", []))},
        "familias_test": test, "familias_train": train, "conteo_por_familia": conteos,
        "proporcion_test_real": n_test / len(df), "hash_descripciones": hash_ids(df["id_descripcion"]),
        "pliegues": pliegues, "historial": [],
    }


def validar_sin_fuga(split: dict) -> list[str]:
    errores = []
    test, train = set(split["familias_test"]), set(split["familias_train"])
    if test & train:
        errores.append(f"familias en test y entrenamiento a la vez: {sorted(test & train)}")
    vistas: list[str] = []
    for p in split["pliegues"]:
        val = set(p["familias_validacion"])
        if not val <= train:
            errores.append(f"pliegue {p['pliegue']}: validación con familias que no son de entrenamiento: {sorted(val - train)}")
        if val & test:
            errores.append(f"pliegue {p['pliegue']}: validación con familias de test: {sorted(val & test)}")
        vistas += sorted(val)
    if len(vistas) != len(set(vistas)):
        errores.append("una familia aparece en la validación de más de un pliegue")
    if set(vistas) != train:
        errores.append("la unión de las validaciones no es el conjunto de familias de entrenamiento")
    return errores


def escribir_split(split: dict, ruta: Path = RUTA_SPLIT, congelar: bool = False, forzar: bool = False,
                   motivo: str | None = None) -> None:
    errores = validar_sin_fuga(split)
    if errores:
        raise ErrorParticion("la partición tiene fuga: " + "; ".join(errores))
    historial = list(split.get("historial", []))
    if Path(ruta).exists():
        previo = yaml.safe_load(Path(ruta).read_text(encoding="utf-8")) or {}
        if previo.get("congelado"):
            if not forzar:
                raise ErrorParticion(f"{ruta} está congelado; para regenerarlo use --forzar --motivo TEXTO")
            if not motivo or not motivo.strip():
                raise ErrorParticion("--forzar exige --motivo con la razón escrita")
            historial = list(previo.get("historial", [])) + [{
                "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "motivo": motivo.strip(),
                "usuario": getpass.getuser()}]
    salida = {**split, "congelado": bool(congelar), "historial": historial}
    texto = yaml.safe_dump(salida, sort_keys=False, allow_unicode=True)
    _escribir(Path(ruta), lambda p: p.write_text(texto, encoding="utf-8", newline="\n"))


def comando_split(args) -> int:
    try:
        criterios = dict(cargar_entrenamiento()["particion"])
        if getattr(args, "tolerancia", None) is not None:
            criterios["tolerancia"] = float(args.tolerancia)
        if getattr(args, "n_familias_test", None):
            criterios["n_familias_test"] = int(args.n_familias_test)
        split = proponer_particion(cargar_etiquetas_familias(), criterios)
        escribir_split(split, congelar=bool(getattr(args, "congelar", False)), forzar=bool(getattr(args, "forzar", False)),
                       motivo=getattr(args, "motivo", None))
    except (ErrorConfig, ErrorParticion, ErrorRegistro, ValueError, OSError) as e:
        print(f"split: {e}", file=sys.stderr)
        return 1
    estado = "CONGELADO" if args.congelar else "ensayo (sin congelar)"
    print(f"split: {estado} -> {RUTA_SPLIT.as_posix()}")
    print(f"  test ({len(split['familias_test'])} familias, {split['proporcion_test_real']:.1%} de las descripciones): "
          + ", ".join(split["familias_test"]))
    for p in split["pliegues"]:
        print(f"  pliegue {p['pliegue']}: validación {', '.join(p['familias_validacion'])}")
    return 0
