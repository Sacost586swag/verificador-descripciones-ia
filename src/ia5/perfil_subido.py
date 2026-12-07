"""Perfil de verdad de un CSV subido desde la interfaz (spec 05, INT-002).

Reutiliza la normalización, la exclusión de datos personales y el perfilado del corpus. El archivo vive solo en memoria:
nunca se escribe en disco ni se envía a un modelo.
"""
import csv
import hashlib
import io
import re
from pathlib import Path

import pandas as pd

from ia5.config import ErrorConfig, cargar_sources
from ia5.exclusion import PATRONES_NOMBRE_DEFECTO, ErrorIdentificador, columnas_a_excluir, comprobar_contenido
from ia5.normalizacion import ErrorDecimal, ErrorFecha, aplicar_alias, clave_canonica, normalizar_decimal, normalizar_fecha
from ia5.perfilado import perfilar

MAX_VALORES_UNICOS = 500
FORMATOS_FECHA_BARRA = ("DD/MM/AAAA", "MM/DD/AAAA")
_FECHA_BARRA = re.compile(r"\d{1,2}/\d{1,2}/\d{4}")
_FECHA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMERO_COMA = re.compile(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?")
_UMBRALES_TIPO = {"max_unicos_discreto": 20, "max_cardinalidad_rel_discreto": 0.05, "max_cardinalidad_rel_codigo": 0.05}


class ErrorSubida(Exception):
    """El CSV subido no se puede perfilar. El mensaje no incluye valores del archivo."""


def _decodificar(contenido: bytes) -> tuple[str, str]:
    try:
        texto, cod = contenido.decode("utf-8-sig"), "utf-8"
    except UnicodeDecodeError:
        texto, cod = contenido.decode("latin-1"), "latin-1"
    if "\ufffd" in texto:
        raise ErrorSubida("el archivo contiene caracteres que no se pueden decodificar; guárdelo como UTF-8 o latin-1")
    return texto, cod


def _separador(texto: str) -> str:
    cabecera = texto.split("\n", 1)[0]
    return max((",", ";", "\t", "|"), key=lambda s: cabecera.count(s)) if any(s in cabecera for s in ",;\t|") else ","


def _leer(texto: str, sep: str) -> pd.DataFrame:
    try:
        cabecera = next(csv.reader(io.StringIO(texto), delimiter=sep), [])
        repetidas = sorted({c for c in cabecera if cabecera.count(c) > 1})
        if repetidas:
            raise ErrorSubida(f"la cabecera tiene columnas repetidas: {repetidas}")
        df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False)
    except (ValueError, pd.errors.ParserError) as e:
        raise ErrorSubida(f"no se pudo leer el CSV ({type(e).__name__})") from e
    if df.empty or not len(df.columns):
        raise ErrorSubida("el archivo no tiene filas de datos")
    return df.replace("", pd.NA)


def _globales() -> dict:
    try:
        return cargar_sources()
    except ErrorConfig:
        return {}


def perfilar_csv(contenido: bytes, formato_fecha: str = "DD/MM/AAAA", separador_decimal: str = ",",
                 columna_temporal: str | None = None) -> dict:
    if formato_fecha not in FORMATOS_FECHA_BARRA:
        raise ErrorSubida(f"formato_fecha debe ser uno de {FORMATOS_FECHA_BARRA}, no {formato_fecha!r}")
    if separador_decimal not in (",", "."):
        raise ErrorSubida("separador_decimal debe ser «,» o «.»")
    texto, cod = _decodificar(contenido)
    sep = _separador(texto)
    df = _leer(texto, sep)
    claves, originales = aplicar_alias(list(df.columns), {})
    df = df.set_axis(claves, axis=1)
    globales = _globales()
    patrones = PATRONES_NOMBRE_DEFECTO + list(globales.get("patrones_nombre_sensible") or [])
    excluidas = columnas_a_excluir(df, {}, patrones)
    df = df.drop(columns=[e["nombre_original"] for e in excluidas])
    for c in list(df.columns):
        try:
            comprobar_contenido(df[[c]], globales.get("umbral_identificador", 0.05))
        except ErrorIdentificador:
            excluidas.append({"nombre_original": c, "motivo": "contenido"})
            df = df.drop(columns=[c])
    if not len(df.columns):
        raise ErrorSubida("todas las columnas parecen datos personales y se excluyeron; no queda nada que perfilar")
    fechas, decimales = {}, {}
    for c in df.columns:
        s = df[c].dropna().astype(str).str.strip()
        if not len(s):
            continue
        formato = formato_fecha if s.str.fullmatch(_FECHA_BARRA).all() else "AAAA-MM-DD" if s.str.fullmatch(_FECHA_ISO).all() else None
        try:
            if formato:
                df[c] = normalizar_fecha(df[c], formato, 0)
                fechas[c] = {"formato_origen": formato, "n_fallos": 0}
            elif separador_decimal == "," and s.str.fullmatch(_NUMERO_COMA).all() and s.str.contains(",").any():
                df[c] = normalizar_decimal(df[c], ",", ".", 0.0)
                decimales[c] = {"decimal": ",", "miles": ".", "n_fallos": 0}
        except (ErrorFecha, ErrorDecimal) as e:
            raise ErrorSubida(f"columna {originales.get(c, c)!r}: {e}") from e
    temporal = None
    if columna_temporal:
        temporal = clave_canonica(columna_temporal)
        if temporal not in fechas:
            raise ErrorSubida(f"columna_temporal {columna_temporal!r} no es una columna de fechas del archivo")
    elif fechas:
        temporal = next(iter(fechas))
    # mismo recorrido que el corpus: se vuelve a leer como texto, así «0101» conserva el cero y 5.0 no es «5.0»
    df = _leer(df.to_csv(index=False, lineterminator="\n"), ",")
    registro = {"fechas": fechas, "decimales": decimales, "alias_aplicados": {c: o for c, o in originales.items() if c != o},
                "excluidas": [{**e, "nombre_original": originales[e["nombre_original"]]} for e in excluidas]}
    familia = {"familia_id": "subido", "max_valores_unicos": MAX_VALORES_UNICOS,
               "umbrales_tipo": globales.get("umbrales_tipo", _UMBRALES_TIPO), "columnas_codigo": [], "tipos_forzados": {},
               "columna_temporal_principal": temporal}
    return perfilar(df, familia, {"archivo_id": "subido", "codificacion": cod, "separador": sep}, {},
                    hashlib.sha256(contenido).hexdigest(), registro)


def resumen_columnas(perfil: dict) -> list[dict]:
    return [{"clave": c["clave"], "nombre_original": c["nombre_original"], "tipo_logico": c["tipo_logico"],
             "es_codigo": bool(c["es_codigo"]), "pct_nulos": c["pct_nulos"], "n_unicos": c["n_unicos"]} for c in perfil["columnas"]]


def resumen_perfil(perfil: dict, perfil_id: str) -> dict:
    return {"perfil_id": perfil_id, "n_filas": perfil["n_filas"], "n_columnas": perfil["n_columnas"],
            "columnas": resumen_columnas(perfil),
            "excluidas": [{"nombre_original": e["nombre_original"], "motivo": e["motivo"]} for e in perfil.get("excluidas", [])]}
