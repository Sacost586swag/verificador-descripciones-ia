"""Extracción de afirmaciones verificables de una descripción en español, con posiciones exactas (spec 03)."""
import re
import unicodedata
from datetime import date

_ESPACIO = "[ \u00a0\u202f]"  # espacio normal, no separable y fino: los LLM usan los tres como separador de miles
_NUMERO = re.compile(
    rf"(?<![\w.,])(?:"
    rf"(?P<esp>\d{{1,3}}(?:{_ESPACIO}\d{{3}})+(?:,\d+)?)"
    rf"|(?P<pto>\d{{1,3}}(?:\.\d{{3}})+(?:,\d+)?)"
    rf"|(?P<com>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?)"
    rf"|(?P<sim>\d+(?:[.,]\d+)?)"
    rf")(?!\d)"
    rf"(?P<sufijo>[ \t\u00a0\u202f]*%|{_ESPACIO}+(?:millones|millón|mil)\b)?", re.IGNORECASE)
_MESES = {m: n for n, m in enumerate(
    ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
     "diciembre"), start=1)} | {"setiembre": 9}
_FECHA = re.compile(
    rf"(?<![\w.,/])(?:"
    rf"(?P<iso>(?P<ia>\d{{4}})-(?P<im>\d{{2}})-(?P<id>\d{{2}}))"
    rf"|(?P<dmy>(?P<dd>\d{{1,2}})/(?P<dm>\d{{1,2}})/(?P<da>\d{{4}}))"
    rf"|(?:(?P<md>\d{{1,2}})\s+de\s+)?(?P<mes>{'|'.join(_MESES)})\s+(?:(?:de|del)\s+)?(?P<ma>(?:19|20)\d{{2}})"
    rf"|(?P<anio>(?:19|20)\d{{2}})"
    rf")(?!\w|[.,/]\d|-\d{{2}}\b)", re.IGNORECASE)
_PREFIJO = re.compile(r"(?:^|\s)(de|del|desde|entre|hasta)(?:\s+(?:el|la|los|las))?$")
_ENLACE = re.compile(r"^(a|al|hasta|y|[-–—])(?:\s+(?:el|la|los|las))?$")
_COMILLAS = re.compile(r"«([^»\n]+)»|“([^”\n]+)”|\"([^\"\n]+)\"|(?<!\w)'([^'\n]+)'(?!\w)")
_SEPARADOR = re.compile(r"\s*,\s*|\s+(?:y|e|o)\s+|\s*:\s*")
_ESCALAS = {"mil": 1000, "millon": 1000000, "millones": 1000000}


def plegar(texto: str, plegar_enie: bool = False) -> str:
    """Minúsculas, sin tildes, espacios colapsados; la ñ se conserva salvo con `plegar_enie`."""
    s = texto.lower().replace("ñ", "n" if plegar_enie else "\0")
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return " ".join(s.replace("\0", "ñ").split())


def _interpretar(m: re.Match) -> tuple[list[float], int]:
    """(interpretaciones sin escala, decimales de la primera)."""
    g = m.group("esp") or m.group("pto") or m.group("com") or m.group("sim")
    if m.group("esp"):
        ent, _, dec = re.sub(rf"{_ESPACIO}", "", g).partition(",")
        return [float(f"{ent}.{dec}" if dec else ent)], len(dec)
    if m.group("pto"):
        cuerpo, _, dec = g.partition(",")
        if dec:
            return [float(cuerpo.replace(".", "") + "." + dec)], len(dec)
        if cuerpo.count(".") > 1:
            return [float(cuerpo.replace(".", ""))], 0
        return ([float(cuerpo.replace(".", "")), float(cuerpo)] if cuerpo[0] != "0" else [float(cuerpo)]), 0
    if m.group("com"):
        cuerpo, _, dec = g.partition(".")
        if dec:
            return [float(cuerpo.replace(",", "") + "." + dec)], len(dec)
        if cuerpo.count(",") > 1:
            return [float(cuerpo.replace(",", ""))], 0
        return ([float(cuerpo.replace(",", ".")), float(cuerpo.replace(",", ""))] if cuerpo[0] != "0"
                else [float(cuerpo.replace(",", "."))]), 3
    sep = re.search(r"[.,]", g)
    return [float(g.replace(",", "."))], len(g) - sep.end() if sep else 0


