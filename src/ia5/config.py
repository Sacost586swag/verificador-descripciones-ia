import copy
import math
import re
from datetime import date
from pathlib import Path

import yaml

from ia5.normalizacion import clave_canonica
from ia5.tipos import TIPOS_LOGICOS

ESTADOS_UNIDAD = ("confirmada", "no_documentada", "POR VERIFICAR")
FORMATOS_FECHA = ("DD/MM/AAAA", "MM/DD/AAAA", "AAAA-MM-DD")
FAMILIAS_EXCLUIDAS_OBLIGATORIAS = ("catastro_ruc_provincia", "empresas_fantasmas")
_SIN_LICENCIA = ("", "POR VERIFICAR")


class ErrorConfig(Exception):
    """Error de configuración; el mensaje lleva la ruta del archivo o de la clave."""


def cargar_yaml(ruta: Path) -> dict:
    try:
        datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise ErrorConfig(f"{ruta}: no se pudo leer el YAML ({e})") from e
    if not isinstance(datos, dict):
        raise ErrorConfig(f"{ruta}: el nivel superior debe ser un mapa")
    return datos


def _texto(valor) -> bool:
    return isinstance(valor, str) and valor.strip() != ""


def cargar_units(ruta: Path = Path("configs/units.yaml")) -> dict[tuple[str, str], dict]:
    lista = cargar_yaml(ruta).get("unidades")
    if not isinstance(lista, list):
        raise ErrorConfig(f"{ruta}: unidades debe ser una lista")
    units: dict[tuple[str, str], dict] = {}
    for i, u in enumerate(lista):
        p = f"{ruta}: unidades[{i}]"
        if not isinstance(u, dict):
            raise ErrorConfig(f"{p} debe ser un mapa")
        for campo in ("familia_id", "columna"):
            if not _texto(u.get(campo)):
                raise ErrorConfig(f"{p}.{campo} es obligatorio")
        if u.get("estado") not in ESTADOS_UNIDAD:
            raise ErrorConfig(f"{p}.estado debe ser uno de {ESTADOS_UNIDAD}, no {u.get('estado')!r}")
        factor = u.get("factor", 1)
        if isinstance(factor, bool) or not isinstance(factor, (int, float)) or not math.isfinite(factor) or factor <= 0:
            raise ErrorConfig(f"{p}.factor debe ser numérico, finito y mayor que 0")
        fuente = u.get("fuente") or {}
        if not isinstance(fuente, dict):
            raise ErrorConfig(f"{p}.fuente debe ser un mapa")
        if u["estado"] == "confirmada":
            if not _texto(u.get("unidad")):
                raise ErrorConfig(f"{p}.unidad es obligatoria si estado es confirmada")
            for campo in ("archivo", "hoja", "referencia"):
                if not _texto(fuente.get(campo)):
                    raise ErrorConfig(f"{p}.fuente.{campo} es obligatorio si estado es confirmada")
        clave = (u["familia_id"], clave_canonica(u["columna"]))
        if clave in units:
            raise ErrorConfig(f"{p} repite {clave}")
        units[clave] = {**u, "factor": float(factor)}
    return units


def unidad_confirmada(units: dict, familia_id: str, columna: str) -> dict | None:
    u = units.get((familia_id, clave_canonica(columna)))
    if u is None or u["estado"] != "confirmada":
        return None
    return {"unidad": u["unidad"], "factor": u["factor"]}


def _entero(v, minimo=0) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= minimo


def _numero(v, maximo) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= maximo


def _regex(v) -> bool:
    try:
        return _texto(v) and bool(re.compile(v))
    except re.error:
        return False


def _nulo_o(ok):
    return lambda v: v is None or ok(v)


def _lista(ok):
    return lambda v: isinstance(v, list) and all(ok(x) for x in v)


def _mapa(ok):
    return lambda v: isinstance(v, dict) and all(_texto(k) and ok(x) for k, x in v.items())


def _es(tipo):
    return lambda v: isinstance(v, tipo)


