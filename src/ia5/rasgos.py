"""Features `x_*` contra el perfil de verdad (spec 03). Deterministas; no usan etiquetas, modelo, condición ni fecha de generación."""
import csv
import re
import sys
from pathlib import Path

from ia5.afirmaciones import extraer_afirmaciones
from ia5.config import ErrorConfig, cargar_reglas, cargar_units
from ia5.normalizacion import _escribir
from ia5.registro import ErrorRegistro, leer_descripciones, ultimo_por_id
from ia5.reglas import _caso, coincide, evaluar_reglas, fecha_fuera
from ia5.tipos import TIPOS_LOGICOS

COLUMNAS_META = ("id_descripcion", "familia_id", "columna_id", "modelo_alias", "datos_origen", "sintetico")
COLUMNAS_X = (
    "x_n_cifras", "x_n_cifras_sin_respaldo", "x_frac_cifras_sin_respaldo", "x_n_cifras_otra_columna",
    "x_frac_cifras_otra_columna", "x_hay_extremos_citados", "x_desv_rel_rango", "x_n_fechas_citadas",
    "x_n_fechas_fuera_rango", "x_n_valores_citados", "x_n_valores_inexistentes", "x_valor_no_verificable",
    "x_unidad_evaluable", "x_desajuste_unidad", "x_desajuste_tipo", "x_es_codigo",
    *(f"x_tipo_columna_{t}" for t in TIPOS_LOGICOS),
    "x_longitud_palabras", "x_pct_nulos", "x_cardinalidad", "x_cardinalidad_rel",
)


def _estadisticos(col: dict) -> list[float]:
    vs = [col["n_unicos"], col["n_nulos"], col["pct_nulos"]]
    n = col["numerico"]
    if n:
        vs += [n["min"], n["max"], n["media"], n["mediana"], n["desv"], *n["cuantiles"].values()]
    return [v for v in vs if v is not None]


def _cifras_significativas(a: dict) -> int:
    mantisa = re.sub(r"\s*(%|mil|millones|millón)$", "", a["texto"], flags=re.IGNORECASE)
    return len(re.sub(r"\D", "", mantisa).strip("0"))


def calcular_rasgos(descripcion: str, perfil: dict, columna: str, unidad: dict | None, cfg_reglas: dict,
                    plegar_enie: bool = False) -> dict[str, float]:
    afs = extraer_afirmaciones(descripcion, cfg_reglas)
    col = next(c for c in perfil["columnas"] if c["clave"] == columna)
    reglas = {r["tipo"]: r for r in evaluar_reglas(descripcion, perfil, columna, unidad, cfg_reglas, plegar_enie)}
    tol = cfg_reglas["tolerancia_relativa"]
    propios = [*_estadisticos(col), perfil["n_filas"]]
    ajenos = [v for c in perfil["columnas"] if c["clave"] != columna for v in _estadisticos(c)]

    def respaldo(a, valores):
        return any(coincide(a["valores"], v, a["decimales_citados"], a["escala"], tol) for v in valores)

    numeros = [a for a in afs if a["tipo"] == "numero"]
    sin_propio = [a for a in numeros if not respaldo(a, propios)]
    otra = [a for a in sin_propio if _cifras_significativas(a) >= cfg_reglas["min_cifras_significativas"] and respaldo(a, ajenos)]
    n = max(len(numeros), 1)

    # x_desv_rel_rango: definición del diseño, POR CONFIRMAR (humano, T03-13)
    desv = 0.0
    if col["numerico"]:
        amplitud = max(abs(col["numerico"]["max"] - col["numerico"]["min"]), 1e-9)
        for a in numeros:
            real = {"maximo": col["numerico"]["max"], "minimo": col["numerico"]["min"]}.get(a["palabra_clave"])
            if real is not None:
                desv = max(desv, min(abs(c - real) for c in a["valores"]) / amplitud)

    fechas = [a for a in afs if a["tipo"] == "fecha"]
    temporal = next((c for c in perfil["columnas"] if c["clave"] == perfil.get("columna_temporal_principal")), None)
    fuera = sum(fecha_fuera(a, temporal["fecha"]) for a in fechas) if temporal and temporal.get("fecha") else 0
    valores = reglas["VALOR_INEXISTENTE"]

    x = {
        "x_n_cifras": len(numeros), "x_n_cifras_sin_respaldo": len(sin_propio) - len(otra),
        "x_frac_cifras_sin_respaldo": (len(sin_propio) - len(otra)) / n, "x_n_cifras_otra_columna": len(otra),
        "x_frac_cifras_otra_columna": len(otra) / n,
        "x_hay_extremos_citados": int(any(a["palabra_clave"] in ("maximo", "minimo") for a in numeros)),
        "x_desv_rel_rango": desv, "x_n_fechas_citadas": len(fechas), "x_n_fechas_fuera_rango": fuera,
        "x_n_valores_citados": sum(a["tipo"] == "valor_citado" for a in afs),
        "x_n_valores_inexistentes": len(valores["fragmentos"]),
        "x_valor_no_verificable": int(not valores["evaluable"] and any(a["tipo"] == "valor_citado" for a in afs)),
        "x_unidad_evaluable": int(unidad is not None), "x_desajuste_unidad": int(reglas["UNIDADES"]["activada"]),
        "x_desajuste_tipo": int(reglas["TIPO_COLUMNA"]["activada"]),  # incluye la media de un código (trampa 4)
        "x_es_codigo": int(col["es_codigo"] is True),
        **{f"x_tipo_columna_{t}": int(col["tipo_logico"] == t) for t in TIPOS_LOGICOS},
        "x_longitud_palabras": len(descripcion.split()), "x_pct_nulos": col["pct_nulos"],
        "x_cardinalidad": col["n_unicos"], "x_cardinalidad_rel": col["n_unicos"] / perfil["n_filas"] if perfil["n_filas"] else 0.0,
    }
    return {k: x[k] for k in COLUMNAS_X}


def ejecutar_features(ruta_salida: Path = Path("data/features/features.csv")) -> int:
    try:
        cfg = cargar_reglas()
        units = cargar_units() if Path("configs/units.yaml").exists() else {}
        regs = sorted((r for r in ultimo_por_id(leer_descripciones()).values() if r["estado"] == "ok"), key=lambda r: r["id_descripcion"])
        if not regs:
            print("features: no hay descripciones con estado ok en data/descriptions/descriptions.jsonl", file=sys.stderr)
            return 1
        filas = []
        for r in regs:
            c = _caso(r, units)
            x = calcular_rasgos(c["descripcion"], c["perfil"], c["columna"], c["unidad"], cfg, c["plegar_enie"])
            meta = {"id_descripcion": r["id_descripcion"], "familia_id": r["familia_id"],
                    "columna_id": f"{r['familia_id']}:{r['columna']}", "modelo_alias": r["modelo_alias"],
                    "datos_origen": r["datos_origen"], "sintetico": 0}
            filas.append({**meta, **{k: v if isinstance(v, int) else f"{v:.6f}" for k, v in x.items()}})
    except (ErrorConfig, ErrorRegistro, KeyError) as e:
        print(f"features: {e}", file=sys.stderr)
        return 1

    def escribir(p: Path) -> None:
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNAS_META + COLUMNAS_X, lineterminator="\n")
            w.writeheader()
            w.writerows(filas)

    _escribir(ruta_salida, escribir)
    print(f"features: {len(filas)} descripciones -> {ruta_salida}")
    return 0
