"""Aplicación FastAPI local (spec 05). Envoltorio fino: la lógica vive en `src/ia5/`.

Solo escucha en 127.0.0.1, sin autenticación ni base de datos. Nunca devuelve claves ni rutas absolutas.
"""
import importlib.metadata
import json
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ia5.api import ajustes
from ia5.api.rutas import anotacion, descripciones, metricas, perfil, verificar
from ia5.clientes import comprobar_clientes
from ia5.config import ErrorConfig, cargar_models

log = logging.getLogger("ia5.api")


def _version() -> str:
    try:
        return importlib.metadata.version("ia5")
    except importlib.metadata.PackageNotFoundError:
        return "0.1.0"


def _json(ruta: str):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _origen_de_datos() -> str:
    """`fixture` si cualquier resultado visible es de prueba: la interfaz muestra entonces «EJEMPLO DE PRUEBA»."""
    origenes = set()
    metricas_json = _json("reports/metrics.json")
    if isinstance(metricas_json, dict):
        origenes.add(metricas_json.get("datos_origen", "fixture"))
    meta = _json("models/metadatos.json")
    if isinstance(meta, dict):
        origenes |= {m.get("datos_origen", "fixture") for m in meta.values()}
    ruta = Path("data/descriptions/descriptions.jsonl")
    if ruta.exists():
        try:
            origenes |= {json.loads(l).get("datos_origen") for l in ruta.read_text(encoding="utf-8").splitlines() if l.strip()}
        except ValueError:
            pass
    return "fixture" if "fixture" in origenes else "real"


def _modelos_disponibles() -> list[str]:
    meta = _json("models/metadatos.json")
    nombres = [n for n in ("arbol_decision", "random_forest") if isinstance(meta, dict) and n in meta]
    return ["reglas", *(["mejor"] if Path("models/mejor_modelo.json").exists() and nombres else []), *nombres]


def _generacion_disponible() -> bool:
    try:
        return any(e["disponible"] for e in comprobar_clientes(cargar_models()))
    except (ErrorConfig, OSError):
        return False


def crear_app() -> FastAPI:
    from dotenv import load_dotenv  # diferido: ningún módulo importa dotenv al cargarse (lo vigila test_guardas_generacion)
    load_dotenv()  # las claves viven solo en .env; nunca se devuelven
    app = FastAPI(title="IA5: verificador de descripciones generadas por IA", version=_version())
    app.add_middleware(CORSMiddleware, allow_origins=list(ajustes.ORIGENES_CORS), allow_methods=["GET", "POST"],
                       allow_headers=["Content-Type"])

    @app.exception_handler(RequestValidationError)
    async def _validacion(_: Request, e: RequestValidationError):
        campos = "; ".join(f"{'.'.join(str(x) for x in err['loc'][1:]) or 'cuerpo'}: {err['msg']}" for err in e.errors())
        return JSONResponse(status_code=422, content={"detail": f"Datos de entrada inválidos ({campos})."})

    @app.exception_handler(Exception)
    async def _inesperado(_: Request, e: Exception):
        log.exception("error no previsto en la API")  # el detalle queda en el log local; la respuesta no lo expone
        return JSONResponse(status_code=500, content={"detail": "Error interno de la API; revise el registro de la consola."})

    @app.get("/api/salud")
    def salud():
        return {"version": _version(), "modelos": _modelos_disponibles(), "hay_metricas": Path("reports/metrics.json").exists(),
                "generacion_disponible": _generacion_disponible(), "datos_origen": _origen_de_datos()}

    for modulo in (perfil, verificar, descripciones, metricas, anotacion):
        app.include_router(modulo.router)
    dist = Path("web/dist")
    if (dist / "index.html").exists():  # tras las rutas /api: un solo comando sirve la API y la interfaz (INT-018)
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="web")
    return app