# (campo, predicado, descripcion, requisito): "siempre", "activa" (familia no excluida) u "opcional".
_GLOBALES = (
    ("umbral_identificador", lambda v: _numero(v, 1), "un número entre 0 y 1", "siempre"),
    ("umbral_familia", lambda v: _numero(v, 1), "un número entre 0 y 1", "siempre"),
    ("umbral_canton_codigo", lambda v: _numero(v, 1), "un número entre 0 y 1", "opcional"),
    ("patrones_nombre_sensible", _lista(_regex), "una lista de expresiones regulares", "opcional"),
    ("umbrales_tipo", _es(dict), "un mapa", "siempre"),
)
_UMBRALES_TIPO = (
    ("max_unicos_discreto", lambda v: _entero(v, 1), "un entero >= 1", "siempre"),
    ("max_cardinalidad_rel_discreto", lambda v: _numero(v, 1), "un número entre 0 y 1", "siempre"),
    ("max_cardinalidad_rel_codigo", lambda v: _numero(v, 1), "un número entre 0 y 1", "siempre"),
)
_FAMILIA = (
    ("familia_id", lambda v: isinstance(v, str) and re.fullmatch(r"[a-z][a-z0-9_]*", v), "texto snake_case", "siempre"),
    ("nombre", _texto, "un texto", "siempre"),
    ("origen", lambda v: v in ("sri", "sercop"), "'sri' o 'sercop'", "siempre"),
    ("excluida", _es(bool), "true o false", "siempre"),
    ("motivo_exclusion", _nulo_o(_texto), "un texto o null", "opcional"),
    ("licencia", _nulo_o(_es(str)), "un texto (vacío o POR VERIFICAR deja la familia fuera)", "activa"),
    ("licencia_url", _nulo_o(_texto), "un texto o null", "opcional"),
    ("fecha_verificacion", _nulo_o(_es(date)), "una fecha AAAA-MM-DD o null", "opcional"),
    ("url_diccionario", _nulo_o(_texto), "un texto o null", "opcional"),
    ("archivo_principal", _texto, "un archivo_id", "activa"),
    ("archivos", lambda v: isinstance(v, list) and v, "una lista no vacía", "activa"),
    ("columna_temporal_principal", _nulo_o(_texto), "un texto o null", "opcional"),
    ("columnas_excluidas", _lista(_texto), "una lista de textos", "opcional"),
    ("columnas_permitidas", _es(list), "una lista", "opcional"),
    ("columnas_codigo", _lista(_texto), "una lista de textos", "opcional"),
    ("tipos_forzados", _es(dict), "un mapa", "opcional"),
    ("alias_columnas", _mapa(_texto), "un mapa de texto a texto", "opcional"),
    ("max_valores_unicos", lambda v: _entero(v, 1), "un entero >= 1", "activa"),
)
_ARCHIVO = (
    ("archivo_id", lambda v: isinstance(v, str) and re.fullmatch(r"[a-z0-9_]+", v), "texto en minúsculas, dígitos y _", "siempre"),
    ("url", _nulo_o(_texto), "un texto o null", "opcional"),
    ("descarga", lambda v: v in ("auto", "manual"), "'auto' o 'manual'", "siempre"),
    ("codificacion", _texto, "un texto", "siempre"),
    ("separador", lambda v: isinstance(v, str) and v != "", "un texto no vacío", "siempre"),
    ("formato_fecha", _es(dict), "un mapa columna a formato", "opcional"),
    ("columnas_decimales", _es(dict), "un mapa columna a {decimal, miles}", "opcional"),
    ("tolerancia_fallos_fecha", _entero, "un entero >= 0", "opcional"),
    ("tolerancia_fallos_decimal", lambda v: _numero(v, 100), "un número de 0 a 100", "opcional"),
    ("sha256_esperado", _nulo_o(_texto), "un texto o null", "opcional"),
    ("anio", _nulo_o(_entero), "un entero o null", "opcional"),
)


def _revisar(errores, ruta, d, campos, excluida=False):
    for campo, ok, esperado, requisito in campos:
        if campo in d:
            if not ok(d[campo]):
                errores.append(f"{ruta}.{campo}: debe ser {esperado}, no {d[campo]!r}")
        elif requisito == "siempre" or (requisito == "activa" and not excluida):
            errores.append(f"{ruta}.{campo}: es obligatorio")


def _revisar_archivo(errores, ruta, a):
    if not isinstance(a, dict):
        return errores.append(f"{ruta}: debe ser un mapa")
    _revisar(errores, ruta, a, _ARCHIVO)
    if a.get("descarga") == "auto" and not _texto(a.get("url")):
        errores.append(f"{ruta}.url: es obligatoria si descarga es auto")
    if isinstance(a.get("formato_fecha"), dict):
        for col, fmt in a["formato_fecha"].items():
            if fmt not in FORMATOS_FECHA:
                errores.append(f"{ruta}.formato_fecha.{col}: debe ser uno de {FORMATOS_FECHA}, no {fmt!r}")
    if isinstance(a.get("columnas_decimales"), dict):
        for col, d in a["columnas_decimales"].items():
            if not (isinstance(d, dict) and _texto(d.get("decimal")) and _nulo_o(_texto)(d.get("miles"))):
                errores.append(f"{ruta}.columnas_decimales.{col}: debe ser {{decimal: texto, miles: texto o null}}")


