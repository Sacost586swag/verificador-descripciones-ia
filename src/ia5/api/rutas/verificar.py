from fastapi import APIRouter, HTTPException

from ia5.api.esquemas import PeticionVerificar
from ia5.api.rutas.comun import obtener_perfil
from ia5.config import ErrorConfig, cargar_reglas
from ia5.normalizacion import clave_canonica
from ia5.prediccion import ErrorPrediccion, ModeloNoDisponible, unidad_del_corpus, unidad_desde_texto, verificar
from ia5.reglas import _plegar_enie

router = APIRouter(prefix="/api")


@router.post("/verificar")
def verificar_descripcion(p: PeticionVerificar):
    perfil, familia_id = obtener_perfil(p.perfil_id, p.familia_id)
    try:
        cfg = cargar_reglas()
        clave = p.columna if p.columna in {c["clave"] for c in perfil["columnas"]} else clave_canonica(p.columna)
        # Tabla del corpus: unidad de units.yaml. CSV subido: solo la que indique la persona (si no, UNIDADES no se evalúa).
        unidad = (unidad_desde_texto(p.unidad, cfg) if p.unidad else unidad_del_corpus(familia_id, clave)) if familia_id else unidad_desde_texto(p.unidad, cfg)
        return verificar(perfil, clave, p.descripcion, p.verificador, unidad, plegar_enie=_plegar_enie(familia_id) if familia_id else False,
                         cfg_reglas=cfg)
    except ErrorPrediccion as e:
        raise HTTPException(e.estado, str(e)) from None
    except ModeloNoDisponible as e:
        raise HTTPException(503, f"{e}. Mientras tanto puede usar el verificador «reglas».") from None
    except ErrorConfig as e:
        raise HTTPException(500, "La configuración de las reglas no es válida; revise configs/reglas.yaml.") from None
