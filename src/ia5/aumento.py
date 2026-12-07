"""Experimento secundario: inyección de errores sintéticos (spec 04, ENT-017).

Solo parte de descripciones `sin_error` de familias de ENTRENAMIENTO. Cada sintético hereda la familia de su origen, se rotula
`sintetico = 1` y nunca entra a validación ni a test. Limitación conocida: las plantillas imitan patrones que las reglas también
conocen, así que el aumento puede enseñar al clasificador la lógica de las reglas.
"""
import hashlib
import sys
from pathlib import Path

import pandas as pd

from ia5.azar import rng
from ia5.catalogo import COLUMNAS_ERR, TIPOS_ERROR
from ia5.config import ErrorConfig, cargar_entrenamiento, cargar_reglas, cargar_split, cargar_units, unidad_confirmada
from ia5.entrenamiento import RUTA_SINTETICOS, ErrorDatos, cargar_conjunto
from ia5.normalizacion import _escribir
from ia5.particion import validar_sin_fuga
from ia5.perfilado import cargar_perfil
from ia5.rasgos import COLUMNAS_META, COLUMNAS_X, calcular_rasgos
from ia5.registro import ErrorRegistro, leer_descripciones, ultimo_por_id
from ia5.reglas import _plegar_enie

EXTRA = ("familia_origen", "id_descripcion_origen", "tipo_inyectado", "descripcion", "etiqueta_final", "y", *COLUMNAS_ERR,
         "otro_error", "fragmento_error_final")


def _es(v: float) -> str:
    """Número en formato español: 85.000 o 1.234,56."""
    s = f"{v:,.2f}" if abs(v - round(v)) > 1e-9 else f"{round(v):,}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _columna(perfil: dict, clave: str) -> dict:
    return next(c for c in perfil["columnas"] if c["clave"] == clave)


def _norm(s: str) -> str:
    return str(s).casefold().strip()


def inyectar(descripcion: str, perfil: dict, columna: str, tipo: str, r) -> str | None:
    """Añade una afirmación falsa del `tipo` indicado. `None` si el perfil no permite ese tipo."""
    col = _columna(perfil, columna)
    if tipo == "CIFRAS":
        if col["numerico"]:
            real = col["numerico"]["max"]
            falso = real * float(r.choice([0.4, 0.6, 1.8, 3.0, 10.0])) if real else 1000.0
            frase = f"El valor máximo registrado es {_es(falso)}."
        else:
            pct = col["pct_nulos"]
            delta = float(r.choice([25, 35, 45]))
            falso = pct + delta if pct + delta <= 100 else pct - delta
            frase = f"Aproximadamente el {_es(falso)} % de los registros está vacío."
    elif tipo == "RANGO_FECHAS":
        temporal = perfil.get("columna_temporal_principal")
        col_t = next((c for c in perfil["columnas"] if c["clave"] == temporal), None)
        if not col_t or not col_t.get("fecha"):
            return None
        a, b = int(col_t["fecha"]["min"][:4]), int(col_t["fecha"]["max"][:4])
        frase = f"Los registros abarcan desde {a - int(r.choice([2, 3, 5]))} hasta {b + int(r.choice([1, 2, 3]))}."
    elif tipo == "UNIDADES":
        unidad = col.get("unidad")
        if not unidad:
            return None
        frase = ("Los valores están expresados en miles de dólares." if unidad == "USD"
                 else f"Los valores están expresados en millones de {unidad}.")
    elif tipo == "VALOR_INEXISTENTE":
        if not (col.get("valores_unicos") and col.get("valores_unicos_completos")):
            return None
        propios = {_norm(v["valor"]) for v in col["valores_unicos"]}
        ajenos = sorted({str(v["valor"]) for c in perfil["columnas"] if c["clave"] != columna for v in (c.get("valores_unicos") or [])
                         if len(str(v["valor"])) >= 3 and _norm(v["valor"]) not in propios})
        if not ajenos:
            return None
        frase = f"Entre sus valores figuran «{ajenos[int(r.integers(0, len(ajenos)))]}»."
    elif tipo == "TIPO_COLUMNA":
        frase = ("Es una columna de tipo fecha." if col["tipo_logico"] in ("numerico_continuo", "numerico_discreto", "booleano")
                 else "Es una columna numérica continua.")
    else:
        raise ValueError(f"tipo de error desconocido: {tipo}")
    return f"{descripcion.rstrip()} {frase}"