def validar_sources(cfg: dict) -> list[str]:
    errores: list[str] = []
    _revisar(errores, "sources", cfg, _GLOBALES)
    if isinstance(cfg.get("umbrales_tipo"), dict):
        _revisar(errores, "umbrales_tipo", cfg["umbrales_tipo"], _UMBRALES_TIPO)
    familias = cfg.get("familias")
    if not isinstance(familias, list) or not familias:
        return errores + ["familias: debe ser una lista no vacía"]
    vistos: dict[str, int] = {}
    for i, f in enumerate(familias):
        p = f"familias[{i}]"
        if not isinstance(f, dict):
            errores.append(f"{p}: debe ser un mapa")
            continue
        excluida = f.get("excluida") is True
        _revisar(errores, p, f, _FAMILIA, excluida)
        if "licencia" in f and f["licencia"] is None and not excluida:  # solo las excluidas pueden no tener licencia
            errores.append(f"{p}.licencia: no puede ser null en una familia no excluida")
        fid = f.get("familia_id")
        if isinstance(fid, str):
            if fid in vistos:
                errores.append(f"{p}.familia_id: {fid!r} repetido (ya en familias[{vistos[fid]}])")
            vistos.setdefault(fid, i)
        ids = []
        for j, a in enumerate(f.get("archivos") if isinstance(f.get("archivos"), list) else []):
            _revisar_archivo(errores, f"{p}.archivos[{j}]", a)
            if isinstance(a, dict) and isinstance(a.get("archivo_id"), str):
                if a["archivo_id"] in ids:
                    errores.append(f"{p}.archivos[{j}].archivo_id: {a['archivo_id']!r} repetido")
                ids.append(a["archivo_id"])
        if isinstance(f.get("archivos"), list) and _texto(f.get("archivo_principal")) and f["archivo_principal"] not in ids:
            errores.append(f"{p}.archivo_principal: {f['archivo_principal']!r} no está en archivos")
        for j, c in enumerate(f.get("columnas_permitidas") if isinstance(f.get("columnas_permitidas"), list) else []):
            for campo in ("columna", "motivo"):
                if not (isinstance(c, dict) and _texto(c.get(campo))):
                    errores.append(f"{p}.columnas_permitidas[{j}].{campo}: es obligatorio")
        if isinstance(f.get("tipos_forzados"), dict):
            for col, tipo in f["tipos_forzados"].items():
                if tipo not in TIPOS_LOGICOS:
                    errores.append(f"{p}.tipos_forzados.{col}: debe ser uno de {TIPOS_LOGICOS}, no {tipo!r}")
    for fid in FAMILIAS_EXCLUIDAS_OBLIGATORIAS:
        if fid not in vistos:
            errores.append(f"familias: falta la familia excluida obligatoria {fid!r}")
        elif familias[vistos[fid]].get("excluida") is not True:
            errores.append(f"familias[{vistos[fid]}].excluida: {fid!r} debe ser true")
    return errores


def cargar_sources(ruta: Path = Path("configs/sources.yaml")) -> dict:
    cfg = cargar_yaml(ruta)
    errores = validar_sources(cfg)
    if errores:
        raise ErrorConfig("\n".join(f"{ruta}: {e}" for e in errores))
    for f in cfg["familias"]:
        for clave in ("umbrales_tipo", "umbral_identificador"):
            f.setdefault(clave, copy.deepcopy(cfg[clave]))
    return cfg


def familias_admitidas(cfg: dict) -> list[dict]:
    return [f for f in cfg["familias"]
            if not f["excluida"] and f["licencia"].strip() not in _SIN_LICENCIA]


def familia(cfg: dict, familia_id: str) -> dict:
    for f in cfg["familias"]:
        if f["familia_id"] == familia_id:
            return f
    raise ErrorConfig(f"familia_id desconocida: {familia_id!r}")


