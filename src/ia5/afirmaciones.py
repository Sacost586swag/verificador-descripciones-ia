"""Extracción de afirmaciones verificables de una descripción en español, con posiciones exactas (spec 03)."""
import re
import unicodedata

_ESPACIO = "[ \u00a0\u202f]"  # espacio normal, no separable y fino: los LLM usan los tres como separador de miles
_NUMERO = re.compile(
    rf"(?<![\w.,])(?:"
    rf"(?P<esp>\d{{1,3}}(?:{_ESPACIO}\d{{3}})+(?:,\d+)?)"
    rf"|(?P<pto>\d{{1,3}}(?:\.\d{{3}})+(?:,\d+)?)"
    rf"|(?P<com>\d{{1,3}}(?:,\d{{3}})+(?:\.\d+)?)"
    rf"|(?P<sim>\d+(?:[.,]\d+)?)"
    rf")(?!\d)"
    rf"(?P<sufijo>[ \t\u00a0\u202f]*%|{_ESPACIO}+(?:millones|millón|mil)\b)?", re.IGNORECASE)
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


def extraer_afirmaciones(texto: str, cfg_reglas: dict) -> list[dict]:
    afirmaciones = _numeros(texto, cfg_reglas, [])
    return sorted(afirmaciones, key=lambda a: (a["inicio"], a["fin"]))
