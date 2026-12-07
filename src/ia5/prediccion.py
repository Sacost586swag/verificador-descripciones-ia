"""Verificación de una descripción (spec 05, INT-005). El CLI `predict` y la API usan este mismo código."""
import json
import re
import sys
from pathlib import Path

import pandas as pd

from ia5.config import ErrorConfig, cargar_reglas, cargar_units, unidad_confirmada
from ia5.entrenamiento import DIR_MODELOS, ErrorDatos, ErrorVersion, _proba_positiva, cargar_modelo
from ia5.normalizacion import clave_canonica
from ia5.perfilado import cargar_perfil
from ia5.rasgos import COLUMNAS_X, calcular_rasgos
from ia5.reglas import _plegar_enie, evaluar_reglas, veredicto

VERIFICADORES = ("mejor", "arbol_decision", "random_forest", "reglas")
MAX_DESCRIPCION = 5000
_ID_SEGURO = re.compile(r"[A-Za-z0-9_\-]+")


class ErrorPrediccion(Exception):
    """Entrada inválida (columna o perfil inexistente, descripción vacía). `estado` es el código HTTP sugerido."""

    def __init__(self, mensaje: str, estado: int = 422):
        super().__init__(mensaje)
        self.estado = estado


class ModeloNoDisponible(Exception):
    """No hay modelos entrenados utilizables."""


def id_corpus(familia_id: str, archivo_id: str) -> str:
    return f"corpus:{familia_id}:{archivo_id}"


def perfil_del_corpus(familia_id: str, archivo_id: str | None = None) -> tuple[dict, str]:
    """Perfil de verdad versionado de una tabla del corpus. Valida los identificadores: nunca arma rutas con texto libre."""
    for parte in (familia_id, archivo_id):
        if parte is not None and not _ID_SEGURO.fullmatch(parte):
            raise ErrorPrediccion("identificador de tabla inválido", 422)
    try:
        perfil = cargar_perfil(familia_id, archivo_id)
    except (OSError, KeyError, ErrorConfig):
        raise ErrorPrediccion(f"no hay perfil de verdad para la tabla {familia_id!r}; ejecute `python -m ia5 profile`", 404) from None
    return perfil, perfil["archivo_id"]


def unidad_del_corpus(familia_id: str, columna: str) -> dict | None:
    ruta = Path("configs/units.yaml")
    return unidad_confirmada(cargar_units(ruta), familia_id, columna) if ruta.exists() else None


def unidad_desde_texto(texto: str | None, cfg_reglas: dict) -> dict | None:
    """Unidad indicada por la persona (CSV subido). Si coincide con una variante conocida se usa su forma canónica."""
    if not texto or not texto.strip():
        return None
    variantes = {k.casefold(): v for k, v in cfg_reglas["unidades_canonicas"].items()}
    u = variantes.get(texto.strip().casefold())
    return {"unidad": u["unidad"], "factor": float(u["factor"])} if u else {"unidad": texto.strip(), "factor": 1.0}


def _modelo(verificador: str, dir_modelos: Path):
    nombre = verificador
    if verificador == "mejor":
        ruta = Path(dir_modelos) / "mejor_modelo.json"
        if not ruta.exists():
            raise ModeloNoDisponible("no hay modelos entrenados: ejecute `python -m ia5 train` o use el verificador «reglas»")
        nombre = json.loads(ruta.read_text(encoding="utf-8"))["nombre"]
    try:
        return nombre, *cargar_modelo(nombre, dir_modelos)
    except (ErrorDatos, ErrorVersion, OSError) as e:
        raise ModeloNoDisponible(str(e)) from e


def verificar(perfil: dict, columna: str, descripcion: str, verificador: str = "mejor", unidad: dict | None = None, *,
              plegar_enie: bool = False, cfg_reglas: dict | None = None, dir_modelos: Path = DIR_MODELOS) -> dict:
    if verificador not in VERIFICADORES:
        raise ErrorPrediccion(f"verificador debe ser uno de {VERIFICADORES}, no {verificador!r}")
    if not descripcion or not descripcion.strip():
        raise ErrorPrediccion("la descripción está vacía")
    if len(descripcion) > MAX_DESCRIPCION:
        raise ErrorPrediccion(f"la descripción supera {MAX_DESCRIPCION} caracteres")
    claves = {c["clave"] for c in perfil["columnas"]}
    if columna not in claves:
        columna = clave_canonica(columna)
    if columna not in claves:
        raise ErrorPrediccion(f"la columna {columna!r} no está en el perfil", 404)
    cfg = cfg_reglas if cfg_reglas is not None else cargar_reglas()
    resultados = evaluar_reglas(descripcion, perfil, columna, unidad, cfg, plegar_enie)
    x = {k: float(v) for k, v in calcular_rasgos(descripcion, perfil, columna, unidad, cfg, plegar_enie).items()}
    advertencias = [f"{r['tipo']} no se evaluó: {r['explicacion']}" for r in resultados if not r["evaluable"]]
    out = {"reglas": resultados, "features": x, "advertencias": advertencias}
    if verificador == "reglas":
        return {"etiqueta": veredicto(resultados), "probabilidad": None, "umbral": None, "verificador": "reglas", **out,
                "datos_origen": "real"}
    nombre, pipe, meta = _modelo(verificador, Path(dir_modelos))
    p = float(_proba_positiva(pipe, pd.DataFrame([x])[list(COLUMNAS_X)])[0])
    return {"etiqueta": "con_error" if p >= meta["umbral"] else "sin_error", "probabilidad": p, "umbral": float(meta["umbral"]),
            "verificador": nombre, **out, "datos_origen": meta["datos_origen"]}


def verificar_en_corpus(familia_id: str, columna: str, descripcion: str, verificador: str = "mejor", archivo_id: str | None = None,
                        unidad_texto: str | None = None, **kw) -> dict:
    perfil, _ = perfil_del_corpus(familia_id, archivo_id)
    claves = {c["clave"] for c in perfil["columnas"]}
    clave = columna if columna in claves else clave_canonica(columna)
    cfg = kw.pop("cfg_reglas", None) or cargar_reglas()
    unidad = unidad_desde_texto(unidad_texto, cfg) if unidad_texto else unidad_del_corpus(familia_id, clave)
    return verificar(perfil, clave, descripcion, verificador, unidad, plegar_enie=_plegar_enie(familia_id), cfg_reglas=cfg, **kw)


def comando_predict(args) -> int:
    familia, csv_ruta = getattr(args, "familia", None), getattr(args, "csv", None)
    columna, descripcion = getattr(args, "columna", None), getattr(args, "descripcion", None)
    if bool(familia) == bool(csv_ruta) or not columna or not descripcion:
        print("predict: indique --columna, --descripcion y exactamente uno de --familia (tabla del corpus) o --csv (archivo propio)",
              file=sys.stderr)
        return 1
    verificador = getattr(args, "verificador", None) or "mejor"
    try:
        if familia:
            r = verificar_en_corpus(familia, columna, descripcion, verificador, unidad_texto=getattr(args, "unidad", None))
        else:
            from ia5.perfil_subido import ErrorSubida, perfilar_csv
            try:
                perfil = perfilar_csv(Path(csv_ruta).read_bytes())
            except ErrorSubida as e:
                print(f"predict: {e}", file=sys.stderr)
                return 1
            cfg = cargar_reglas()
            r = verificar(perfil, columna, descripcion, verificador, unidad_desde_texto(getattr(args, "unidad", None), cfg), cfg_reglas=cfg)
    except (ErrorPrediccion, ModeloNoDisponible, ErrorConfig, OSError) as e:
        print(f"predict: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0
