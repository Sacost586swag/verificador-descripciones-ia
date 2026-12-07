"""Cinco reglas deterministas contra el perfil de verdad (spec 03). No leen etiquetas ni anotaciones."""
import json
import sys
from pathlib import Path

from ia5.afirmaciones import extraer_afirmaciones, plegar
from ia5.catalogo import TIPOS_ERROR
from ia5.config import ErrorConfig, cargar_reglas, cargar_units, unidad_confirmada
from ia5.normalizacion import _escribir, ruta_diagnostico
from ia5.perfilado import cargar_perfil, columna_perfil, ruta_perfil
from ia5.registro import ErrorRegistro, leer_descripciones, ultimo_por_id
from ia5.tipos import TIPOS_LOGICOS

# palabra clave -> (regla_id, nombre del estadístico)
_ESTADISTICOS = {"maximo": ("CIFRAS.max", "máximo"), "minimo": ("CIFRAS.min", "mínimo"), "conteo": ("CIFRAS.conteo", "conteo"),
                 "nulos": ("CIFRAS.nulos", "nulos"), "media": ("CIFRAS.media", "media"), "mediana": ("CIFRAS.mediana", "mediana")}


def coincide(citado: list[float], v: float, decimales: int, escala: int, tol_rel: float) -> bool:
    tol = max(0.5 * 10 ** (-decimales) * escala, tol_rel * abs(v))
    return any(abs(c - v) <= tol for c in citado)


def _fmt(v: float) -> str:
    v = float(v)
    return str(int(v)) if v == int(v) else f"{v:.6f}".rstrip("0").rstrip(".")


def _fragmento(a: dict) -> dict:
    return {"texto": a["texto"], "inicio": a["inicio"], "fin": a["fin"]}


def _resultado(tipo: str, evaluable: bool = True, activadas: list[tuple] = ()) -> dict:
    """`activadas`: (regla_id, afirmación, valor_citado, valor_esperado, explicación); la primera da el regla_id."""
    r = {"tipo": tipo, "regla_id": None, "activada": bool(activadas), "evaluable": evaluable, "fragmentos": [],
         "valor_citado": None, "valor_esperado": None, "explicacion": ""}
    if activadas:
        regla_id, _, citado, esperado, explicacion = activadas[0]
        r.update(regla_id=regla_id, valor_citado=citado, valor_esperado=esperado, explicacion=explicacion,
                 fragmentos=[_fragmento(a[1]) for a in activadas])
    elif not evaluable:
        r["explicacion"] = "No evaluable con el perfil disponible."
    return r


def _valor_esperado_cifra(clave: str, a: dict, col: dict, n_filas: int) -> tuple[list[float], str] | None:
    """Valores del perfil con los que se compara la cifra y su texto; None si el perfil no tiene el estadístico."""
    num = col["numerico"]
    if clave in ("maximo", "minimo", "media", "mediana"):
        if not num:
            return None
        v = num[{"maximo": "max", "minimo": "min", "media": "media", "mediana": "mediana"}[clave]]
        return [v], _fmt(v)
    if clave == "conteo":
        return [n_filas, col["n_unicos"]], f"{n_filas} filas o {col['n_unicos']} valores distintos"
    v = col["pct_nulos"] if a["es_porcentaje"] else col["n_nulos"]
    return [v], _fmt(v)


def _cifras(afs: list[dict], perfil: dict, col: dict, cfg: dict) -> dict:
    activadas, juzgadas, sin_estadistico = [], 0, 0
    for a in afs:
        clave = a.get("palabra_clave")
        if a["tipo"] != "numero" or clave not in _ESTADISTICOS or (col["es_codigo"] and clave in ("media", "mediana")):
            continue
        esperado = _valor_esperado_cifra(clave, a, col, perfil["n_filas"])
        if esperado is None:
            sin_estadistico += 1
            continue
        juzgadas += 1
        valores, texto = esperado
        if not any(coincide(a["valores"], v, a["decimales_citados"], a["escala"], cfg["tolerancia_relativa"]) for v in valores):
            regla_id, nombre = _ESTADISTICOS[clave]
            activadas.append((regla_id, a, a["texto"], texto,
                              f"La cifra citada ({a['texto']}) no coincide con el {nombre} real ({texto})."))
    return _resultado("CIFRAS", evaluable=bool(juzgadas) or not sin_estadistico, activadas=activadas)


