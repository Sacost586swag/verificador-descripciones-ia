"""`reproduce` y `reproduce --check` (spec 06, REP-004, 012, 015, 017).

Regenera reglas, features, métricas y figuras desde los archivos versionados, sin red, sin claves y sin `data/raw/`, y compara con
lo versionado. Escribe en un directorio temporal; solo con `--actualizar` reescribe `reports/`. No importa AutoDDG.
"""
import json
import re
import subprocess
import sys
import tempfile
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from ia5.config import ErrorConfig
from ia5.entrenamiento import ErrorDatos, ErrorVersion, comando_train
from ia5.evaluacion import ErrorEvaluacion, TOLERANCIA_REPRODUCCION, calcular_evaluacion, escribir_reportes
from ia5.figuras import FIGURAS, generar_figuras
from ia5.normalizacion import _escribir
from ia5.particion import ErrorParticion
from ia5.perfilado import dumps_determinista
from ia5.registro import ErrorRegistro

ENTRADAS = ("data/descriptions/descriptions.jsonl", "data/annotations/anotaciones_finales.csv", "data/features/features.csv",
            "data/features/reglas.jsonl", "configs/split.yaml", "configs/entrenamiento.yaml", "configs/reglas.yaml",
            "models/metadatos.json", "models/mejor_modelo.json", "reports/metrics.json")
IGNORAR = {"meta.generado_utc", "meta.git_commit"}
MATRICES = ("reports/figures/fig02_matriz_absoluta.png", "reports/figures/fig03_matriz_normalizada.png", "reports/matriz_confusion.md")
TAMANO_MAX_GIT_MB = 50  # POR DECIDIR (T06-19): umbral de aviso, no de bloqueo


def comparar(esperado, obtenido, tol: float = TOLERANCIA_REPRODUCCION["reales"], ruta: str = "") -> list[dict]:
    """Diferencias entre dos estructuras JSON. Conteos y textos exactos; reales con tolerancia absoluta."""
    def dif(motivo=None):
        return [{"clave": ruta or "<raíz>", "esperado": esperado, "obtenido": obtenido, "tolerancia": tol if motivo is None else motivo}]

    if ruta in IGNORAR:
        return []
    if isinstance(esperado, dict) and isinstance(obtenido, dict):
        out = []
        for k in sorted(set(esperado) | set(obtenido)):
            sub = f"{ruta}.{k}" if ruta else str(k)
            if k not in esperado or k not in obtenido:
                out.append({"clave": sub, "esperado": esperado.get(k, "<ausente>"), "obtenido": obtenido.get(k, "<ausente>"), "tolerancia": None})
            else:
                out += comparar(esperado[k], obtenido[k], tol, sub)
        return out
    if isinstance(esperado, list) and isinstance(obtenido, list):
        if len(esperado) != len(obtenido):
            return [{"clave": f"{ruta}.len", "esperado": len(esperado), "obtenido": len(obtenido), "tolerancia": 0}]
        return [d for i, (a, b) in enumerate(zip(esperado, obtenido)) for d in comparar(a, b, tol, f"{ruta}[{i}]")]
    if isinstance(esperado, bool) or isinstance(obtenido, bool) or esperado is None or obtenido is None:
        return [] if esperado is obtenido else dif()
    if isinstance(esperado, (int, float)) and isinstance(obtenido, (int, float)):
        exactos = isinstance(esperado, int) and isinstance(obtenido, int)
        return [] if (esperado == obtenido if exactos else abs(esperado - obtenido) <= tol) else dif(0 if exactos else tol)
    return [] if esperado == obtenido else dif(0)


def _comparar_features(committed: Path, nuevo: Path) -> list[dict]:
    a, b = pd.read_csv(committed), pd.read_csv(nuevo)
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return [{"clave": "features.csv.forma", "esperado": [list(a.columns), len(a)], "obtenido": [list(b.columns), len(b)], "tolerancia": 0}]
    out = []
    for c in a.columns:
        if pd.api.types.is_numeric_dtype(a[c]):
            malos = ~np.isclose(a[c].to_numpy(float), b[c].to_numpy(float), atol=TOLERANCIA_REPRODUCCION["reales"], rtol=0, equal_nan=True)
        else:
            malos = (a[c].astype(str) != b[c].astype(str)).to_numpy()
        for i in np.flatnonzero(malos)[:3]:
            out.append({"clave": f"features.csv[{i}].{c}", "esperado": a[c].iloc[i], "obtenido": b[c].iloc[i],
                        "tolerancia": TOLERANCIA_REPRODUCCION["reales"]})
    return out


def _comparar_reglas(committed: Path, nuevo: Path) -> list[dict]:
    leer = lambda p: [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]  # noqa: E731
    return comparar(leer(committed), leer(nuevo), ruta="reglas.jsonl")


