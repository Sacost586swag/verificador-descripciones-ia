import os
import re

from fastapi import APIRouter, HTTPException

from ia5.api.esquemas import PeticionGenerar
from ia5.api.rutas.comun import obtener_perfil
from ia5.clientes import comprobar_clientes, ocultar_secretos
from ia5.config import ErrorConfig, cargar_models
from ia5.generacion import GeneracionAbortada, generar_una
from ia5.normalizacion import clave_canonica
from ia5.prompts_es import PromptsIncompatibles, cargar_prompts
from ia5.registro import ErrorRegistro, RUTA_DESCRIPCIONES, leer_descripciones, ultimo_por_id

router = APIRouter(prefix="/api")
_ID = re.compile(r"[A-Za-z0-9_\-]+")


@router.get("/descripciones")
def descripciones_guardadas(familia_id: str, columna: str):
    """Descripciones ya generadas (de los tres modelos) para una columna del corpus. No requiere claves ni red."""
    if not _ID.fullmatch(familia_id):
        raise HTTPException(422, "familia_id inválido")
    if not RUTA_DESCRIPCIONES.exists():
        return []
    try:
        regs = ultimo_por_id(leer_descripciones()).values()
    except ErrorRegistro as e:
        raise HTTPException(500, f"descriptions.jsonl no se pudo leer: {e}") from None
    clave = clave_canonica(columna)
    return sorted(({"id_descripcion": r["id_descripcion"], "modelo_alias": r["modelo_alias"], "descripcion": r["descripcion"],
                    "datos_origen": r["datos_origen"]} for r in regs
                   if r["estado"] == "ok" and r["familia_id"] == familia_id and clave_canonica(r["columna"]) == clave),
                  key=lambda r: (r["modelo_alias"], r["id_descripcion"]))


@router.post("/descripciones/generar")
def generar_descripcion(p: PeticionGenerar):
    """Genera una descripción nueva para la demo (no se guarda). Solo con tablas del corpus, nunca con CSV subidos."""
    if p.perfil_id and not p.perfil_id.startswith("corpus:"):
        raise HTTPException(422, "Generar solo opera con tablas del corpus: los archivos subidos no se envían a ningún modelo.")
    perfil, familia_id = obtener_perfil(p.perfil_id, p.familia_id)
    clave = clave_canonica(p.columna)
    col = next((c for c in perfil["columnas"] if c["clave"] in (p.columna, clave)), None)
    if col is None:
        raise HTTPException(404, f"La columna {p.columna!r} no está en la tabla.")
    try:
        cfg, prompts = cargar_models(), cargar_prompts()
    except (ErrorConfig, PromptsIncompatibles) as e:
        raise HTTPException(503, f"La generación no está configurada: {e}") from None
    estado = {e["alias"]: e for e in comprobar_clientes(cfg)}
    if p.modelo_alias not in estado:
        raise HTTPException(422, f"Modelo desconocido: {p.modelo_alias!r}. Disponibles: {', '.join(estado)}.")
    if not estado[p.modelo_alias]["disponible"]:
        raise HTTPException(503, f"El modelo {p.modelo_alias} no está disponible (falta {', '.join(estado[p.modelo_alias]['falta'])}). "
                                 "Elija una descripción guardada.")
    secretos = [v for m in cfg["modelos"] for v in (m["base_url_env"], m["api_key_env"]) if v]
    try:
        reg = generar_una(familia_id, perfil["archivo_id"], col["clave"], col["nombre_original"], p.modelo_alias, cfg, prompts,
                          cfg["condicion_generacion"])
    except Exception as e:  # noqa: BLE001  un fallo del servicio externo nunca expone claves ni rastros internos
        raise HTTPException(503, "No se pudo generar la descripción: " + ocultar_secretos(f"{type(e).__name__}: {e}", os.environ, secretos)
                            + ". Elija una descripción guardada.") from None
    if reg["estado"] != "ok":
        raise HTTPException(503, f"No se pudo generar la descripción ({reg['estado']}): {reg['mensaje_error']}. Elija una descripción guardada.")
    return {"descripcion": reg["descripcion"], "modelo_alias": reg["modelo_alias"], "modelo_id": reg["modelo_id"],
            "fecha_utc": reg["fecha_utc"], "datos_origen": reg["datos_origen"]}