def _tokens(texto: str) -> list[tuple[str, int, int, int]]:
    """(palabra plegada, inicio, fin, oración) por token separado por espacios; `.`, `;`, `:` cierran oración."""
    salida, oracion = [], 0
    for m in re.finditer(r"\S+", texto):
        salida.append((re.sub(r"^\W+|\W+$", "", plegar(m.group())), m.start(), m.end(), oracion))
        if m.group()[-1] in ".;:!?":
            oracion += 1
    return salida


def _palabra_clave(tokens, i0: int, i1: int, cfg: dict) -> str | None:
    """Clave de `palabras_clave` más cercana a los tokens i0..i1 dentro de la ventana y de la oración; empate: la anterior."""
    mejor = None  # (distancia, 0 anterior / 1 posterior, clave)
    for clave, palabras in cfg["palabras_clave"].items():
        for palabra in palabras:
            ws = plegar(palabra).split()
            for j in range(len(tokens) - len(ws) + 1):
                if [t[0] for t in tokens[j:j + len(ws)]] != ws or tokens[j][3] != tokens[i0][3] or tokens[j + len(ws) - 1][3] != tokens[i0][3]:
                    continue
                antes, despues = i0 - (j + len(ws) - 1), j - i1
                for dist, lado in ((antes, 0), (despues, 1)):
                    if 1 <= dist <= cfg["ventana_contexto"] and (mejor is None or (dist, lado) < mejor[:2]):
                        mejor = (dist, lado, clave)
    return mejor[2] if mejor else None


def _numeros(texto: str, cfg: dict, ocupado: list[tuple[int, int]]) -> list[dict]:
    tokens = _tokens(texto)
    salida = []
    for m in _NUMERO.finditer(texto):
        if any(m.start() < f and i < m.end() for i, f in ocupado):
            continue
        valores, decimales = _interpretar(m)
        sufijo = (m.group("sufijo") or "").strip()
        escala = _ESCALAS.get(plegar(sufijo), 1)
        inicio, fin = m.start(), m.end()
        i0 = next(k for k, t in enumerate(tokens) if t[2] > inicio)
        i1 = next(k for k, t in enumerate(tokens) if t[2] >= fin)
        salida.append({
            "tipo": "numero", "texto": texto[inicio:fin], "inicio": inicio, "fin": fin,
            "valores": [v * escala for v in valores], "decimales_citados": decimales, "escala": escala,
            "es_porcentaje": sufijo == "%", "palabra_clave": _palabra_clave(tokens, i0, i1, cfg)})
    return salida


def _fechas(texto: str) -> list[dict]:
    salida = []
    for m in _FECHA.finditer(texto):
        try:
            if m.group("iso"):
                y, mes, d = int(m.group("ia")), int(m.group("im")), int(m.group("id"))
            elif m.group("dmy"):
                y, mes, d = int(m.group("da")), int(m.group("dm")), int(m.group("dd"))
            elif m.group("mes"):
                y, mes, d = int(m.group("ma")), _MESES[plegar(m.group("mes"))], int(m.group("md") or 0)
            else:
                y, mes, d = int(m.group("anio")), 0, 0
            if not 1900 <= y <= 2100:
                continue
            if mes:
                date(y, mes, d or 1)
        except ValueError:
            continue
        gran, iso = ("dia", f"{y}-{mes:02d}-{d:02d}") if d else ("mes", f"{y}-{mes:02d}") if mes else ("anio", f"{y}")
        salida.append({"tipo": "fecha", "texto": m.group(), "inicio": m.start(), "fin": m.end(),
                       "valor_iso": iso, "granularidad": gran, "rol": "suelta"})
    saltar = False
    for i, f in enumerate(salida):
        if saltar:
            saltar = False
            continue
        previo = _PREFIJO.search(plegar(texto[:f["inicio"]]))
        previo = previo.group(1) if previo else None
        sig = salida[i + 1] if i + 1 < len(salida) else None
        enlace = _ENLACE.match(plegar(texto[f["fin"]:sig["inicio"]])) if sig else None
        if enlace and (enlace.group(1) in "-–—" or previo in ("de", "del", "desde", "entre") and (enlace.group(1) != "y" or previo == "entre")):
            f["rol"], sig["rol"], saltar = "inicio_periodo", "fin_periodo", True
        elif previo == "desde":
            f["rol"] = "inicio_periodo"
        elif previo == "hasta":
            f["rol"] = "fin_periodo"
    return salida


