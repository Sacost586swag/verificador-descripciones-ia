import csv
import io
import json
import math
import os
import re
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd


class ErrorLectura(Exception):
    """El CSV no se pudo decodificar con la codificación declarada, o tiene U+FFFD."""


class ErrorDecimal(Exception):
    """Más valores no interpretables como decimal que la tolerancia (porcentaje)."""


class ErrorAlias(Exception):
    """Dos cabeceras de la misma tabla dan la misma clave canónica."""


class ErrorColumna(Exception):
    """La config declara una columna (fecha o decimal) que la tabla no tiene tras alias y exclusión."""


class ErrorFecha(Exception):
    """Fechas sin interpretar sobre la tolerancia, o que contradicen el formato declarado."""

    def __init__(self, mensaje: str, ejemplos: list[str]):
        super().__init__(f"{mensaje}: {ejemplos}")
        self.ejemplos = ejemplos


# formato -> (regex, posiciones de dia, mes y anio en los grupos). Dia y mes aceptan 1-2 digitos (SRI).
_FORMATOS_FECHA = {
    "DD/MM/AAAA": (re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})"), (1, 2, 3)),
    "MM/DD/AAAA": (re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})"), (2, 1, 3)),
    "AAAA-MM-DD": (re.compile(r"(\d{4})-(\d{2})-(\d{2})"), (3, 2, 1)),
}


def clave_canonica(nombre: str) -> str:
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", nombre) if not unicodedata.combining(c))
    return re.sub(r"[^A-Z0-9]+", "_", sin_tildes.upper()).strip("_")


def leer_csv(ruta: Path, codificacion: str, separador: str) -> pd.DataFrame:
    # utf-8 se lee como utf-8-sig: el archivo SRI 2026 trae BOM.
    codec = "utf-8-sig" if codificacion.lower().replace("_", "-") in ("utf-8", "utf8") else codificacion
    try:
        texto = Path(ruta).read_bytes().decode(codec)
        if "\ufffd" in texto:
            raise ValueError("contiene U+FFFD")
        # pandas renombra las cabeceras repetidas (PAIS.1) sin avisar: se mira la cabecera cruda.
        cabecera = next(csv.reader(io.StringIO(texto), delimiter=separador), [])
        repetidas = sorted({c for c in cabecera if cabecera.count(c) > 1})
        if repetidas:
            raise ErrorLectura(f"{ruta}: cabecera duplicada {repetidas}")
        df = pd.read_csv(io.StringIO(texto), sep=separador, dtype=str, keep_default_na=False)
    except (ValueError, pd.errors.ParserError) as e:  # UnicodeDecodeError y EmptyDataError son ValueError
        raise ErrorLectura(f"{ruta}: no se pudo leer con codificación {codificacion!r} ({e})") from e
    return df.replace("", pd.NA)


def aplicar_alias(columnas: list[str], alias: dict[str, str]) -> tuple[list[str], dict[str, str]]:
    claves, originales = [], {}
    for col in columnas:
        clave = clave_canonica(alias.get(col, col))
        if not clave:
            raise ErrorAlias(f"la cabecera {col!r} no tiene letras ni dígitos: clave canónica vacía")
        if clave in originales:
            previa = originales[clave]
            raise ErrorAlias(f"cabecera duplicada {col!r}" if previa == col
                             else f"{previa!r} y {col!r} dan la misma clave {clave!r}")
        originales[clave] = col
        claves.append(clave)
    return claves, originales


def normalizar_fecha(serie: pd.Series, formato: str, tolerancia: int) -> pd.Series:
    """Pasa a ISO con el formato declarado; nunca autodetecta DD/MM frente a MM/DD."""
    patron, (i_dia, i_mes, i_anio) = _FORMATOS_FECHA[formato]
    resultado, fallos, contradicen = [], [], []
    for valor in serie:
        iso = pd.NA
        if not pd.isna(valor):
            m = patron.fullmatch(str(valor))
            if not m:
                fallos.append(str(valor))
            elif "/" in formato and int(m[i_mes]) > 12:
                contradicen.append(str(valor))
            else:
                try:
                    iso = date(int(m[i_anio]), int(m[i_mes]), int(m[i_dia])).isoformat()
                except ValueError:
                    fallos.append(str(valor))
        resultado.append(iso)
    if contradicen:
        raise ErrorFecha(f"valores que contradicen el formato {formato}", contradicen[:10])
    if len(fallos) > tolerancia:
        raise ErrorFecha(f"{len(fallos)} fechas sin interpretar con {formato} (tolerancia {tolerancia})", fallos[:10])
    return pd.Series(resultado, index=serie.index, dtype="string")


def normalizar_decimal(serie: pd.Series, decimal: str, miles: str | None, tolerancia: float) -> pd.Series:
    """Texto a float con separadores declarados. `tolerancia` es el porcentaje de fallos sobre no nulos."""
    texto = serie.astype("string")
    if miles:
        texto = texto.str.replace(miles, "", regex=False)
    if decimal != ".":
        # Un "." suelto no es separador declarado: sin esto "1.234" se leería como 1.234 en silencio.
        texto = texto.str.replace(".", "!", regex=False).str.replace(decimal, ".", regex=False)
    numeros = pd.to_numeric(texto, errors="coerce").astype(float)
    numeros = numeros.where(numeros.abs() != math.inf)  # inf e "1e999" cuentan como fallo
    n_fallos = int((numeros.isna() & serie.notna()).sum())
    pct = 100 * n_fallos / serie.notna().sum() if n_fallos else 0.0
    if pct > tolerancia:
        raise ErrorDecimal(f"{n_fallos} valores no interpretables ({pct:.2f} %) superan la tolerancia de {tolerancia} %")
    return numeros


