import pandas as pd

from ia5.normalizacion import clave_canonica

TIPOS_LOGICOS = ("numerico_continuo", "numerico_discreto", "categorico", "fecha", "texto_libre", "booleano")
_TOKENS_CODIGO = {"cod", "codigo", "canton", "id"}


def asignar_tipo(serie: pd.Series, clave: str, familia: dict, max_valores_unicos: int) -> tuple[str, str, bool]:
    """Devuelve (tipo_logico, tipo_origen, es_codigo). Configuración primero (DAT-016), heurística después."""
    # claves declaradas por una persona: se canonizan para que «Cantón» valga como CANTON
    forzados = {clave_canonica(k): v for k, v in familia.get("tipos_forzados", {}).items()}
    if clave in forzados:
        return forzados[clave], "config", False
    if clave in {clave_canonica(c) for c in familia.get("columnas_codigo", [])}:
        return "categorico", "config", True
    umbrales = familia["umbrales_tipo"]
    s = serie.dropna().astype(str).str.strip()
    s = s[s != ""]
    if s.empty:
        return "texto_libre", "heuristica", False
    n_unicos = s.nunique()
    relativa = n_unicos / len(s)
    enteros = s.str.fullmatch(r"-?\d+").all()
    if enteros and _TOKENS_CODIGO & set(clave.lower().split("_")) and relativa <= umbrales["max_cardinalidad_rel_codigo"]:
        return "categorico", "heuristica", True
    if s.str.fullmatch(r"\d{4}-\d{2}-\d{2}").all() and pd.to_datetime(s, format="%Y-%m-%d", errors="coerce").notna().all():
        return "fecha", "heuristica", False
    if n_unicos == 2:
        return "booleano", "heuristica", False
    if pd.to_numeric(s, errors="coerce").notna().all():
        discreto = n_unicos <= umbrales["max_unicos_discreto"] or (enteros and relativa <= umbrales["max_cardinalidad_rel_discreto"])
        return ("numerico_discreto" if discreto else "numerico_continuo"), "heuristica", False
    return ("categorico" if n_unicos <= max_valores_unicos else "texto_libre"), "heuristica", False
