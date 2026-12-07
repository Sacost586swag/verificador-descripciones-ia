import hashlib
import importlib.metadata as md
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ia5.clientes import temperatura_efectiva, version_modelo
from ia5.exclusion import _CORREO, texto_tiene_dato_personal
from ia5.muestreo import ruta_muestra
from ia5.normalizacion import clave_canonica, leer_csv, ruta_procesado
from ia5.perfilado import cargar_perfil
from ia5.prompts_es import aplicar_prompts
from ia5.registro import id_descripcion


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


_PATRONES_PERSONALES = (("ruc", r"(?<!\d)\d{13}(?!\d)"), ("cedula", r"(?<!\d)\d{10}(?!\d)"), ("correo", _CORREO))


def revisar_datos_personales(texto: str, columnas_excluidas: list[str]) -> str | None:
    """Motivo por el que `texto` no puede salir de la máquina (nunca el valor), o None si está limpio."""
    for nombre in columnas_excluidas:
        for candidato in {nombre, clave_canonica(nombre)}:
            if candidato and re.search(rf"(?<![A-Za-z0-9_]){re.escape(candidato)}(?![A-Za-z0-9_])", texto):
                return f"columna_excluida:{nombre}"
    if texto_tiene_dato_personal(texto):
        return next((f"patron:{n}" for n, rx in _PATRONES_PERSONALES if re.search(rx, texto)), "patron:desconocido")
    return None


def prompt_final(autoddg, entradas: dict, use_profile: bool) -> str:
    """El prompt que AutoDDG enviará, calculado SIN llamar al cliente (usa `_generate_prompt`, privado:
    test_prompt_final_es_el_que_arma_autoddg falla si cambia)."""
    return autoddg.description_generator._generate_prompt(
        dataset_sample=entradas["texto_muestra"], dataset_profile=entradas["texto_perfil"], use_profile=use_profile)


def describir_columna(autoddg, modelo: dict, cfg: dict, prompts: dict, entradas: dict, col: dict, condicion: str, *,
                      registrador=None, piloto: bool = False, datos_origen: str = "real", columnas_excluidas=()) -> dict:
    """Una descripción: revisa datos personales ANTES de llamar y devuelve el registro (el llamador lo escribe)."""
    use_profile = condicion == "con_perfil"
    aplicar_prompts(autoddg, prompts, col["columna"])
    sistema = prompts["system_message"].strip()
    prompt = prompt_final(autoddg, entradas, use_profile)
    reg = {
        "id_descripcion": id_descripcion(col["familia_id"], col["archivo_id"], col["columna"], modelo["alias"], condicion),
        "familia_id": col["familia_id"], "archivo_id": col["archivo_id"], "columna": col["columna"],
        "nombre_original": col["nombre_original"], "modelo_alias": modelo["alias"], "modelo_id": modelo["model_id"],
        "modelo_version": None, "proveedor": modelo["cliente"], "temperatura_solicitada": cfg["temperatura"],
        "temperatura_efectiva": temperatura_efectiva(modelo, cfg["temperatura"]), "condicion": condicion,
        "description_words": cfg["description_words"], "prompt": prompt, "system_message": sistema, "descripcion": "",
        "estado": "ok", "mensaje_error": None, "intentos": 0, "fecha_utc": None, "autoddg_commit": commit_autoddg(),
        "autoddg_muestreo": entradas["muestreo"] if use_profile else None, "semilla_muestra": cfg["semilla_muestra"],
        "piloto": piloto, "analisis": True, "datos_origen": datos_origen,
    }
    motivo = revisar_datos_personales(f"{sistema}\n{prompt}", list(columnas_excluidas))
    if motivo:
        reg.update(prompt="", estado="omitido_datos_personales", mensaje_error=motivo)
    else:
        reg["intentos"] = 1
        _, reg["descripcion"] = autoddg.describe_dataset(entradas["texto_muestra"], entradas["texto_perfil"], use_profile=use_profile)
        reg["modelo_version"] = version_modelo(modelo, registrador)
    reg["fecha_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return reg