def regenerar_reglas_y_features(tmp: Path) -> list[dict]:
    from ia5.rasgos import ejecutar_features
    from ia5.reglas import ejecutar_rules
    if ejecutar_rules(tmp / "reglas.jsonl") != 0 or ejecutar_features(tmp / "features.csv") != 0:
        raise ErrorEvaluacion("no se pudieron regenerar las reglas o los features desde los perfiles y las descripciones versionados")
    return (_comparar_reglas(Path("data/features/reglas.jsonl"), tmp / "reglas.jsonl")
            + _comparar_features(Path("data/features/features.csv"), tmp / "features.csv"))


def faltantes() -> list[str]:
    return [e for e in ENTRADAS if not Path(e).exists()] + (
        [] if list(Path("data/profiles").glob("*/*.json")) else ["data/profiles/<familia>/<archivo>.json"])


def comando_reproduce(args) -> int:
    if getattr(args, "check", False):
        return comprobar_entregables()
    falta = faltantes()
    if falta:
        print("reproduce: faltan entradas versionadas (no se inventan):", file=sys.stderr)
        for f in falta:
            print(f"  - {f}", file=sys.stderr)
        return 1
    retrain, actualizar = bool(getattr(args, "retrain", False)), bool(getattr(args, "actualizar", False))
    try:
        with tempfile.TemporaryDirectory(prefix="ia5_reproduce_") as d:
            tmp = Path(d)
            diferencias = regenerar_reglas_y_features(tmp)
            if diferencias:  # sin las mismas features no tiene sentido comparar métricas
                return _informar(diferencias, retrain, actualizar)
            dir_modelos = Path("models")
            if retrain:
                dir_modelos = tmp / "models"
                for aug in (False, True):
                    if aug and not any(k.endswith("_aug") for k in json.loads(Path("models/metadatos.json").read_text(encoding="utf-8"))):
                        continue
                    if comando_train(Namespace(parcial=False, con_aumento=aug, dir_modelos=dir_modelos)) != 0:
                        raise ErrorEvaluacion("el reentrenamiento falló")
                esp = json.loads(Path("models/metadatos.json").read_text(encoding="utf-8"))
                nue = json.loads((dir_modelos / "metadatos.json").read_text(encoding="utf-8"))
                for n in esp:
                    diferencias += comparar({k: esp[n][k] for k in ("hiperparametros", "umbral", "f1_oof")},
                                            {k: nue.get(n, {}).get(k) for k in ("hiperparametros", "umbral", "f1_oof")}, ruta=f"models.{n}")
            metricas, errores = calcular_evaluacion(False, dir_modelos)
            nuevo = json.loads(dumps_determinista(metricas))  # misma serialización (redondeo a 6 decimales) que el archivo versionado
            esperado = json.loads(Path("reports/metrics.json").read_text(encoding="utf-8"))
            diferencias += comparar(esperado, nuevo, ruta="")
            generar_figuras(nuevo, tmp / "figures", dpi=60)  # comprueba que las figuras se regeneran; no se comparan píxeles
            if actualizar:
                escribir_reportes(metricas, errores, Path("."))
                generar_figuras(nuevo, Path("reports/figures"))
    except (ErrorConfig, ErrorParticion, ErrorDatos, ErrorEvaluacion, ErrorRegistro, ErrorVersion, OSError, KeyError, ValueError) as e:
        print(f"reproduce: {e}", file=sys.stderr)
        return 1
    return _informar(diferencias, retrain, actualizar)


