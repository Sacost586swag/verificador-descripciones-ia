"""Modelos pydantic de peticiones de la API. Reflejan `web/src/tipos/api.ts`: un cambio aquí exige cambiar ese archivo."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ia5.prediccion import MAX_DESCRIPCION

Verificador = Literal["mejor", "arbol_decision", "random_forest", "reglas"]


class PeticionVerificar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    perfil_id: str | None = None
    familia_id: str | None = None
    columna: str = Field(min_length=1, max_length=200)
    descripcion: str = Field(min_length=1, max_length=MAX_DESCRIPCION)
    verificador: Verificador = "mejor"
    unidad: str | None = Field(default=None, max_length=60)


class PeticionGenerar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    perfil_id: str | None = None
    familia_id: str | None = None
    columna: str = Field(min_length=1, max_length=200)
    modelo_alias: str = Field(min_length=1, max_length=60)


class PeticionAnotacion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    anotador: str
    id_item: str = Field(min_length=1, max_length=80)
    err_RANGO_FECHAS: bool
    err_UNIDADES: bool
    err_VALOR_INEXISTENTE: bool
    err_TIPO_COLUMNA: bool
    err_CIFRAS: bool
    otro_error: bool
    fragmento_error: str = Field(default="", max_length=2000)
    etiqueta: Literal["con_error", "sin_error"]
    no_verificable: bool = False
    duda: bool = False
    notas: str = Field(default="", max_length=2000)