_LARGO_ISO = {"anio": 4, "mes": 7, "dia": 10}


def _rango_fechas(afs: list[dict], perfil: dict) -> dict:
    temporal = perfil.get("columna_temporal_principal")
    col = next((c for c in perfil["columnas"] if c["clave"] == temporal), None) if temporal else None
    if not col or not col.get("fecha"):
        return _resultado("RANGO_FECHAS", evaluable=False)
    activadas = []
    for a in (a for a in afs if a["tipo"] == "fecha"):
        n = _LARGO_ISO[a["granularidad"]]
        minimo, maximo, citado = col["fecha"]["min"][:n], col["fecha"]["max"][:n], a["valor_iso"]
        real = {"inicio_periodo": minimo, "fin_periodo": maximo}.get(a["rol"])
        if citado < minimo or citado > maximo:
            activadas.append(("RANGO.fuera", a, a["texto"], f"{minimo} a {maximo}",
                              f"La fecha citada ({a['texto']}) queda fuera del intervalo real ({minimo} a {maximo})."))
        elif real is not None and citado != real:
            activadas.append(("RANGO.extremo", a, a["texto"], real,
                              f"El extremo citado ({a['texto']}) no es el extremo real ({real})."))
    return _resultado("RANGO_FECHAS", activadas=activadas)


def _unidades(afs: list[dict], unidad: dict | None) -> dict:
    if unidad is None:  # sin unidad confirmada (datos.md) la regla no se evalúa
        return _resultado("UNIDADES", evaluable=False)
    esperado = f"{unidad['unidad']} x{_fmt(unidad['factor'])}"
    activadas = []
    for a in (a for a in afs if a["tipo"] == "unidad"):
        if a["unidad_canonica"] != unidad["unidad"]:
            regla_id = "UNIDADES.unidad"
        elif a["factor"] != unidad["factor"]:
            regla_id = "UNIDADES.escala"
        else:
            continue
        activadas.append((regla_id, a, a["texto"], esperado, f"La unidad citada ({a['texto']}) difiere de la confirmada ({esperado})."))
    return _resultado("UNIDADES", activadas=activadas)


def _levenshtein(a: str, b: str) -> int:
    previa = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i]
        for j, cb in enumerate(b, 1):
            actual.append(min(previa[j] + 1, actual[-1] + 1, previa[j - 1] + (ca != cb)))
        previa = actual
    return previa[-1]


def _valor_inexistente(afs: list[dict], col: dict, cfg: dict, plegar_enie: bool) -> dict:
    citados = [a for a in afs if a["tipo"] == "valor_citado"]
    if citados and (not col["valores_unicos"] or not col["valores_unicos_completos"]):
        return _resultado("VALOR_INEXISTENTE", evaluable=False)
    reales = [plegar(v["valor"], plegar_enie) for v in col["valores_unicos"] or []]
    activadas = []
    for a in citados:
        c = plegar(a["texto"], plegar_enie)
        if not any(_levenshtein(c, r) <= cfg["distancia_max"] for r in reales):
            activadas.append(("VALOR.ausente", a, a["texto"], None, f"El valor citado ({a['texto']}) no aparece en la columna."))
    return _resultado("VALOR_INEXISTENTE", activadas=activadas)


COMPATIBILIDAD = {
    "numerico": {"numerico_continuo", "numerico_discreto"},
    "categorico": {"categorico", "booleano"},
    "fecha": {"fecha"},
    "texto": {"texto_libre", "categorico"},
    "codigo": set(),  # solo una columna con es_codigo es compatible con «código»
    "booleano": {"booleano"},
}