def ruta_procesado(familia_id: str, archivo_id: str) -> Path:
    return Path("data/processed") / familia_id / f"{archivo_id}.csv"


def ruta_registro(familia_id: str, archivo_id: str) -> Path:
    return Path("data/processed") / familia_id / f"{archivo_id}.registro.json"


def normalizar_tabla(df: pd.DataFrame, familia: dict, archivo: dict) -> tuple[pd.DataFrame, dict]:
    """Alias y clave canónica, exclusión por nombre, contenido sobre las retenidas, fechas y decimales."""
    # exclusion importa clave_canonica de este módulo: importarlo arriba sería circular.
    from ia5.exclusion import PATRONES_NOMBRE_DEFECTO, columnas_a_excluir, comprobar_contenido

    claves, originales = aplicar_alias(list(df.columns), familia.get("alias_columnas") or {})
    df = df.set_axis(claves, axis=1)
    patrones = PATRONES_NOMBRE_DEFECTO + (familia.get("patrones_nombre_sensible") or [])
    excluidas = columnas_a_excluir(df, familia, patrones)
    df = df.drop(columns=[e["nombre_original"] for e in excluidas])
    comprobar_contenido(df, familia["umbral_identificador"])
    registro = {
        "fechas": {}, "decimales": {},
        "alias_aplicados": {c: o for c, o in originales.items() if c != o},
        "excluidas": [{**e, "nombre_original": originales[e["nombre_original"]]} for e in excluidas],
    }
    for clave, formato in (archivo.get("formato_fecha") or {}).items():
        antes = _columna_declarada(df, clave, "formato_fecha")
        df[clave] = normalizar_fecha(antes, formato, archivo.get("tolerancia_fallos_fecha", 0))
        registro["fechas"][clave] = {"formato_origen": formato, "n_fallos": int((antes.notna() & df[clave].isna()).sum())}
    for clave, d in (archivo.get("columnas_decimales") or {}).items():
        antes = _columna_declarada(df, clave, "columnas_decimales")
        df[clave] = normalizar_decimal(antes, d["decimal"], d.get("miles"), archivo.get("tolerancia_fallos_decimal", 0.0))
        registro["decimales"][clave] = {**d, "n_fallos": int((antes.notna() & df[clave].isna()).sum())}
    return df, registro


def _columna_declarada(df: pd.DataFrame, clave: str, campo: str) -> pd.Series:
    if clave not in df.columns:
        raise ErrorColumna(f"{campo}: la columna {clave!r} no está en la tabla (¿clave canónica? ¿excluida?)")
    return df[clave]


def _escribir(ruta: Path, escribir) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".part")
    escribir(temporal)
    os.replace(temporal, ruta)


def normalizar_familia(cfg: dict, familia_id: str, aceptar_cambio: bool = False) -> Path:
    # config y descarga importan este módulo: mismo motivo que en normalizar_tabla.
    from ia5.config import familia as buscar_familia
    from ia5.descarga import ErrorDescarga, FuenteExcluida, registrar_manifiesto, ruta_raw, sha256_archivo

    f = buscar_familia(cfg, familia_id)
    if f["excluida"]:
        raise FuenteExcluida(f"{familia_id}: fuente excluida ({f.get('motivo_exclusion') or 'sin motivo'}); no se normaliza")
    familia = {"umbral_identificador": cfg["umbral_identificador"],
               "patrones_nombre_sensible": cfg.get("patrones_nombre_sensible"), **f}
    a = next(x for x in f["archivos"] if x["archivo_id"] == f["archivo_principal"])
    crudo = ruta_raw(familia_id, a["archivo_id"])
    if not crudo.exists():
        raise ErrorDescarga(f"{crudo}: no existe; " + ("colóquelo a mano (descarga manual)" if a["descarga"] == "manual"
                                                         else "ejecute download antes"))
    if a["descarga"] == "manual":
        entrada = {
            "familia_id": familia_id, "archivo_id": a["archivo_id"], "url": a.get("url"),
            "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "bytes": crudo.stat().st_size, "sha256": sha256_archivo(crudo), "codificacion": a["codificacion"],
        }
        if not registrar_manifiesto({**entrada, "sha256_esperado": a.get("sha256_esperado")}, aceptar_cambio):
            raise ErrorDescarga(f"{crudo}: SHA-256 distinto del registrado; no se normaliza (use --aceptar-cambio)")
    df, registro = normalizar_tabla(leer_csv(crudo, a["codificacion"], a["separador"]), familia, a)
    salida = ruta_procesado(familia_id, a["archivo_id"])
    _escribir(salida, lambda p: df.to_csv(p, index=False, encoding="utf-8", lineterminator="\n"))
    _escribir(ruta_registro(familia_id, a["archivo_id"]), lambda p: p.write_text(
        json.dumps(registro, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"))
    return salida
