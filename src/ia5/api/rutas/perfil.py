import json
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from ia5.api import ajustes
from ia5.api.almacen import ALMACEN
from ia5.api.rutas.comun import obtener_perfil
from ia5.perfil_subido import ErrorSubida, perfilar_csv, resumen_columnas, resumen_perfil

router = APIRouter(prefix="/api")


@router.post("/perfil")
async def subir_perfil(archivo: UploadFile = File(...), formato_fecha: str | None = Form(None),
                       separador_decimal: str | None = Form(None), columna_temporal: str | None = Form(None)):
    """Perfil de verdad de un CSV propio. Se calcula sobre el archivo completo y vive solo en memoria."""
    limite = ajustes.tamano_max_mb() * 1024 * 1024
    contenido = await archivo.read(limite + 1)
    if len(contenido) > limite:
        raise HTTPException(413, f"El archivo supera el límite de {ajustes.tamano_max_mb()} MB.")
    try:
        perfil = perfilar_csv(contenido, formato_fecha or "DD/MM/AAAA", separador_decimal or ",", columna_temporal or None)
    except ErrorSubida as e:
        raise HTTPException(422, str(e)) from None
    return resumen_perfil(perfil, ALMACEN.guardar(perfil))


@lru_cache(maxsize=128)
def _resumen_tabla(ruta: str, mtime_ns: int) -> dict | None:
    try:
        p = json.loads(Path(ruta).read_text(encoding="utf-8"))
        return {"familia_id": p["familia_id"], "archivo_id": p["archivo_id"], "n_filas": p["n_filas"], "n_columnas": p["n_columnas"]}
    except (OSError, ValueError, KeyError):
        return None  # diagnostico.json y otros archivos que no son perfiles


@router.get("/corpus")
def corpus():
    tablas = [_resumen_tabla(str(r), r.stat().st_mtime_ns) for r in sorted(Path("data/profiles").glob("*/*.json"))]
    return sorted((t for t in tablas if t), key=lambda t: (t["familia_id"], t["archivo_id"]))


@router.get("/perfiles/{perfil_id}/columnas")
def columnas(perfil_id: str):
    perfil, _ = obtener_perfil(perfil_id, None)
    return resumen_columnas(perfil)
