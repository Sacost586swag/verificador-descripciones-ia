from fastapi import HTTPException

from ia5.api.almacen import ALMACEN
from ia5.prediccion import ErrorPrediccion, perfil_del_corpus


def obtener_perfil(perfil_id: str | None, familia_id: str | None) -> tuple[dict, str | None]:
    """Perfil de verdad y `familia_id` (None si el perfil es un CSV subido). `perfil_id` del corpus: `corpus:<familia>:<archivo>`."""
    try:
        if perfil_id:
            if perfil_id.startswith("corpus:"):
                partes = perfil_id.split(":", 2)
                if len(partes) != 3:
                    raise HTTPException(422, "perfil_id del corpus inválido (se espera corpus:<familia>:<archivo>)")
                return perfil_del_corpus(partes[1], partes[2])[0], partes[1]
            perfil = ALMACEN.obtener(perfil_id)
            if perfil is None:
                raise HTTPException(404, "El perfil expiró o no existe; vuelva a subir el archivo.")
            return perfil, None
        if familia_id:
            return perfil_del_corpus(familia_id)[0], familia_id
    except ErrorPrediccion as e:
        raise HTTPException(e.estado, str(e)) from None
    raise HTTPException(422, "Indique perfil_id o familia_id.")
