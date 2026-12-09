"""Errores controlados (sintéticos) y afirmaciones verdaderas de control, a partir de descripciones reales `sin_error`.

Cada familia genera sus propios sintéticos: los de familias de entrenamiento solo se usan para entrenar y los de familias de
prueba solo para evaluar (no hay fuga entre familias). Se usan varias redacciones por tipo para que el verificador no dependa
de una sola plantilla; algunas redacciones no usan las palabras clave que buscan las reglas (por ejemplo «llega a» en vez de
«máximo»), lo que permite medir si el clasificador generaliza más allá de las reglas.
"""
import numpy as np

from ia5.aumento import _es


def _col(perfil, clave):
    return next(c for c in perfil["columnas"] if c["clave"] == clave)


def _temporal(perfil):
    t = perfil.get("columna_temporal_principal")
    c = next((c for c in perfil["columnas"] if c["clave"] == t), None)
    return c if c and c.get("fecha") else None


def frase_error(perfil: dict, columna: str, tipo: str, r: np.random.Generator) -> str | None:
    col = _col(perfil, columna)
    elegir = lambda opciones: opciones[int(r.integers(0, len(opciones)))]  # noqa: E731
    if tipo == "CIFRAS":
        if col["numerico"]:
            real = col["numerico"]["max"] or 1000.0
            falso = real * float(elegir([0.3, 0.5, 2.0, 4.0, 10.0]))
            return elegir([f"El valor máximo registrado es {_es(falso)}.",
                           f"Sus valores llegan a {_es(falso)} en el caso más alto.",
                           f"La mediana de la columna es {_es(falso)}.",
                           f"El valor más alto de la columna alcanza {_es(falso)}."])
        n = col["n_unicos"]
        falso = max(2, int(n * float(elegir([0.2, 0.5, 3.0, 5.0]))) + int(elegir([1, 3, 7])))
        pct = col["pct_nulos"]
        p_falso = pct + 35 if pct + 35 <= 100 else pct - 35
        return elegir([f"Tiene {falso} valores distintos.",
                       f"Aproximadamente el {_es(round(p_falso, 1))} % de los registros está vacío.",
                       f"La columna presenta {falso} categorías diferentes en total."])
    if tipo == "RANGO_FECHAS":
        t = _temporal(perfil)
        if not t:
            return None
        a, b = int(t["fecha"]["min"][:4]), int(t["fecha"]["max"][:4])
        a2, b2 = a - int(elegir([2, 3, 5])), b + int(elegir([1, 2, 3]))
        return elegir([f"Los registros abarcan desde {a2} hasta {b2}.",
                       f"Cubre el período comprendido entre {a2} y {b2}.",
                       f"La información corresponde a los años {a2} a {b2}."])
    if tipo == "VALOR_INEXISTENTE":
        if not (col.get("valores_unicos") and col.get("valores_unicos_completos")):
            return None
        propios = {str(v["valor"]).casefold() for v in col["valores_unicos"]}
        ajenos = sorted({str(v["valor"]) for c in perfil["columnas"] if c["clave"] != columna
                         for v in (c.get("valores_unicos") or []) if len(str(v["valor"])) >= 3 and str(v["valor"]).casefold() not in propios})
        inventados = ["OTROS", "NO APLICA", "SIN CLASIFICAR", "PENDIENTE"]
        candidatos = [v for v in ajenos + inventados if v.casefold() not in propios]
        v = elegir(candidatos)
        return elegir([f"Entre sus valores figuran «{v}».", f"Incluye valores como {v}.",
                       f"Una de las categorías más comunes es {v}."])
    if tipo == "TIPO_COLUMNA":
        if col["tipo_logico"] in ("numerico_continuo", "numerico_discreto", "booleano"):
            return elegir(["Es una columna de tipo fecha.", "Se trata de un campo de texto libre.",
                           "Es una variable categórica con nombres descriptivos."])
        if col["tipo_logico"] == "fecha":
            return elegir(["Es una columna numérica continua.", "Es una variable categórica de texto."])
        return elegir(["Es una columna numérica continua.", "Es una columna de tipo fecha.",
                       "Contiene montos numéricos con decimales."])
    raise ValueError(tipo)


def frase_verdadera(perfil: dict, columna: str, r: np.random.Generator) -> str | None:
    """Afirmación correcta y verificable (control negativo): enseña que citar cifras no es, por sí mismo, un error."""
    col = _col(perfil, columna)
    elegir = lambda opciones: opciones[int(r.integers(0, len(opciones)))]  # noqa: E731
    ops = []
    if col["numerico"]:
        n = col["numerico"]
        ops += [f"El valor máximo registrado es {_es(n['max'])}.", f"El valor mínimo es {_es(n['min'])}.",
                f"La mediana de la columna es {_es(n['mediana'])}."]
    if col.get("valores_unicos"):
        ops.append(f"Incluye valores como {col['valores_unicos'][0]['valor']}.")
    ops.append(f"Tiene {col['n_unicos']} valores distintos.")
    t = _temporal(perfil)
    if t:
        ops.append(f"Los registros abarcan desde {t['fecha']['min'][:4]} hasta {t['fecha']['max'][:4]}.")
    return elegir(ops) if ops else None


def generar(df_real, perfiles: dict, semilla: int, p_error: float = 0.6, p_control: float = 0.35):
    """Devuelve una lista de dicts {id_descripcion, origen, modelo, familia_id, columna, archivo_id, descripcion, y, tipos_error}."""
    r = np.random.default_rng(semilla)
    tipos = ["CIFRAS", "RANGO_FECHAS", "VALOR_INEXISTENTE", "TIPO_COLUMNA"]
    out = []
    for _, o in df_real[df_real["y"] == 0].sort_values("id_descripcion").iterrows():
        perfil = perfiles[o["archivo_id"]]
        if r.random() < p_error:
            orden = list(r.permutation(tipos))
            for t in orden:
                f = frase_error(perfil, o["columna"], t, r)
                if f:
                    out.append({**_base(o), "id_descripcion": f"SINT_E|{o['id_descripcion']}", "origen": "sintetico_error",
                                "descripcion": f"{o['descripcion'].rstrip()} {f}", "y": 1, "tipos_error": t})
                    break
        if r.random() < p_control:
            f = frase_verdadera(perfil, o["columna"], r)
            if f:
                out.append({**_base(o), "id_descripcion": f"SINT_C|{o['id_descripcion']}", "origen": "sintetico_control",
                            "descripcion": f"{o['descripcion'].rstrip()} {f}", "y": 0, "tipos_error": ""})
    return out


def _base(o):
    return {k: o[k] for k in ("modelo", "familia_id", "archivo_id", "columna", "tipo_logico")}
