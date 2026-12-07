import hashlib
import importlib.metadata as md
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ia5.clientes import (
    ClienteNoDisponible, ClienteRegistrador, comprobar_clientes, crear_cliente, ocultar_secretos, temperatura_efectiva,
    version_modelo,
)
from ia5.config import CONDICIONES, cargar_models, cargar_sources, familias_admitidas
from ia5.corpus import descriptibles
from ia5.exclusion import motivo_dato_personal
from ia5.muestreo import ruta_muestra
from ia5.normalizacion import clave_canonica, leer_csv, ruta_procesado
from ia5.perfilado import cargar_perfil, ruta_perfil
from ia5.piloto import columnas_piloto
from ia5.prompts_es import aplicar_prompts
from ia5.registro import (
    RUTA_DESCRIPCIONES, anadir_descripcion, id_descripcion, leer_descripciones, reescribir_descripciones, ultimo_por_id,
)


COMMIT_AUTODDG_FIJADO = "f286ac697bdb0a199eac1ce0778401f30341b4bb"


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
    perfil_verdad = cargar_perfil(familia_id, archivo_id)
    claves = [c["clave"] for c in perfil_verdad["columnas"]]
    df = leer_csv(ruta_procesado(familia_id, archivo_id), "utf-8", ",")
    columnas = [c for c in df.columns if c in claves]
    df = df[columnas]
    muestra = leer_csv(ruta_muestra(familia_id, archivo_id), "utf-8", ",")[columnas]
    perfil = perfil_autoddg(autoddg, df, familia_id, archivo_id)
    return {"muestra": muestra, "texto_muestra": muestra_como_entrada(muestra), "texto_perfil": perfil["texto_perfil"],
            "notas": perfil["notas"], "muestreo": perfil["muestreo"], "columnas": columnas,
            "columnas_excluidas": [e["nombre_original"] for e in perfil_verdad["excluidas"]]}




def revisar_datos_personales(texto: str, columnas_excluidas: list[str]) -> str | None:
    """Motivo por el que `texto` no puede salir de la máquina (nunca el valor), o None si está limpio."""
    for nombre in columnas_excluidas:
        for candidato in {nombre, clave_canonica(nombre)}:
            if candidato and re.search(rf"(?<![A-Za-z0-9_]){re.escape(candidato)}(?![A-Za-z0-9_])", texto):
                return f"columna_excluida:{nombre}"
    patron = motivo_dato_personal(texto)
    return f"patron:{patron}" if patron else None


def prompt_final(autoddg, entradas: dict, use_profile: bool) -> str:
    """El prompt que AutoDDG enviará, calculado SIN llamar al cliente (usa `_generate_prompt`, privado:
    test_prompt_final_es_el_que_arma_autoddg falla si cambia)."""
    return autoddg.description_generator._generate_prompt(
        dataset_sample=entradas["texto_muestra"], dataset_profile=entradas["texto_perfil"], use_profile=use_profile)