def _pliegue(texto: str) -> str:
    """Minúsculas y sin tildes carácter a carácter: conserva la longitud para buscar con posiciones."""
    return "".join(unicodedata.normalize("NFD", c.lower())[0] for c in texto)


def _alternancia(frases) -> str:
    """Patrón de palabras o frases completas, la más larga primero."""
    return r"(?<!\w)(?:" + "|".join(re.escape(f).replace(r"\ ", r"\s+") for f in sorted(frases, key=len, reverse=True)) + r")(?!\w)"


def _frases(texto: str, frases: dict[str, object]) -> list[tuple[int, int, object]]:
    por_clave = {plegar(f): v for f, v in frases.items()}
    return [(m.start(), m.end(), por_clave[plegar(m.group())]) for m in re.finditer(_alternancia(por_clave), _pliegue(texto))]


def _valores(texto: str, cfg: dict) -> list[dict]:
    spans = {(m.start(g), m.end(g)) for m in _COMILLAS.finditer(texto) for g in range(1, 5) if m.group(g)}
    for m in re.finditer(_alternancia(cfg["claves_enumeracion"]), texto, re.IGNORECASE):
        fin = re.search(r"[.;!?](?=\s|$)|\n", texto[m.end():])
        seg = texto[m.end():m.end() + fin.start() if fin else len(texto)]
        previo = 0
        for corte in [*_SEPARADOR.finditer(seg), None]:
            a, b = previo, corte.start() if corte else len(seg)
            previo = corte.end() if corte else 0
            while a < b and seg[a] in " \t«»“”\"'":
                a += 1
            while b > a and seg[b - 1] in " \t«»“”\"'":
                b -= 1
            if a < b and (seg[a].isupper() or seg[a].isdigit()):
                spans.add((m.end() + a, m.end() + b))
    return [{"tipo": "valor_citado", "texto": texto[i:f], "inicio": i, "fin": f, "forma_normalizada": plegar(texto[i:f])}
            for i, f in sorted(spans)]


def _unidades_y_tipos(texto: str, cfg: dict) -> list[dict]:
    unidades = [{"tipo": "unidad", "texto": texto[i:f], "inicio": i, "fin": f, "unidad_canonica": u["unidad"], "factor": u["factor"]}
                for i, f, u in _frases(texto, cfg["unidades_canonicas"])]
    palabras = {p: clave for clave, ps in cfg["palabras_tipo"].items() for p in ps}
    tipos = [{"tipo": "tipo", "texto": texto[i:f], "inicio": i, "fin": f, "tipo_declarado": clave}
             for i, f, clave in _frases(texto, palabras)]
    return unidades + tipos


def extraer_afirmaciones(texto: str, cfg_reglas: dict) -> list[dict]:
    fechas = _fechas(texto)
    afirmaciones = (fechas + _numeros(texto, cfg_reglas, [(f["inicio"], f["fin"]) for f in fechas])
                    + _valores(texto, cfg_reglas) + _unidades_y_tipos(texto, cfg_reglas))
    return sorted(afirmaciones, key=lambda a: (a["inicio"], a["fin"]))
