"""Tabla de fuentes de datos para el README y el artículo (spec 06, REP-014). Sale de sources.yaml y del manifiesto."""
import json
from pathlib import Path

from ia5.config import ErrorConfig, cargar_sources
from ia5.normalizacion import _escribir

RUTA_MANIFIESTO = Path("data/profiles/manifiesto_fuentes.json")
RUTA_FUENTES_MD = Path("reports/tablas/fuentes.md")


def _licencia_corta(texto: str | None) -> str:
    t = (texto or "").strip()
    return "POR VERIFICAR" if t in ("", "POR VERIFICAR") else (t.split(":")[0].strip() if ":" in t else t)[:60]


def fuentes_md(cfg: dict, manifiesto: list[dict]) -> str:
    por_archivo = {(m["familia_id"], m["archivo_id"]): m for m in manifiesto}
    filas = []
    for f in cfg["familias"]:
        if f.get("excluida"):
            filas.append(f"| {f['familia_id']} | (excluida: {f.get('motivo_exclusion') or 'sin motivo'}) | | | | |")
            continue
        a = next((x for x in f["archivos"] if x["archivo_id"] == f["archivo_principal"]), {})
        m = por_archivo.get((f["familia_id"], f["archivo_principal"]), {})
        filas.append(f"| {f['familia_id']} | {a.get('url') or '(descarga manual)'} | {_licencia_corta(f.get('licencia'))} | "
                     f"{(m.get('fecha_utc') or '')[:10]} | `{(m.get('sha256') or '')[:16]}` | {f.get('licencia_url') or ''} |")
    return ("# Fuentes de datos\n\nGenerado desde `configs/sources.yaml` y `data/profiles/manifiesto_fuentes.json`. "
            "Los datos originales no se versionan: se descargan con `python -m ia5 download` y se comprueban con el SHA-256 (16 primeros caracteres).\n\n"
            "| Familia | URL oficial del archivo principal | Licencia | Fecha de descarga | SHA-256 | Página de la licencia |\n"
            "|---|---|---|---|---|---|\n" + "\n".join(filas) + "\n")


def escribir_fuentes_md(raiz: Path = Path(".")) -> bool:
    """False si no hay sources.yaml (proyecto de pruebas): no se escribe nada."""
    raiz = Path(raiz)
    try:
        cfg = cargar_sources(raiz / "configs/sources.yaml")
    except ErrorConfig:
        return False
    ruta = raiz / RUTA_MANIFIESTO
    manifiesto = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else []
    texto = fuentes_md(cfg, manifiesto)
    _escribir(raiz / RUTA_FUENTES_MD, lambda p: p.write_text(texto, encoding="utf-8", newline="\n"))
    return True