CONDICIONES = ("con_perfil", "sin_perfil")
CLIENTES = ("claude_code", "openai_compatible")
_NOMBRE_ENV = re.compile(r"[A-Z][A-Z0-9_]*")
_MODELS = (
    ("condicion_generacion", lambda v: v in CONDICIONES, f"uno de {CONDICIONES}"),
    ("congelado", _es(bool), "true o false"),
    ("semilla_muestra", _entero, "un entero >= 0"),
    ("description_words", lambda v: _entero(v, 1), "un entero >= 1"),
    ("temperatura", lambda v: _numero(v, 2), "un número entre 0 y 2"),
    ("reintentos", _entero, "un entero >= 0"),
    ("max_llamadas", _entero, "un entero >= 0"),
    ("espera_base_s", lambda v: _numero(v, 3600), "un número >= 0"),
    ("tiempo_limite_s", lambda v: _numero(v, 3600) and v > 0, "un número > 0"),
    ("umbral_idioma", lambda v: _numero(v, 1), "un número entre 0 y 1"),
)
_MODELO = (
    ("alias", _texto, "un texto"),
    ("cliente", lambda v: v in CLIENTES, f"uno de {CLIENTES}"),
    ("model_id", _nulo_o(_es(str)), "un texto o null (POR DECIDIR)"),
    ("base_url_env", _nulo_o(lambda v: isinstance(v, str) and _NOMBRE_ENV.fullmatch(v)), "un nombre de variable de entorno o null"),
    ("api_key_env", _nulo_o(lambda v: isinstance(v, str) and _NOMBRE_ENV.fullmatch(v)), "un nombre de variable de entorno o null"),
    ("version", _nulo_o(_texto), "un texto o null"),
    ("temperatura_aplica", _es(bool), "true o false"),
    ("model_id_por_verificar", lambda v: isinstance(v, bool), "true o false"),
)


def validar_models(cfg: dict) -> list[str]:
    errores: list[str] = []
    for campo, ok, esperado in _MODELS:
        if campo not in cfg:
            errores.append(f"{campo}: es obligatorio")
        elif not ok(cfg[campo]):
            errores.append(f"{campo}: debe ser {esperado}, no {cfg[campo]!r}")
    modelos = cfg.get("modelos")
    if not isinstance(modelos, list) or not modelos:
        return errores + ["modelos: debe ser una lista no vacía"]
    vistos: set = set()
    for i, m in enumerate(modelos):
        p = f"modelos[{i}]"
        if not isinstance(m, dict):
            errores.append(f"{p}: debe ser un mapa")
            continue
        for campo, ok, esperado in _MODELO:
            if campo not in m:
                if campo != "model_id_por_verificar":  # opcional
                    errores.append(f"{p}.{campo}: es obligatorio")
            elif not ok(m[campo]):
                errores.append(f"{p}.{campo}: debe ser {esperado}, no {m[campo]!r}")
        if m.get("alias") in vistos:
            errores.append(f"{p}.alias: {m['alias']!r} repetido")
        vistos.add(m.get("alias"))
        if m.get("cliente") == "claude_code":
            if m.get("temperatura_aplica") is True:
                errores.append(f"{p}.temperatura_aplica: claude_code ignora la temperatura; debe ser false")
            for campo in ("base_url_env", "api_key_env"):
                if m.get(campo) is not None:
                    errores.append(f"{p}.{campo}: claude_code usa su propia sesión; debe ser null")
        elif m.get("cliente") == "openai_compatible":
            for campo in ("base_url_env", "api_key_env"):
                if m.get(campo) is None:
                    errores.append(f"{p}.{campo}: es obligatorio con openai_compatible")
    return errores


def cargar_models(ruta: Path = Path("configs/models.yaml")) -> dict:
    cfg = cargar_yaml(ruta)
    errores = validar_models(cfg)
    if errores:
        raise ErrorConfig("\n".join(f"{ruta}: {e}" for e in errores))
    return cfg


_PALABRAS_CLAVE = ("maximo", "minimo", "conteo", "nulos", "media", "mediana", "desviacion")
_PALABRAS_TIPO = ("numerico", "categorico", "fecha", "codigo", "texto", "booleano")
_LISTA_TEXTOS = lambda v: isinstance(v, list) and bool(v) and all(_texto(x) for x in v)  # noqa: E731
_MAPA_LISTAS = lambda claves: lambda v: (  # noqa: E731
    isinstance(v, dict) and set(claves) <= set(v) and all(_LISTA_TEXTOS(v[k]) for k in claves))
_UNIDADES = lambda v: isinstance(v, dict) and bool(v) and all(  # noqa: E731
    _texto(k) and isinstance(u, dict) and _texto(u.get("unidad")) and _numero(u.get("factor"), math.inf) and u["factor"] > 0
    for k, u in v.items())