def _informar(diferencias: list[dict], retrain: bool, actualizar: bool) -> int:
    estado = "OK" if not diferencias else "DIFERENCIAS"
    if actualizar:
        _escribir(Path("reports/reproduccion.json"), lambda p: p.write_text(json.dumps(
            {"fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "estado": estado, "retrain": retrain,
             "diferencias": diferencias}, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8", newline="\n"))
    print(f"reproduce: {estado} ({'con reentrenamiento' if retrain else 'con los modelos guardados'}; sin red, sin claves, sin data/raw)")
    for dif in diferencias[:25]:
        print(f"  {dif['clave']}: esperado {dif['esperado']!r}, obtenido {dif['obtenido']!r} (tolerancia {dif['tolerancia']})")
    if len(diferencias) > 25:
        print(f"  ... y {len(diferencias) - 25} diferencias más")
    print("Matriz de confusión (absoluta y normalizada) y su justificación:")
    for m in MATRICES:
        print(f"  {m}" + ("" if Path(m).exists() else "  (no existe: ejecute figures y evaluate)"))
    return 0 if estado == "OK" else 1


# --- reproduce --check -------------------------------------------------------------------------------------------------
def _git(*args) -> list[str] | None:
    try:
        r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=30)
        return r.stdout.splitlines() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _entradas_ia_vacias(texto: str) -> int:
    n = 0
    for bloque in re.split(r"(?m)^### ", texto)[1:]:
        if not bloque.startswith("UIA-") or bloque.startswith("UIA-NNN"):
            continue
        for campo in ("Verificación por ejecución propia", "Aporte del grupo"):
            m = re.search(rf"\|\s*{campo}\s*\|\s*(.*?)\s*\|", bloque)
            n += 1 if not m or not m.group(1) or m.group(1).startswith("(vacío") else 0
    return n


def comprobar_entregables(raiz: Path = Path(".")) -> int:
    raiz = Path(raiz)
    faltas, avisos, oks = [], [], []

    def requiere(ruta: str, que: str = ""):
        (oks if (raiz / ruta).exists() else faltas).append(f"{ruta}" + (f" ({que})" if que else ""))

    for r in ("README.md", "requirements.txt", ".env.example", "docs/declaracion_uso_ia.md", "docs/trazabilidad.md",
              "docs/guia_anotacion.md", "reports/metrics.json", "reports/matriz_confusion.md", "models/metadatos.json",
              "models/mejor_modelo.json", "configs/split.yaml", "data/descriptions/descriptions.jsonl",
              "data/annotations/anotaciones_finales.csv", "data/features/features.csv"):
        requiere(r)
    for f in FIGURAS:
        requiere(f"reports/figures/{f}")
    if not list((raiz / "models").glob("*.joblib")):
        faltas.append("models/*.joblib (modelos entrenados)")
    req = raiz / "requirements.txt"
    if req.exists():
        sin_fijar = [l for l in req.read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.startswith(("#", "-e", "-r")) and "==" not in l and " @ " not in l]
        if sin_fijar:
            faltas.append(f"requirements.txt tiene dependencias sin versión fija: {sin_fijar}")
    mj = raiz / "reports/metrics.json"
    if mj.exists():
        m = json.loads(mj.read_text(encoding="utf-8"))
        if m.get("datos_origen") != "real":
            faltas.append("reports/metrics.json no es de datos reales (datos_origen != real)")
        if m.get("meta", {}).get("parcial"):
            faltas.append("reports/metrics.json es parcial: la anotación no está completa")
    for ruta in sorted((raiz / "reports").rglob("*")) if (raiz / "reports").exists() else []:
        if ruta.is_file() and ruta.suffix in (".json", ".csv", ".md", ".log") and "FIXTURE_" in ruta.read_text(encoding="utf-8", errors="ignore"):
            faltas.append(f"{ruta.relative_to(raiz).as_posix()} contiene datos FIXTURE: no pueden llegar a reports/")
    versionados = _git("-C", str(raiz), "ls-files")
    if versionados is None:
        avisos.append("no se pudo consultar git: no se verificó qué está versionado")
    else:
        for prohibido in (".env", "data/raw/", "data/processed/"):
            # `.env` es un archivo (no un prefijo: `.env.example` sí se versiona); los otros son directorios
            if any(v == prohibido or (prohibido.endswith("/") and v.startswith(prohibido)) for v in versionados):
                faltas.append(f"{prohibido} está versionado y no debe estarlo")
        grandes = [v for v in versionados if (raiz / v).is_file() and (raiz / v).stat().st_size > TAMANO_MAX_GIT_MB * 1024 * 1024]
        if grandes:
            avisos.append(f"archivos versionados de más de {TAMANO_MAX_GIT_MB} MB: {grandes}")
    ia = raiz / "docs/declaracion_uso_ia.md"
    if ia.exists() and _entradas_ia_vacias(ia.read_text(encoding="utf-8")):
        avisos.append("docs/declaracion_uso_ia.md: hay entradas con «verificación por ejecución propia» o «aporte del grupo» vacíos (los llena una persona)")
    mapa = raiz / "docs/mapa_numeros_articulo.md"
    if not mapa.exists():
        faltas.append("docs/mapa_numeros_articulo.md")
    elif not any(l.startswith("|") and not re.match(r"\|\s*(numero_o_figura|-)", l) for l in mapa.read_text(encoding="utf-8").splitlines()):
        avisos.append("docs/mapa_numeros_articulo.md no tiene filas: cada cifra del artículo necesita su comando y su archivo")
    tr = raiz / "docs/trazabilidad.md"
    if tr.exists() and re.search(r"(?m)^\|\s*(A[1-8]|V[5-6])\s*\|.*POR VERIFICAR", tr.read_text(encoding="utf-8")):
        avisos.append("docs/trazabilidad.md: criterios de la rúbrica todavía POR VERIFICAR (T06-18)")
    for o in oks:
        print(f"OK     {o}")
    for a in avisos:
        print(f"AVISO  {a}")
    for f in faltas:
        print(f"FALTA  {f}")
    print(f"reproduce --check: {len(oks)} presentes, {len(avisos)} avisos, {len(faltas)} faltas")
    return 1 if faltas else 0
