import hashlib
import importlib.metadata as md
import json
import re
from pathlib import Path

import pandas as pd

from ia5.muestreo import ruta_muestra
from ia5.normalizacion import leer_csv, ruta_procesado
from ia5.perfilado import cargar_perfil


def commit_autoddg() -> str | None:
    """Commit de git con el que se instaló AutoDDG; None si no hay metadatos de instalación."""
    try:
        texto = md.distribution("autoddg").read_text("direct_url.json")
    except md.PackageNotFoundError:
        return None
    return json.loads(texto)["vcs_info"]["commit_id"] if texto else None


def ruta_cache_perfil(familia_id: str, archivo_id: str) -> Path:
    return Path("data/processed") / familia_id / f"{archivo_id}_perfil_autoddg.json"


def detectar_muestreo(df: pd.DataFrame) -> bool:
    """Réplica de la condición de muestreo de AutoDDG (profiling/summary.py:74-77, Apache-2.0, VIDA-NYU/AutoDDG;
    docs/autoddg_interfaz.md §9): tamaño de texto del df mayor que MAX_SIZE de datamart y más de una fila."""
    from datamart_profiler.core import MAX_SIZE

    tamano = 0
    for inicio in range(0, len(df), 100_000):
        texto = df.iloc[inicio:inicio + 100_000].astype(object).fillna("").astype(str)
        tamano += int(sum(texto.iloc[:, i].str.len().sum() for i in range(texto.shape[1]))) + texto.size
    return tamano > MAX_SIZE and len(df) > 1


def muestra_como_entrada(muestra: pd.DataFrame) -> str:
    """`dataset_sample` de AutoDDG es un str CSV (docs/autoddg_interfaz.md §4)."""
    return muestra.to_csv(index=False)


def perfil_autoddg(autoddg, df: pd.DataFrame, familia_id: str, archivo_id: str) -> dict:
    """Perfil de AutoDDG con caché en data/processed/. La clave: sha256 del CSV procesado y las columnas retenidas."""
    clave = hashlib.sha256(
        hashlib.sha256(ruta_procesado(familia_id, archivo_id).read_bytes()).hexdigest().encode()
        + b"|" + "|".join(sorted(map(str, df.columns))).encode("utf-8")).hexdigest()
    ruta = ruta_cache_perfil(familia_id, archivo_id)
    if ruta.exists():
        cache = json.loads(ruta.read_text(encoding="utf-8"))
        if cache.get("clave_cache") == clave:
            return cache
    texto, notas = autoddg.profile_dataframe(df)
    muestreo = detectar_muestreo(df)
    # comprobación cruzada con el rastro textual de AutoDDG (summary.py:186-192)
    rastro = re.search(r"\((all rows profiled|profiled a random sample of \d+)\)", texto)
    if rastro and (rastro.group(1) != "all rows profiled") != muestreo:
        raise RuntimeError(f"{familia_id}/{archivo_id}: la detección de muestreo ({muestreo}) no coincide con el perfil de AutoDDG; "
                           "revise docs/autoddg_interfaz.md §9")
    cache = {"texto_perfil": texto, "notas": notas, "muestreo": muestreo, "clave_cache": clave}
    ruta.write_text(json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return cache


def construir_entradas(familia_id: str, archivo_id: str, autoddg) -> dict:
    """Muestra y perfil del archivo, solo con las columnas del perfil de verdad (las excluidas ya no están)."""
    claves = [c["clave"] for c in cargar_perfil(familia_id, archivo_id)["columnas"]]
    df = leer_csv(ruta_procesado(familia_id, archivo_id), "utf-8", ",")
    columnas = [c for c in df.columns if c in claves]
    df = df[columnas]
    muestra = leer_csv(ruta_muestra(familia_id, archivo_id), "utf-8", ",")[columnas]
    perfil = perfil_autoddg(autoddg, df, familia_id, archivo_id)
    return {"muestra": muestra, "texto_muestra": muestra_como_entrada(muestra), "texto_perfil": perfil["texto_perfil"],
            "notas": perfil["notas"], "muestreo": perfil["muestreo"], "columnas": columnas}