_REGLAS = (
    ("ventana_contexto", lambda v: _entero(v, 1), "un entero >= 1"),
    ("palabras_clave", _MAPA_LISTAS(_PALABRAS_CLAVE), f"un mapa de listas de textos con {_PALABRAS_CLAVE}"),
    ("tolerancia_relativa", lambda v: _numero(v, math.inf), "un número >= 0"),
    ("distancia_max", _entero, "un entero >= 0"),
    ("min_cifras_significativas", lambda v: _entero(v, 1), "un entero >= 1"),
    ("max_unicos_discreto_categorico", lambda v: _entero(v, 1), "un entero >= 1"),
    ("unidades_canonicas", _UNIDADES, "un mapa variante a {unidad, factor > 0}"),
    ("palabras_tipo", _MAPA_LISTAS(_PALABRAS_TIPO), f"un mapa de listas de textos con {_PALABRAS_TIPO}"),
    ("claves_enumeracion", _LISTA_TEXTOS, "una lista de textos"),
    ("rejilla_tolerancia_relativa", lambda v: isinstance(v, list) and bool(v) and all(_numero(x, math.inf) for x in v),
     "una lista de números >= 0"),
    ("calibrado", _nulo_o(_es(dict)), "un mapa o null"),
)


def cargar_reglas(ruta: Path = Path("configs/reglas.yaml")) -> dict:
    cfg = cargar_yaml(ruta)
    errores = [f"{ruta}: {campo}: es obligatorio" if campo not in cfg
               else f"{ruta}: {campo}: debe ser {esperado}, no {cfg[campo]!r}"
               for campo, ok, esperado in _REGLAS if campo not in cfg or not ok(cfg[campo])]
    if errores:
        raise ErrorConfig("\n".join(errores))
    return cfg


# --- spec 04: entrenamiento y partición ---------------------------------------------------------------------
_TIPOS_ERROR = ("RANGO_FECHAS", "UNIDADES", "VALOR_INEXISTENTE", "TIPO_COLUMNA", "CIFRAS")
CLAVES_ARBOL = ("criterion", "max_depth", "min_samples_leaf", "min_samples_split", "class_weight", "ccp_alpha")
CLAVES_BOSQUE = ("n_estimators", "max_depth", "min_samples_leaf", "max_features", "class_weight")
ESTADOS_REVISION = ("POR REVISAR", "revisado")
_PARTICION = (
    ("n_familias_test", lambda v: _entero(v, 1), "un entero >= 1"),
    ("proporcion_objetivo", lambda v: _numero(v, 1) and v > 0, "un número en (0, 1]"),
    ("tolerancia", lambda v: _numero(v, 1), "un número entre 0 y 1"),
    ("min_por_clase", lambda v: _entero(v, 1), "un entero >= 1"),
    ("n_splits", lambda v: _entero(v, 2), "un entero >= 2"),
    ("familias_no_test", _lista(_texto), "una lista de textos"),
)


def _errores_rejilla(errores: list[str], ruta: str, d, claves: tuple[str, ...]) -> None:
    if not isinstance(d, dict):
        errores.append(f"{ruta}: debe ser un mapa de listas")
        return
    for k in d:
        if k not in claves:
            errores.append(f"{ruta}.{k}: clave desconocida (válidas: {', '.join(claves)})")
    for k in claves:
        if k not in d:
            errores.append(f"{ruta}.{k}: es obligatorio")
        elif not isinstance(d[k], list) or not d[k]:
            errores.append(f"{ruta}.{k}: debe ser una lista no vacía")


