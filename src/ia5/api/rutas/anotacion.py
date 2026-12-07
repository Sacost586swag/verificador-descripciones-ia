"""Anotación desde la interfaz. Ciega por construcción: esta ruta solo lee la hoja del anotador, nunca la clave
(`clave_anotacion.csv`), las reglas ni los features. Cada anotador escribe solo en su propia hoja."""
import re
from datetime import date
from pathlib import Path

from fastapi import APIRouter, HTTPException

from ia5.anotacion import RUTA_ANOTACIONES, guardar_fila_atomica, leer_hoja
from ia5.api.esquemas import PeticionAnotacion

router = APIRouter(prefix="/api")
_ANOTADOR = re.compile(r"[A-Za-z0-9_.\-]{1,40}")
CLAVES_ITEM = ("id_item", "familia_id", "columna", "descripcion", "perfil_verdad", "progreso")


def _hoja(anotador: str) -> Path:
    if not _ANOTADOR.fullmatch(anotador) or anotador.startswith("."):
        raise HTTPException(422, "El nombre del anotador solo admite letras, números, punto, guion y guion bajo (máximo 40).")
    ruta = Path(RUTA_ANOTACIONES) / "hojas" / f"{anotador}.csv"
    if not ruta.exists():
        raise HTTPException(404, f"No existe la hoja de anotación de «{anotador}». Créela con `python -m ia5 annotation-sheet --anotador {anotador}`.")
    return ruta


def _progreso(hoja) -> dict:
    return {"hechos": int(hoja["etiqueta"].isin(["con_error", "sin_error"]).sum()), "total": int(len(hoja))}


@router.get("/anotacion/siguiente")
def siguiente(anotador: str):
    try:
        hoja = leer_hoja(_hoja(anotador))
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    pendientes = hoja[~hoja["etiqueta"].isin(["con_error", "sin_error"])]
    if pendientes.empty:
        return {"terminado": True, "progreso": _progreso(hoja)}
    fila = pendientes.iloc[0]
    return {**{c: fila[c] for c in CLAVES_ITEM if c != "progreso"}, "progreso": _progreso(hoja)}


@router.post("/anotacion")
def guardar(p: PeticionAnotacion):
    ruta = _hoja(p.anotador)
    fila = {"id_item": p.id_item, "anotador": p.anotador, "fecha_anotacion": date.today().isoformat(), "etiqueta": p.etiqueta,
            "fragmento_error": p.fragmento_error, "notas": p.notas,
            **{c: int(getattr(p, c)) for c in ("err_RANGO_FECHAS", "err_UNIDADES", "err_VALOR_INEXISTENTE", "err_TIPO_COLUMNA",
                                                "err_CIFRAS", "otro_error", "no_verificable", "duda")}}
    try:
        guardar_fila_atomica(ruta, fila)
    except ValueError as e:
        raise HTTPException(404 if "id_item desconocido" in str(e) else 422, str(e)) from None
    return {"guardado": True, "progreso": _progreso(leer_hoja(ruta))}