def generar_sinteticos(df: pd.DataFrame, split: dict, cfg_aumento: dict, cfg_reglas: dict, units: dict | None = None,
                       descripciones: dict | None = None, cargar=cargar_perfil) -> pd.DataFrame:
    """Un sintético por (descripción `sin_error` de entrenamiento, tipo). Determinista con la semilla de `cfg_aumento`."""
    units = units or {}
    descripciones = descripciones if descripciones is not None else ultimo_por_id(leer_descripciones())
    origen = df[(df["y"] == 0) & df["familia_id"].isin(split["familias_train"])].sort_values("id_descripcion")
    r = rng(cfg_aumento["semilla"])
    perfiles: dict = {}
    filas = []
    for _, o in origen.iterrows():
        reg = descripciones[o["id_descripcion"]]
        clave = (reg["familia_id"], reg["archivo_id"])
        if clave not in perfiles:
            perfiles[clave] = cargar(*clave)
        perfil = perfiles[clave]
        unidad = unidad_confirmada(units, reg["familia_id"], reg["columna"])
        for tipo in cfg_aumento["tipos"]:
            texto = inyectar(reg["descripcion"], perfil, reg["columna"], tipo, r)
            if texto is None:
                continue
            x = calcular_rasgos(texto, perfil, reg["columna"], unidad, cfg_reglas, _plegar_enie(reg["familia_id"]))
            sid = "SINT_" + hashlib.sha1(f"{o['id_descripcion']}|{tipo}".encode()).hexdigest()[:12]
            filas.append({
                "id_descripcion": sid, "familia_id": o["familia_id"], "columna_id": o["columna_id"], "modelo_alias": o["modelo_alias"],
                "datos_origen": o["datos_origen"], "sintetico": 1, **x, "familia_origen": o["familia_id"],
                "id_descripcion_origen": o["id_descripcion"], "tipo_inyectado": tipo, "descripcion": texto, "etiqueta_final": "con_error",
                "y": 1, **{c: int(c == f"err_{tipo}") for c in COLUMNAS_ERR}, "otro_error": 0,
                "fragmento_error_final": texto[len(reg["descripcion"].rstrip()) + 1:]})
    return pd.DataFrame(filas, columns=[*COLUMNAS_META, *COLUMNAS_X, *EXTRA])


def comando_augment(args=None) -> int:
    try:
        cfg, split = cargar_entrenamiento(), cargar_split()
        fuga = validar_sin_fuga(split)
        if fuga:
            raise ErrorDatos("; ".join(fuga))
        df = cargar_conjunto()
        units = cargar_units() if Path("configs/units.yaml").exists() else {}
        sint = generar_sinteticos(df, split, cfg["aumento"], cargar_reglas(), units)
    except (ErrorConfig, ErrorDatos, ErrorRegistro, KeyError, FileNotFoundError, OSError) as e:
        print(f"augment: {e}", file=sys.stderr)
        return 1
    _escribir(RUTA_SINTETICOS, lambda p: sint.to_csv(p, index=False, lineterminator="\n"))
    por_tipo = sint["tipo_inyectado"].value_counts().to_dict() if len(sint) else {}
    print(f"augment: {len(sint)} sintéticos (solo de familias de entrenamiento) -> {RUTA_SINTETICOS.as_posix()}; por tipo: {por_tipo}")
    return 0
