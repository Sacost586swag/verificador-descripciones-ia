import json
import sys
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

from ia5.config import ErrorConfig, familia as buscar_familia, familias_admitidas
from ia5.descarga import ErrorDescarga, FuenteExcluida, _leer_manifiesto
from ia5.exclusion import PATRONES_NOMBRE_DEFECTO, columnas_a_excluir
from ia5.muestreo import ruta_muestra, sin_dato_personal, tomar_muestra
from ia5.normalizacion import _escribir, leer_csv, ruta_procesado, ruta_registro
from ia5.perfilado import dumps_determinista, perfilar, ruta_perfil
from ia5.tipos import TIPOS_LOGICOS

RUTA_RESUMEN = Path("data/profiles/resumen_corpus.json")
META_FAMILIAS, META_COLUMNAS = 15, 150


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def advertencias_similitud(cabeceras: dict[str, set[str]], umbral: float) -> list[str]:
    return [f"familias {a} y {b} comparten cabeceras (Jaccard {j:.2f} >= {umbral}): podrían ser UNA familia"
            for (a, ca), (b, cb) in combinations(sorted(cabeceras.items()), 2)
            if (j := jaccard(ca, cb)) >= umbral]


def motivo_fuera(f: dict) -> str:
    """Por qué una familia no entra al corpus (excluida o sin licencia)."""
    return f"excluida ({f.get('motivo_exclusion') or 'sin motivo'})" if f["excluida"] else f"licencia {f['licencia'].strip() or 'vacía'}"


def _descriptibles(perfil: dict) -> list[dict]:
    return [c for c in perfil["columnas"] if c["tipo_logico"] in TIPOS_LOGICOS and c["n_unicos"] > 0]


def resumen_corpus(cfg: dict, perfiles: dict[str, dict]) -> dict:
    por_familia = {fid: len(_descriptibles(p)) for fid, p in sorted(perfiles.items())}
    n_columnas = sum(por_familia.values())
    advertencias = []
    if len(perfiles) < META_FAMILIAS:
        advertencias.append(f"familias: {len(perfiles)} de la meta de {META_FAMILIAS}")
    if n_columnas < META_COLUMNAS:
        advertencias.append(f"columnas descriptibles: {n_columnas} de la meta de {META_COLUMNAS}")
    admitidas = {f["familia_id"]: f for f in familias_admitidas(cfg)}
    for f in cfg["familias"]:
        if f["familia_id"] not in admitidas:
            advertencias.append(f"{f['familia_id']}: fuera del corpus, {motivo_fuera(f)}")
    for fid, f in admitidas.items():
        if fid not in perfiles:
            advertencias.append(f"{fid}: familia admitida sin perfil")
        elif not f.get("fecha_verificacion"):
            advertencias.append(f"{fid}: licencia sin confirmar por una persona (fecha_verificacion vacía)")
    advertencias += advertencias_similitud({fid: {c["clave"] for c in p["columnas"]} for fid, p in perfiles.items()},
                                           cfg["umbral_familia"])
    return {
        "n_familias": len(perfiles), "n_columnas_descriptibles": n_columnas, "por_familia": por_familia,
        "excluidas_por_motivo": dict(Counter(e["motivo"] for p in perfiles.values() for e in p["excluidas"])),
        "advertencias": advertencias, "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def _escribir_texto(ruta: Path, texto: str) -> None:
    _escribir(ruta, lambda p: p.write_text(texto, encoding="utf-8", newline="\n"))


def escribir_resumen(resumen: dict) -> Path:
    _escribir_texto(RUTA_RESUMEN, dumps_determinista(resumen))
    return RUTA_RESUMEN


def perfilar_familia(cfg: dict, familia_id: str, units: dict) -> dict:
    """Perfila el archivo principal ya normalizado y escribe perfil y muestra."""
    f = buscar_familia(cfg, familia_id)
    if f["excluida"]:
        raise FuenteExcluida(f"{familia_id}: fuente excluida ({f.get('motivo_exclusion') or 'sin motivo'}); no se perfila")
    if f not in familias_admitidas(cfg):
        raise ErrorConfig(f"{familia_id}: fuera del corpus, {motivo_fuera(f)}")
    a = next(x for x in f["archivos"] if x["archivo_id"] == f["archivo_principal"])
    ruta = ruta_procesado(familia_id, a["archivo_id"])
    if not ruta.exists():
        raise ErrorDescarga(f"{ruta}: no existe; ejecute normalize antes")
    entrada = next((e for e in _leer_manifiesto() if (e["familia_id"], e["archivo_id"]) == (familia_id, a["archivo_id"])), None)
    if entrada is None:
        raise ErrorDescarga(f"{familia_id}/{a['archivo_id']}: sin entrada en el manifiesto de fuentes; ejecute download o normalize")
    registro = json.loads(ruta_registro(familia_id, a["archivo_id"]).read_text(encoding="utf-8"))
    df = leer_csv(ruta, "utf-8", ",")  # todo str: el código 0101 conserva el cero
    # el procesado puede ser anterior a un cambio de exclusiones o de crudo: no se perfila, se pide normalizar de nuevo
    patrones = PATRONES_NOMBRE_DEFECTO + (cfg.get("patrones_nombre_sensible") or [])
    obsoletas = [e["nombre_original"] for e in columnas_a_excluir(df, f, patrones)]
    if obsoletas or registro.get("sha256_origen") != entrada["sha256"]:
        raise ErrorDescarga(f"{familia_id}: el procesado está desactualizado"
                            + (f" (columnas que la configuración actual excluye: {obsoletas})" if obsoletas else " (SHA-256 distinto del manifiesto)")
                            + f"; re-ejecute normalize --familia {familia_id}")
    perfil = perfilar(df, f, a, units, entrada["sha256"], registro)
    _escribir_texto(ruta_perfil(familia_id, a["archivo_id"]), dumps_determinista(perfil))
    muestra, n_descartadas = sin_dato_personal(tomar_muestra(df))
    if n_descartadas:
        print(f"muestra {familia_id}: {n_descartadas} filas descartadas por dato personal (RUC, cédula o correo)", file=sys.stderr)
    _escribir(ruta_muestra(familia_id, a["archivo_id"]),
              lambda p: muestra.to_csv(p, index=False, encoding="utf-8", lineterminator="\n"))
    return perfil