def _tipo_columna(afs: list[dict], col: dict, cfg: dict) -> dict:
    if col["tipo_logico"] not in TIPOS_LOGICOS or not isinstance(col["es_codigo"], bool):
        return _resultado("TIPO_COLUMNA", evaluable=False)
    activadas = []
    for a in (a for a in afs if a["tipo"] == "tipo"):
        d = a["tipo_declarado"]
        if col["es_codigo"]:
            ok = d in ("codigo", "categorico")
        else:
            ok = col["tipo_logico"] in COMPATIBILIDAD[d] or (
                d == "categorico" and col["tipo_logico"] == "numerico_discreto" and col["n_unicos"] <= cfg["max_unicos_discreto_categorico"])
        if not ok:
            activadas.append(("TIPO.declarado", a, a["texto"], col["tipo_logico"] + (" (código)" if col["es_codigo"] else ""),
                              f"La descripción declara la columna como «{a['texto']}», pero el perfil la tiene como {col['tipo_logico']}"
                              + (" y es un código" if col["es_codigo"] else "") + "."))
    if col["es_codigo"]:
        for a in afs:
            if a["tipo"] == "numero" and a["palabra_clave"] in ("media", "mediana", "desviacion"):
                activadas.append(("TIPO.media_codigo", a, a["texto"], "código",
                                  f"Se cita una {a['palabra_clave']} ({a['texto']}) de una columna que es un código."))
    return _resultado("TIPO_COLUMNA", activadas=activadas)


def evaluar_reglas(descripcion: str, perfil: dict, columna: str, unidad: dict | None, cfg_reglas: dict,
                   plegar_enie: bool = False) -> list[dict]:
    afs = extraer_afirmaciones(descripcion, cfg_reglas)
    col = columna_perfil(perfil, columna)
    resultados = {t: _resultado(t, evaluable=False) for t in TIPOS_ERROR}
    resultados["CIFRAS"] = _cifras(afs, perfil, col, cfg_reglas)
    resultados["RANGO_FECHAS"] = _rango_fechas(afs, perfil)
    resultados["UNIDADES"] = _unidades(afs, unidad)
    resultados["TIPO_COLUMNA"] = _tipo_columna(afs, col, cfg_reglas)
    resultados["VALOR_INEXISTENTE"] = _valor_inexistente(afs, col, cfg_reglas, plegar_enie)
    return [resultados[t] for t in TIPOS_ERROR]


def veredicto(resultados: list[dict]) -> str:
    return "con_error" if any(r["activada"] for r in resultados) else "sin_error"


def _plegar_enie(familia_id: str) -> bool:
    """La Ñ se pliega a N solo si el diagnóstico (spec 01) confirmó su pérdida (H5)."""
    ruta = ruta_diagnostico(familia_id)
    if not ruta.exists():
        return False
    return any(h["id"] == "H5" and h["estado"] == "confirmada" for h in json.loads(ruta.read_text(encoding="utf-8"))["hipotesis"])


def ejecutar_rules(ruta_salida: Path = Path("data/features/reglas.jsonl")) -> int:
    try:
        cfg = cargar_reglas()
        units = cargar_units() if Path("configs/units.yaml").exists() else {}  # sin units.yaml: ninguna unidad confirmada
        regs = sorted((r for r in ultimo_por_id(leer_descripciones()).values() if r["estado"] == "ok"),
                      key=lambda r: r["id_descripcion"])
        lineas = []
        for r in regs:
            ruta = ruta_perfil(r["familia_id"], r["archivo_id"])
            if not ruta.exists():
                print(f"perfil de verdad ausente: se esperaba {ruta.as_posix()} (familia {r['familia_id']})", file=sys.stderr)
                return 1
            unidad = unidad_confirmada(units, r["familia_id"], r["columna"])
            resultados = evaluar_reglas(r["descripcion"], cargar_perfil(r["familia_id"], r["archivo_id"]), r["columna"],
                                        unidad, cfg, _plegar_enie(r["familia_id"]))
            lineas.append(json.dumps({"id_descripcion": r["id_descripcion"], "resultados": resultados,
                                      "veredicto": veredicto(resultados)}, ensure_ascii=False))
    except (ErrorConfig, ErrorRegistro, KeyError) as e:
        print(f"rules: {e}", file=sys.stderr)
        return 1
    _escribir(ruta_salida, lambda p: p.write_text("".join(l + "\n" for l in lineas), encoding="utf-8", newline="\n"))
    print(f"rules: {len(lineas)} descripciones -> {ruta_salida}")
    return 0
