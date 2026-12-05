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


def _codec(codificacion: str) -> str:
    # utf-8 se lee como utf-8-sig: el archivo SRI 2026 trae BOM.
    return "utf-8-sig" if codificacion.lower().replace("_", "-") in ("utf-8", "utf8") else codificacion


def leer_csv(ruta: Path, codificacion: str, separador: str) -> pd.DataFrame:
    try:
        texto = Path(ruta).read_bytes().decode(_codec(codificacion))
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
    from ia5.descarga import ErrorDescarga, FuenteExcluida, _leer_manifiesto, registrar_manifiesto, ruta_raw, sha256_archivo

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
    sha = sha256_archivo(crudo)
    if a["descarga"] == "manual":
        entrada = {
            "familia_id": familia_id, "archivo_id": a["archivo_id"], "url": a.get("url"),
            "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "bytes": crudo.stat().st_size, "sha256": sha, "codificacion": a["codificacion"],
        }
        previa = next((e for e in _leer_manifiesto() if (e["familia_id"], e["archivo_id"]) == (familia_id, a["archivo_id"])), None)
        esperado = a.get("sha256_esperado")
        # mismo SHA ya registrado (y de acuerdo con el esperado): no se reescribe, se conserva la fecha original
        if not (previa and previa["sha256"] == sha and (not esperado or esperado.lower() == sha)) \
                and not registrar_manifiesto({**entrada, "sha256_esperado": esperado}, aceptar_cambio):
            raise ErrorDescarga(f"{crudo}: SHA-256 distinto del registrado; no se normaliza (use --aceptar-cambio)")
    df, registro = normalizar_tabla(leer_csv(crudo, a["codificacion"], a["separador"]), familia, a)
    registro["sha256_origen"] = sha  # profile compara con el manifiesto: procesado de otro crudo = obsoleto
    salida = ruta_procesado(familia_id, a["archivo_id"])
    _escribir(salida, lambda p: df.to_csv(p, index=False, encoding="utf-8", lineterminator="\n"))
    _escribir(ruta_registro(familia_id, a["archivo_id"]), lambda p: p.write_text(
        json.dumps(registro, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"))
    return salida


# --- Diagnóstico de hipótesis H1 a H6 (DAT-013): informa, no normaliza ni aborta por contradicción ---

# \? primero: el motor busca el literal y solo entonces mira los vecinos (rápido en archivos de 100 MB).
_INTERROGACION_EN_PALABRA = re.compile(r"\?(?<=[^\W\d_]\?)(?=[^\W\d_])")
_SUFIJO_FECHA = re.compile(r"\(([DMA]{2}/[DMA]{2}/[DMA]{2,4})\)")
_PALABRA_CON_INTERROGACION = re.compile(r"\w*\?\w*")
# shortcut: heurística de mojibake UTF-8 leído como latin-1/cp1252 (Ã o Â + símbolo); mejorar si hay falsos positivos.
_MOJIBAKE = re.compile(r"[ÃÂ][^\x00-\x7fA-Za-zÀ-ÿ\s]")
FORMAS_FRECUENTES = 5
# Las cifras de H6 son la hipótesis tal como la dio el encargo, no un umbral.
H6_FILAS, H6_CODIFICACION, H6_PCT_NULOS_COLOR_2 = 241363, "latin-1", 31.6
ENUNCIADOS = {
    "H1": "Cambian las cabeceras entre años (AVALÚO/AVALUO, PAÍS/PAIS).",
    "H2": "Cambia la codificación entre años.",
    "H3": "Cambia el formato de fecha entre años.",
    "H4": "El cantón es código o nombre según el año.",
    "H5": "En 2025 se pierde la Ñ.",
    "H6": "El archivo 2026 tiene 241.363 filas, codificación latin-1 y 31,6 % de nulos en COLOR 2.",
}


def contar_corruptos(texto: str) -> int:
    """U+FFFD más los `?` con una letra a cada lado (IMPORTACI?N: la Ñ perdida como signo literal)."""
    return texto.count("\ufffd") + len(_INTERROGACION_EN_PALABRA.findall(texto))


def ruta_diagnostico(familia_id: str) -> Path:
    return Path("data/profiles") / familia_id / "diagnostico.json"


def _clave(cabecera: str, alias: dict) -> str:
    return clave_canonica(alias.get(cabecera, cabecera))


def _formas_corruptas(df: pd.DataFrame, por_clave: dict[str, str], familia: dict) -> list[dict]:
    """Formas con `?` entre letras, solo de columnas retenidas (ni por lista ni por patrón de nombre) y categóricas."""
    from ia5.exclusion import PATRONES_NOMBRE_DEFECTO, columnas_a_excluir
    from ia5.tipos import asignar_tipo

    patrones = PATRONES_NOMBRE_DEFECTO + (familia.get("patrones_nombre_sensible") or [])
    excluidas = {e["nombre_original"] for e in columnas_a_excluir(pd.DataFrame(columns=list(por_clave)), familia, patrones)}
    cuentas: dict[str, int] = {}
    for clave, col in por_clave.items():
        serie = df[col].dropna().astype(str)
        con_signo = serie[serie.str.contains(_INTERROGACION_EN_PALABRA)]  # filtro barato antes de clasificar el tipo
        if clave in excluidas or con_signo.empty:
            continue
        # booleano = 2 valores de texto: tampoco puede ser un identificador.
        if asignar_tipo(serie, clave, familia, familia["max_valores_unicos"])[0] not in ("categorico", "booleano"):
            continue
        for valor, n in con_signo.value_counts().items():
            for forma in _PALABRA_CON_INTERROGACION.findall(valor):
                if contar_corruptos(forma):
                    cuentas[forma] = cuentas.get(forma, 0) + n
    return [{"forma": f, "n": n} for f, n in sorted(cuentas.items(), key=lambda x: (-x[1], x[0]))[:FORMAS_FRECUENTES]]


def _diagnosticar_anio(ruta: Path, a: dict, familia: dict, alias: dict, umbral_canton: float,
                       notas: list[str]) -> tuple[dict, float | None]:
    """Devuelve la entrada de `anios` y el % de nulos de COLOR_2 (solo lo usa H6)."""
    datos = ruta.read_bytes()
    # Hechos de los bytes (la codificación declarada no prueba nada: latin-1 decodifica cualquier byte).
    # Se decodifica el archivo entero: 100 MB caben y un prefijo podría omitir un byte no UTF-8 tardío.
    try:
        datos.decode("utf-8")
        utf8_valido = True
    except UnicodeDecodeError:
        utf8_valido = False
    observada = "ascii" if datos.isascii() else "utf-8" if utf8_valido else "no-utf-8"
    bom = datos.startswith(b"\xef\xbb\xbf")
    # F7: se cuenta sobre el texto decodificado con errors="replace" aunque leer_csv rechace el archivo.
    texto = datos.decode(_codec(a["codificacion"]), errors="replace")
    del datos
    n_corruptos, n_mojibake = contar_corruptos(texto), len(_MOJIBAKE.findall(texto))
    del texto
    entrada = {"anio": a["anio"], "archivo_id": a["archivo_id"], "cabeceras": None, "codificacion": a["codificacion"],
               "codificacion_observada": observada, "bom_utf8": bom, "utf8_estricto_valido": utf8_valido,
               "n_mojibake": n_mojibake, "formato_fecha": a.get("formato_fecha") or None,
               "canton_representacion": None, "n_caracteres_corruptos": n_corruptos,
               "formas_corruptas_frecuentes": None, "n_filas": None}
    try:
        df = leer_csv(ruta, a["codificacion"], a["separador"])
    except ErrorLectura as e:
        notas.append(f"{a['anio']}: lectura fallida, campos null: {e}")
        return entrada, None
    entrada["cabeceras"], entrada["n_filas"] = list(df.columns), len(df)
    por_clave = {_clave(c, alias): c for c in df.columns}
    entrada["formas_corruptas_frecuentes"] = _formas_corruptas(df, por_clave, familia) if n_corruptos else []
    if "CANTON" in por_clave:
        valores = df[por_clave["CANTON"]].dropna().astype(str)
        if len(valores):
            entrada["canton_representacion"] = "codigo" if valores.str.fullmatch(r"\d+").mean() > umbral_canton else "nombre"
    color_2 = 100 * float(df[por_clave["COLOR_2"]].isna().mean()) if "COLOR_2" in por_clave and len(df) else None
    return entrada, color_2


def _agrupar(anios: list[dict], valor) -> list[str]:
    grupos: dict[str, list[int]] = {}
    for a in anios:
        grupos.setdefault(str(valor(a)), []).append(a["anio"])
    return [f"{v}: {', '.join(map(str, ys))}" for v, ys in grupos.items()]


def _estado_comparado(valores: list) -> str:
    """Con menos de dos años con dato no concluye; con un solo valor refuta; con varios confirma."""
    return "no_concluyente" if len(valores) < 2 else ("refutada" if len(set(valores)) == 1 else "confirmada")


def _h1(anios: list[dict], alias: dict) -> tuple[str, list[str]]:
    con = [a for a in anios if a["cabeceras"]]
    claves: dict[str, dict[int, str]] = {}
    for a in con:
        for c in a["cabeceras"]:
            claves.setdefault(_clave(c, alias), {})[a["anio"]] = c
    evidencia = []
    for k, v in claves.items():
        if len(set(v.values())) > 1:
            escritas: dict[str, list[int]] = {}
            for y, raw in sorted(v.items()):
                escritas.setdefault(raw, []).append(y)
            evidencia.append(f"{k}: " + "; ".join(f"{raw!r} en {', '.join(map(str, ys))}" for raw, ys in escritas.items()))
    evidencia += [f"{k}: solo en {', '.join(map(str, sorted(v)))}" for k, v in claves.items() if len(v) < len(con)]
    return ("no_concluyente" if len(con) < 2 else "confirmada" if evidencia else "refutada",
            evidencia or ["cabeceras iguales en los años leídos"])


def _declara_utf8(codificacion: str) -> bool:
    return _codec(codificacion) == "utf-8-sig"


def _h2(anios: list[dict]) -> tuple[str, list[str]]:
    """Sale de los bytes de cada año; un archivo solo ASCII sirve para cualquier codificación y no cuenta."""
    evidencia = [f"bytes {linea}" for linea in _agrupar(anios, lambda a: a["codificacion_observada"])]
    con_bom = [a["anio"] for a in anios if a["bom_utf8"]]
    if con_bom:
        evidencia.append(f"BOM UTF-8 en: {', '.join(map(str, con_bom))}")
    for a in anios:
        if a["n_mojibake"]:
            evidencia.append(f"{a['anio']}: {a['n_mojibake']} secuencias de mojibake al leer con {a['codificacion']}")
        if a["codificacion_observada"] != "ascii" and _declara_utf8(a["codificacion"]) != (a["codificacion_observada"] == "utf-8"):
            evidencia.append(f"{a['anio']}: la codificación declarada ({a['codificacion']}) discrepa de los bytes ({a['codificacion_observada']})")
    evidencia += [f"declarada {linea}" for linea in _agrupar(anios, lambda a: a["codificacion"])]
    estado = _estado_comparado([a["codificacion_observada"] for a in anios if a["codificacion_observada"] != "ascii"])
    return estado, evidencia


def _h5(anios: list[dict]) -> tuple[str, list[str]]:
    a2025 = next((a for a in anios if a["anio"] == 2025), None)
    estado = "no_concluyente" if a2025 is None else "confirmada" if a2025["n_caracteres_corruptos"] else "refutada"
    evidencia = [f"{a['anio']}: {a['n_caracteres_corruptos']} caracteres corruptos" for a in anios]
    otros = [a["anio"] for a in anios if a["anio"] != 2025 and a["n_caracteres_corruptos"]]
    if otros:
        evidencia.append(f"también afecta: {', '.join(map(str, otros))}")
    for a in anios:
        if a["formas_corruptas_frecuentes"]:
            formas = ", ".join(f"{x['forma']} ({x['n']})" for x in a["formas_corruptas_frecuentes"])
            evidencia.append(f"{a['anio']}: formas más frecuentes en columnas categóricas retenidas: {formas}")
    evidencia.append("el conteo total no distingue la Ñ de otras tildes perdidas; las formas frecuentes permiten a una persona "
                     "distinguir Ñ (p. ej. ESPA?A) de otras tildes (p. ej. IMPORTACI?N)")
    return estado, evidencia


def _h3(anios: list[dict], alias: dict) -> tuple[str, list[str]]:
    firmas, evidencia, sin_dato = {}, [], []
    for a in anios:
        sufijos = {c: m[1] for c in a["cabeceras"] or [] if (m := _SUFIJO_FECHA.search(c))}
        declarado = a["formato_fecha"] or {}
        for c, suf in sufijos.items():
            f = declarado.get(_clave(c, alias))
            if f and f != suf:
                evidencia.append(f"{a['anio']}: la cabecera {c!r} dice ({suf}) y el formato declarado es {f}")
        firma = sorted(set(declarado.values()) or set(sufijos.values()))
        if firma:
            firmas[a["anio"]] = ", ".join(firma)
        elif a["cabeceras"]:
            sin_dato.append(a["anio"])
    resumen = _agrupar([{"anio": y, "f": f} for y, f in firmas.items()], lambda a: a["f"])
    if sin_dato:
        resumen.append(f"sin formato declarado ni sufijo en cabecera: {', '.join(map(str, sin_dato))}")
    return _estado_comparado(list(firmas.values())), resumen + evidencia


def _h6(anios: list[dict], color_2: dict[int, float | None]) -> tuple[str, list[str]]:
    a = next((x for x in anios if x["anio"] == 2026), None)
    if a is None or a["n_filas"] is None:
        return "no_concluyente", ["2026: sin datos leídos para comparar"]
    pct = color_2.get(2026)
    # latin-1 de la hipótesis = bytes que no son UTF-8 válido; un archivo solo ASCII no decide.
    observada = a["codificacion_observada"]
    partes = [a["n_filas"] == H6_FILAS, None if observada == "ascii" else observada == "no-utf-8",
              None if pct is None else round(pct, 1) == H6_PCT_NULOS_COLOR_2]
    evidencia = [f"filas: {a['n_filas']} observadas frente a {H6_FILAS}",
                 f"codificación: bytes {observada} (declarada {a['codificacion']}) frente a {H6_CODIFICACION}",
                 "COLOR_2: sin columna" if pct is None else f"COLOR_2: {pct:.1f} % de nulos frente a {H6_PCT_NULOS_COLOR_2}"]
    return ("refutada" if False in partes else "no_concluyente" if None in partes else "confirmada"), evidencia


def diagnosticar(cfg: dict, familia_id: str = "vehiculos_nuevos") -> dict:
    from ia5.config import ErrorConfig, familia as buscar_familia
    from ia5.descarga import FuenteExcluida, ruta_raw

    f = buscar_familia(cfg, familia_id)
    if f["excluida"]:
        raise FuenteExcluida(f"{familia_id}: fuente excluida ({f.get('motivo_exclusion') or 'sin motivo'}); no se diagnostica")
    sin_anio = [a["archivo_id"] for a in f["archivos"] if a.get("anio") is None]
    if sin_anio:
        raise ErrorConfig(f"{familia_id}: archivos sin anio {sin_anio}; el diagnóstico los ordena por año")
    if "umbral_canton_codigo" not in cfg:
        raise ErrorConfig("umbral_canton_codigo: falta en configs/sources.yaml")
    for clave in ("umbrales_tipo", "max_valores_unicos"):
        if clave not in f and clave not in cfg:
            raise ErrorConfig(f"{clave}: falta en configs/sources.yaml")
    familia = {"umbrales_tipo": cfg.get("umbrales_tipo"), "patrones_nombre_sensible": cfg.get("patrones_nombre_sensible"), **f}
    alias, notas, anios, color_2 = f.get("alias_columnas") or {}, [], [], {}
    for a in sorted(f["archivos"], key=lambda x: x["anio"]):
        ruta = ruta_raw(familia_id, a["archivo_id"])
        if not ruta.exists():
            notas.append(f"{a['anio']}: sin archivo en {ruta.as_posix()}; no aparece en anios")
            continue
        entrada, color_2[a["anio"]] = _diagnosticar_anio(ruta, a, familia, alias, cfg["umbral_canton_codigo"], notas)
        anios.append(entrada)
    con_dato = [a for a in anios if a["cabeceras"] is not None]
    h4 = _agrupar([a for a in con_dato if a["canton_representacion"]], lambda a: a["canton_representacion"])
    resultados = {
        "H1": _h1(anios, alias),
        "H2": _h2(anios),
        "H3": _h3(anios, alias),
        "H4": (_estado_comparado([a["canton_representacion"] for a in con_dato if a["canton_representacion"]]), h4),
        "H5": _h5(anios),
        "H6": _h6(anios, color_2),
    }
    return {"anios": anios,
            "hipotesis": [{"id": i, "enunciado": ENUNCIADOS[i], "estado": e, "evidencia": ev + notas}
                          for i, (e, ev) in resultados.items()]}


def escribir_diagnostico(diag: dict, familia_id: str) -> Path:
    ruta = ruta_diagnostico(familia_id)
    _escribir(ruta, lambda p: p.write_text(json.dumps(diag, sort_keys=True, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8", newline="\n"))
    return ruta