def describir_columna(autoddg, modelo: dict, cfg: dict, prompts: dict, entradas: dict, col: dict, condicion: str, *,
                      registrador=None, piloto: bool = False, datos_origen: str = "real", columnas_excluidas=(),
                      dormir=time.sleep, entorno=os.environ) -> dict:
    """Una descripción: revisa datos personales ANTES de llamar, reintenta y devuelve el registro (el llamador lo escribe)."""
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
        secretos = [v for m in cfg["modelos"] for v in (m["base_url_env"], m["api_key_env"]) if v]
        for intento in range(cfg["reintentos"] + 1):
            reg["intentos"] = intento + 1
            try:
                _, texto = autoddg.describe_dataset(entradas["texto_muestra"], entradas["texto_perfil"], use_profile=use_profile)
            except Exception as e:  # noqa: BLE001  (un fallo del cliente nunca aborta la corrida)
                texto, error = "", ocultar_secretos(f"{type(e).__name__}: {e}", entorno, secretos)
            else:
                error = None if texto.strip() else "respuesta vacía"
            idioma = False
            if error is None and not es_espanol(texto, cfg["umbral_idioma"]):
                error, idioma = "el texto no está en español", True
            reg.update(descripcion=texto if error is None or idioma else "", mensaje_error=error,
                       estado="ok" if error is None else "fallo_idioma" if idioma else "fallo")
            if error is None:
                break
            if not idioma and intento < cfg["reintentos"]:
                dormir(cfg["espera_base_s"] * 2 ** intento)
        reg["modelo_version"] = version_modelo(modelo, registrador)
    reg["fecha_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return reg


PALABRAS_VACIAS_ES = frozenset(
    "de la el en y los las del que un una por con para se es al lo como más su sus este esta estos estas entre sobre "
    "también cada son sin muy pero o u ese esa esos esas otros otras puede pueden ser hay donde cuando".split())


def es_espanol(texto: str, umbral: float) -> bool:
    """Proporción de palabras vacías del español >= umbral (GEN-014)."""
    palabras = re.findall(r"[a-záéíóúüñ]+", texto.lower())
    return bool(palabras) and sum(p in PALABRAS_VACIAS_ES for p in palabras) / len(palabras) >= umbral


class GeneracionAbortada(Exception):
    pass


def comprobar_congelado(cfg_models: dict, condicion: str) -> None:
    if cfg_models["congelado"] and condicion != cfg_models["condicion_generacion"]:
        raise GeneracionAbortada(f"la condición está congelada en {cfg_models['condicion_generacion']!r}; "
                                 f"no se genera con {condicion!r} (para cambiarla: --congelar COND --forzar)")


def congelar(condicion: str, *, forzar: bool = False, ruta_models: Path = Path("configs/models.yaml"),
             ruta_decision: Path = Path("docs/decision_piloto.md"), ruta_desc: Path = RUTA_DESCRIPCIONES) -> int:
    """Fija condicion_generacion y congelado en models.yaml (solo esas dos líneas) y marca analisis=false en las
    descripciones del piloto con otra condición. Devuelve cuántas marcó."""
    if condicion not in CONDICIONES:
        raise GeneracionAbortada(f"condicion debe ser una de {CONDICIONES}, no {condicion!r}")
    if not Path(ruta_decision).exists():
        raise GeneracionAbortada(f"falta {ruta_decision}: escriba el criterio y la decisión antes de congelar (T02-17)")
    if cargar_models(ruta_models)["congelado"] and not forzar:
        raise GeneracionAbortada("la condición ya está congelada; use --forzar para cambiarla")
    regs = leer_descripciones(ruta_desc)
    marcadas = [r for r in regs if r["piloto"] and r["condicion"] != condicion and r["analisis"] is True]
    for r in marcadas:
        r["analisis"] = False
    if marcadas:
        reescribir_descripciones(regs, ruta_desc)
    texto = Path(ruta_models).read_text(encoding="utf-8")
    texto = re.sub(r"(?m)^(condicion_generacion:[ \t]*)\S+", rf"\g<1>{condicion}", texto)
    texto = re.sub(r"(?m)^(congelado:[ \t]*)\S+", r"\g<1>true", texto)
    Path(ruta_models).write_text(texto, encoding="utf-8", newline="\n")
    return len(marcadas)


def columnas_corpus() -> list[dict]:
    """Columnas descriptibles de los archivos principales de las familias admitidas (perfiles de verdad)."""
    cols = []
    for f in familias_admitidas(cargar_sources()):
        if not ruta_perfil(f["familia_id"], f["archivo_principal"]).exists():
            print(f"aviso: {f['familia_id']} no tiene perfil; no se genera (ejecute normalize y profile)", file=sys.stderr)
            continue
        perfil = cargar_perfil(f["familia_id"])
        cols += [{"familia_id": perfil["familia_id"], "archivo_id": perfil["archivo_id"], "columna": c["clave"],
                  "nombre_original": c["nombre_original"], "tipo_logico": c["tipo_logico"]} for c in descriptibles(perfil)]
    return cols


def combinaciones(cfg_models: dict, condicion: str, columnas: list[dict], modelos_disponibles: list[str]) -> list[dict]:
    return [{**c, "modelo": m["alias"], "condicion": condicion,
             "id_descripcion": id_descripcion(c["familia_id"], c["archivo_id"], c["columna"], m["alias"], condicion)}
            for c in columnas for m in cfg_models["modelos"] if m["alias"] in modelos_disponibles]


def pendientes(combos: list[dict], ruta: Path = RUTA_DESCRIPCIONES) -> list[dict]:
    hechos = {i for i, r in ultimo_por_id(leer_descripciones(ruta)).items() if r["estado"] == "ok"}
    return [c for c in combos if c["id_descripcion"] not in hechos]


def generar(cfg_models: dict, prompts: dict, condicion: str, *, piloto: bool = False, columnas_limite: int | None = None,
            confirmar: bool = False, entorno=os.environ, fabrica_autoddg=None, dormir=time.sleep, datos_origen: str = "real",
            columnas: list[dict] | None = None) -> dict:
    """Genera las descripciones pendientes. Sin `confirmar` solo cuenta. `fabrica_autoddg(cliente, modelo)` es para pruebas."""
    if condicion not in CONDICIONES:
        raise GeneracionAbortada(f"condicion debe ser una de {CONDICIONES}, no {condicion!r}")
    comprobar_congelado(cfg_models, condicion)
    if confirmar and commit_autoddg() != COMMIT_AUTODDG_FIJADO:  # antes de cualquier llamada pagada
        raise GeneracionAbortada(f"el commit de AutoDDG instalado ({commit_autoddg()}) no es el fijado ({COMMIT_AUTODDG_FIJADO})")
    estado = comprobar_clientes(cfg_models, entorno)
    omitidos = [e["alias"] for e in estado if not e["disponible"]]
    for e in estado:
        if not e["disponible"]:
            print(f"modelo omitido: {e['alias']}: falta {', '.join(e['falta'])}", file=sys.stderr)
    cols = columnas if columnas is not None else columnas_piloto(guardar=confirmar) if piloto else columnas_corpus()
    if columnas_limite:
        cols = cols[:columnas_limite]
    pend = pendientes(combinaciones(cfg_models, condicion, cols, [e["alias"] for e in estado if e["disponible"]]))
    llamadas_max = len(pend) * (cfg_models["reintentos"] + 1)
    acotado = columnas is not None or bool(columnas_limite) or piloto
    res = {"pendientes": len(pend), "llamadas_max": llamadas_max, "ok": 0, "fallo": 0, "fallo_idioma": 0,
           "omitido_datos_personales": 0, "modelos_omitidos": omitidos}
    print(f"pendientes: {len(pend)}\nllamadas_max: {llamadas_max}")
    if not confirmar:
        print("Sin llamadas. Añada --si para llamar a los modelos.")
        return res
    # POR DECIDIR (grupo): la regla que elige ~150 columnas del corpus; hasta entonces no se corre en masa por descuido
    tope = cfg_models["max_llamadas"]
    if not acotado and len(pend) > tope:
        raise GeneracionAbortada(f"se planificaron {len(pend)} descripciones (hasta {llamadas_max} llamadas) y max_llamadas es {tope} en "
                                 "configs/models.yaml; use --columnas N, o fije max_llamadas cuando el grupo decida la selección de columnas")

    def nueva_instancia(modelo: dict):
        if fabrica_autoddg is not None:
            return fabrica_autoddg(None, modelo)
        from autoddg import AutoDDG

        cliente = crear_cliente(modelo, entorno, cfg_models["tiempo_limite_s"])
        if modelo["cliente"] == "openai_compatible":
            cliente = ClienteRegistrador(cliente)
        return AutoDDG(client=cliente, model_name=modelo["model_id"], description_words=cfg_models["description_words"],
                       description_temperature=cfg_models["temperatura"] if modelo["temperatura_aplica"] else 0.0)

    instancias, entradas = {}, {}
    por_alias = {m["alias"]: m for m in cfg_models["modelos"]}
    for n, c in enumerate(pend, start=1):
        modelo = por_alias[c["modelo"]]
        if c["modelo"] in res["modelos_omitidos"]:
            continue
        if c["modelo"] not in instancias:
            try:
                instancias[c["modelo"]] = nueva_instancia(modelo)
            except ClienteNoDisponible as e:
                print(f"modelo omitido: {e}", file=sys.stderr)
                res["modelos_omitidos"].append(c["modelo"])
                continue
        autoddg = instancias[c["modelo"]]
        clave = (c["familia_id"], c["archivo_id"])
        if clave not in entradas:
            entradas[clave] = construir_entradas(*clave, autoddg)
        e = entradas[clave]
        reg = describir_columna(
            autoddg, modelo, cfg_models, prompts, e, c, condicion,
            registrador=autoddg.client if isinstance(autoddg.client, ClienteRegistrador) else None,
            piloto=piloto, datos_origen=datos_origen, columnas_excluidas=e["columnas_excluidas"], dormir=dormir, entorno=entorno)
        anadir_descripcion(reg)
        res[reg["estado"]] += 1
        print(f"[{n}/{len(pend)}] {reg['estado']}: {c['modelo']} {c['familia_id']}.{c['columna']}")
    return res

def crear_autoddg(modelo: dict, cfg_models: dict, entorno=os.environ):
    """Una instancia de AutoDDG con el cliente del modelo (importa AutoDDG solo aquí)."""
    from autoddg import AutoDDG
    cliente = crear_cliente(modelo, entorno, cfg_models["tiempo_limite_s"])
    if modelo["cliente"] == "openai_compatible":
        cliente = ClienteRegistrador(cliente)
    return AutoDDG(client=cliente, model_name=modelo["model_id"], description_words=cfg_models["description_words"],
                   description_temperature=cfg_models["temperatura"] if modelo["temperatura_aplica"] else 0.0)


def generar_una(familia_id: str, archivo_id: str, columna: str, nombre_original: str, modelo_alias: str, cfg_models: dict,
                prompts: dict, condicion: str, *, entorno=os.environ, fabrica_autoddg=None, dormir=time.sleep) -> dict:
    """Una descripción para la demostración: NO se escribe en descriptions.jsonl (no se mezcla con los datos del experimento)."""
    modelo = next((m for m in cfg_models["modelos"] if m["alias"] == modelo_alias), None)
    if modelo is None:
        raise GeneracionAbortada(f"modelo desconocido: {modelo_alias!r}")
    autoddg = fabrica_autoddg(None, modelo) if fabrica_autoddg is not None else crear_autoddg(modelo, cfg_models, entorno)
    entradas = construir_entradas(familia_id, archivo_id, autoddg)
    col = {"familia_id": familia_id, "archivo_id": archivo_id, "columna": columna, "nombre_original": nombre_original}
    return describir_columna(autoddg, modelo, cfg_models, prompts, entradas, col, condicion,
                             registrador=autoddg.client if isinstance(autoddg.client, ClienteRegistrador) else None,
                             columnas_excluidas=entradas["columnas_excluidas"], dormir=dormir, entorno=entorno)
