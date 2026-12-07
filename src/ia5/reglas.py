"""Cinco reglas deterministas contra el perfil de verdad (spec 03). No leen etiquetas ni anotaciones."""
from ia5.afirmaciones import extraer_afirmaciones
from ia5.catalogo import TIPOS_ERROR
from ia5.perfilado import columna_perfil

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


def evaluar_reglas(descripcion: str, perfil: dict, columna: str, unidad: dict | None, cfg_reglas: dict,
                   plegar_enie: bool = False) -> list[dict]:
    afs = extraer_afirmaciones(descripcion, cfg_reglas)
    col = columna_perfil(perfil, columna)
    resultados = {t: _resultado(t, evaluable=False) for t in TIPOS_ERROR}
    resultados["CIFRAS"] = _cifras(afs, perfil, col, cfg_reglas)
    return [resultados[t] for t in TIPOS_ERROR]
