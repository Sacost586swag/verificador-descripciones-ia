import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from ia5 import config
from ia5.tipos import asignar_tipo

CUANTILES = {"p05": 0.05, "p25": 0.25, "p50": 0.5, "p75": 0.75, "p95": 0.95}


def _limpio(obj):
    """Tipos nativos, floats a 6 decimales, NaN e inf a None."""
    if isinstance(obj, np.generic):
        obj = obj.item()
    if isinstance(obj, dict):
        return {str(k): _limpio(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_limpio(v) for v in obj]
    if isinstance(obj, float):
        return round(obj, 6) if math.isfinite(obj) else None
    return obj


def dumps_determinista(obj) -> str:
    return json.dumps(_limpio(obj), sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _numerico(serie: pd.Series) -> dict | None:
    x = pd.to_numeric(serie, errors="coerce").dropna()
    if x.empty:
        return None
    return {"min": x.min(), "max": x.max(), "media": x.mean(), "mediana": x.median(), "desv": x.std(ddof=1),
            "cuantiles": {k: x.quantile(q) for k, q in CUANTILES.items()}}


def _fecha(serie: pd.Series, formato_origen: str | None) -> dict | None:
    f = pd.to_datetime(serie, format="%Y-%m-%d", errors="coerce").dropna()
    if f.empty:
        return None
    return {"min": f.min().date().isoformat(), "max": f.max().date().isoformat(), "formato_origen": formato_origen}


def _texto(serie: pd.Series) -> dict | None:
    if serie.empty:
        return None
    n = serie.str.len()
    return {"long_min": n.min(), "long_max": n.max(), "long_media": n.mean()}


def _columna(serie: pd.Series, clave: str, familia: dict, units: dict, registro: dict) -> dict:
    tipo, origen, es_codigo = asignar_tipo(serie, clave, familia, familia["max_valores_unicos"])
    no_nulos = serie.dropna().astype(str)
    n_unicos = int(no_nulos.nunique())
    n_nulos = int(serie.isna().sum())
    # Una columna categórica o código guarda la lista solo si cabe en max_valores_unicos (DAT-017).
    guarda = (tipo == "categorico" or es_codigo) and n_unicos <= familia["max_valores_unicos"]
    valores = None
    if guarda:
        cuenta = sorted(Counter(no_nulos).items(), key=lambda kv: (-kv[1], kv[0]))
        valores = [{"valor": v, "frecuencia": f} for v, f in cuenta]
    unidad = config.unidad_confirmada(units, familia["familia_id"], clave)
    return {
        "clave": clave,
        "nombre_original": registro.get("alias_aplicados", {}).get(clave, clave),
        "tipo_logico": tipo, "tipo_origen": origen, "es_codigo": es_codigo,
        "unidad": unidad["unidad"] if unidad else None,
        "n_nulos": n_nulos, "pct_nulos": 100 * n_nulos / len(serie) if len(serie) else 0.0,
        "n_unicos": n_unicos, "cardinalidad_rel": n_unicos / len(no_nulos) if len(no_nulos) else 0,
        "numerico": _numerico(serie) if tipo.startswith("numerico_") else None,
        "fecha": _fecha(no_nulos, registro.get("fechas", {}).get(clave, {}).get("formato_origen")) if tipo == "fecha" else None,
        "valores_unicos": valores, "valores_unicos_completos": guarda,
        "texto": _texto(no_nulos) if tipo == "texto_libre" else None,
    }


def perfilar(df: pd.DataFrame, familia: dict, archivo: dict, units: dict, sha256: str, registro: dict) -> dict:
    """Perfil de verdad sobre la tabla normalizada completa: nunca se muestrea."""
    return _limpio({
        "familia_id": familia["familia_id"], "archivo_id": archivo["archivo_id"], "sha256_origen": sha256,
        "n_filas": len(df), "n_columnas": len(df.columns),
        "codificacion": archivo["codificacion"], "separador": archivo["separador"],
        "normalizacion": {k: registro.get(k, {}) for k in ("fechas", "decimales", "alias_aplicados")},
        "columna_temporal_principal": familia.get("columna_temporal_principal"),
        "columnas": [_columna(df[c], c, familia, units, registro) for c in df.columns],
        "excluidas": registro.get("excluidas", []),
    })


def ruta_perfil(familia_id: str, archivo_id: str) -> Path:
    return Path("data/profiles") / familia_id / f"{archivo_id}.json"


def cargar_perfil(familia_id: str, archivo_id: str | None = None) -> dict:
    if archivo_id is None:
        archivo_id = config.familia(config.cargar_sources(), familia_id)["archivo_principal"]
    return json.loads(ruta_perfil(familia_id, archivo_id).read_text(encoding="utf-8"))


def columna_perfil(perfil: dict, clave: str) -> dict:
    for c in perfil["columnas"]:
        if c["clave"] == clave:
            return c
    raise KeyError(f"columna {clave!r} no está en el perfil de {perfil['familia_id']}/{perfil['archivo_id']}")