def validar_entrenamiento(cfg: dict) -> list[str]:
    errores: list[str] = []

    def semilla(ruta, d):
        if not isinstance(d, dict) or d.get("semilla") != 42 or isinstance(d.get("semilla"), bool):
            errores.append(f"{ruta}: debe ser 42 (semilla fija del proyecto), no {d.get('semilla') if isinstance(d, dict) else d!r}")

    if cfg.get("semilla") != 42 or isinstance(cfg.get("semilla"), bool):
        errores.append(f"semilla: debe ser 42 (semilla fija del proyecto), no {cfg.get('semilla')!r}")
    sc = cfg.get("scoring")
    if not (isinstance(sc, dict) and sc.get("metrica") == "f1" and sc.get("pos_label") == "con_error"):
        errores.append("scoring: debe ser {metrica: f1, pos_label: con_error}")
    part = cfg.get("particion")
    if not isinstance(part, dict):
        errores.append("particion: es obligatorio y debe ser un mapa")
    else:
        for campo, ok, esperado in _PARTICION:
            if campo not in part:
                errores.append(f"particion.{campo}: es obligatorio")
            elif not ok(part[campo]):
                errores.append(f"particion.{campo}: debe ser {esperado}, no {part[campo]!r}")
    _errores_rejilla(errores, "arbol_decision", cfg.get("arbol_decision"), CLAVES_ARBOL)
    _errores_rejilla(errores, "random_forest", cfg.get("random_forest"), CLAVES_BOSQUE)
    boot = cfg.get("bootstrap")
    if not isinstance(boot, dict):
        errores.append("bootstrap: es obligatorio y debe ser un mapa")
    else:
        if not _entero(boot.get("B"), 1):
            errores.append(f"bootstrap.B: debe ser un entero >= 1, no {boot.get('B')!r}")
        nivel = boot.get("nivel")
        if not (_numero(nivel, 1) and 0 < nivel < 1):
            errores.append(f"bootstrap.nivel: debe estar en (0, 1), no {nivel!r}")
        semilla("bootstrap.semilla", boot)
    perm = cfg.get("permutacion")
    if not isinstance(perm, dict):
        errores.append("permutacion: es obligatorio y debe ser un mapa")
    else:
        if not _entero(perm.get("n_repeats"), 1):
            errores.append(f"permutacion.n_repeats: debe ser un entero >= 1, no {perm.get('n_repeats')!r}")
        semilla("permutacion.semilla", perm)
    aum = cfg.get("aumento")
    if not isinstance(aum, dict):
        errores.append("aumento: es obligatorio y debe ser un mapa")
    else:
        props = aum.get("proporciones")
        if not (isinstance(props, list) and props and all(_numero(p, math.inf) and p > 0 for p in props)):
            errores.append(f"aumento.proporciones: debe ser una lista de números > 0, no {props!r}")
        tipos = aum.get("tipos")
        if not (isinstance(tipos, list) and tipos and all(t in _TIPOS_ERROR for t in tipos)):
            errores.append(f"aumento.tipos: debe ser una lista con valores de {_TIPOS_ERROR}, no {tipos!r}")
        semilla("aumento.semilla", aum)
    rev = cfg.get("revision")
    if not (isinstance(rev, dict) and rev.get("estado") in ESTADOS_REVISION):
        errores.append(f"revision.estado: debe ser uno de {ESTADOS_REVISION}")
    elif rev["estado"] == "revisado" and not (_texto(rev.get("revisado_por")) and rev.get("fecha")):
        errores.append("revision: con estado 'revisado' deben constar revisado_por y fecha")
    return errores


def cargar_entrenamiento(ruta: Path = Path("configs/entrenamiento.yaml")) -> dict:
    cfg = cargar_yaml(ruta)
    errores = validar_entrenamiento(cfg)
    if errores:
        raise ErrorConfig("\n".join(f"{ruta}: {e}" for e in errores))
    return cfg


def validar_split(split: dict) -> list[str]:
    errores: list[str] = []
    if split.get("semilla") != 42:
        errores.append(f"semilla: debe ser 42, no {split.get('semilla')!r}")
    if not isinstance(split.get("congelado"), bool):
        errores.append("congelado: debe ser true o false")
    for campo in ("familias_test", "familias_train"):
        if not (isinstance(split.get(campo), list) and split[campo] and all(_texto(f) for f in split[campo])):
            errores.append(f"{campo}: debe ser una lista no vacía de textos")
    if not _texto(split.get("hash_descripciones")):
        errores.append("hash_descripciones: es obligatorio")
    plieg = split.get("pliegues")
    if not (isinstance(plieg, list) and plieg and all(
            isinstance(p, dict) and _lista(_texto)(p.get("familias_validacion")) and p.get("familias_validacion") for p in plieg)):
        errores.append("pliegues: debe ser una lista de {pliegue, familias_validacion}")
    if not isinstance(split.get("criterios"), dict):
        errores.append("criterios: debe ser un mapa")
    if not isinstance(split.get("historial", []), list):
        errores.append("historial: debe ser una lista")
    return errores


def cargar_split(ruta: Path = Path("configs/split.yaml")) -> dict:
    split = cargar_yaml(ruta)
    errores = validar_split(split)
    if errores:
        raise ErrorConfig("\n".join(f"{ruta}: {e}" for e in errores))
    return split
