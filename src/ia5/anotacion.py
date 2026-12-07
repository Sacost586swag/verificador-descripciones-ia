"""Hoja de anotación ciega, clave, selección doble, validación, kappa y fusión (spec 03).

Ningún código de este módulo crea etiquetas: solo `annotation-sheet` y `merge-annotations` escriben en `data/annotations/`.
"""
import csv
import io
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ia5.azar import SEMILLA, rng
from ia5.catalogo import COLUMNAS_ERR, TIPOS_ERROR
from ia5.config import ErrorConfig
from ia5.normalizacion import _escribir
from ia5.perfilado import cargar_perfil, columna_perfil, ruta_perfil
from ia5.registro import ErrorRegistro, leer_descripciones, ultimo_por_id
from ia5.reglas import _fmt

COLUMNAS_HOJA = ("id_item", "familia_id", "columna", "descripcion", "perfil_verdad", *COLUMNAS_ERR, "otro_error",
                 "fragmento_error", "etiqueta", "no_verificable", "duda", "notas", "anotador", "fecha_anotacion")
COLUMNAS_CLAVE = ("id_item", "id_descripcion", "modelo_alias", "condicion", "piloto")
RUTA_ANOTACIONES = Path("data/annotations")
MAX_VALORES_RESUMEN = 20


def resumen_perfil_verdad(perfil: dict, columna: str) -> str:
    c = columna_perfil(perfil, columna)
    lineas = [f"Columna {c['clave']}: tipo lógico {c['tipo_logico']}" + (", es un código" if c["es_codigo"] else ""),
              f"Unidad confirmada: {c['unidad']}" if c["unidad"] else "Unidad: sin unidad confirmada",
              f"Filas de la tabla: {perfil['n_filas']}",
              f"Nulos: {c['n_nulos']} ({_fmt(c['pct_nulos'])} %)",
              f"Valores distintos: {c['n_unicos']}"]
    if c["numerico"]:
        n = c["numerico"]
        lineas.append(f"Mínimo {_fmt(n['min'])}, máximo {_fmt(n['max'])}, media {_fmt(n['media'])}, mediana {_fmt(n['mediana'])}")
    if c["fecha"]:
        lineas.append(f"Fechas de la columna: {c['fecha']['min']} a {c['fecha']['max']}")
    if c["valores_unicos"]:
        vistos = c["valores_unicos"][:MAX_VALORES_RESUMEN]
        completa = c["valores_unicos_completos"] and len(c["valores_unicos"]) <= MAX_VALORES_RESUMEN
        lineas.append("Valores únicos (" + ("lista completa" if completa else "lista incompleta") + "): "
                      + ", ".join(f"{v['valor']} ({v['frecuencia']})" for v in vistos))
    temporal = next((x for x in perfil["columnas"] if x["clave"] == perfil.get("columna_temporal_principal")), None)
    if temporal and temporal["fecha"]:
        lineas.append(f"Columna temporal principal {temporal['clave']}: {temporal['fecha']['min']} a {temporal['fecha']['max']}")
    else:
        lineas.append("Sin columna temporal principal.")
    return "\n".join(lineas)


def armar_clave(descripciones: list[dict], semilla: int = SEMILLA) -> pd.DataFrame:
    """Une `id_item` (orden barajado, sin relación con el modelo) con la descripción. No se entrega a los anotadores."""
    elegibles = sorted((r for r in ultimo_por_id(descripciones).values()
                        if r["estado"] == "ok" and (r["analisis"] or r["piloto"])), key=lambda r: r["id_descripcion"])
    barajadas = [elegibles[i] for i in rng(semilla).permutation(len(elegibles))]
    return pd.DataFrame([{"id_item": f"item_{k:04d}", "id_descripcion": r["id_descripcion"], "modelo_alias": r["modelo_alias"],
                          "condicion": r["condicion"], "piloto": int(r["piloto"])} for k, r in enumerate(barajadas, 1)],
                        columns=list(COLUMNAS_CLAVE))


def seleccionar_doble(clave: pd.DataFrame, descripciones: list[dict], proporcion: float = 0.2, semilla: int = SEMILLA) -> list[str]:
    """`ceil(proporcion·n)` ítems con `analisis: true`, en ronda sobre grupos (familia, modelo) y alternando familias."""
    por_id = {r["id_descripcion"]: r for r in descripciones}
    grupos: dict[tuple[str, str], list[str]] = {}
    for fila in clave.itertuples():
        r = por_id.get(fila.id_descripcion)
        if r and r["analisis"]:
            grupos.setdefault((r["familia_id"], r["modelo_alias"]), []).append(fila.id_item)
    total = sum(map(len, grupos.values()))
    g = rng(semilla)
    claves = sorted(grupos)
    orden = [claves[i] for i in g.permutation(len(claves))]
    for k in claves:
        grupos[k] = [grupos[k][i] for i in g.permutation(len(grupos[k]))]
    vistos: dict[str, int] = {}
    rondas = []  # (posición dentro de su familia, orden barajado, grupo): la primera ronda toca una familia distinta cada vez
    for n, k in enumerate(orden):
        rondas.append((vistos.setdefault(k[0], 0), n, k))
        vistos[k[0]] += 1
    orden = [k for _, _, k in sorted(rondas)]
    elegidos: list[str] = []
    objetivo = math.ceil(proporcion * total)
    while len(elegidos) < objetivo:
        for k in orden:
            if grupos[k] and len(elegidos) < objetivo:
                elegidos.append(grupos[k].pop(0))
    return sorted(elegidos)


def armar_hoja(clave: pd.DataFrame, descripciones: list[dict], perfiles: dict[tuple[str, str], dict], ids: list[str]) -> pd.DataFrame:
    por_id = {r["id_descripcion"]: r for r in descripciones}
    filas = []
    for fila in clave[clave["id_item"].isin(ids)].sort_values("id_item").itertuples():
        r = por_id[fila.id_descripcion]
        filas.append({**{c: "" for c in COLUMNAS_HOJA}, "id_item": fila.id_item, "familia_id": r["familia_id"], "columna": r["columna"],
                      "descripcion": r["descripcion"],
                      "perfil_verdad": resumen_perfil_verdad(perfiles[(r["familia_id"], r["archivo_id"])], r["columna"])})
    return pd.DataFrame(filas, columns=list(COLUMNAS_HOJA))


def _escribir_csv(df: pd.DataFrame, ruta: Path) -> None:
    _escribir(ruta, lambda p: df.to_csv(p, index=False, encoding="utf-8", lineterminator="\n"))


def ejecutar_annotation_sheet(anotador: str | None, piloto: bool = False, doble: bool = False) -> int:
    if not anotador or not re.fullmatch(r"[A-Za-z0-9_-]+", anotador):
        print("annotation-sheet: --anotador es obligatorio y solo admite letras, dígitos, _ y -", file=sys.stderr)
        return 1
    if piloto and doble:
        print("annotation-sheet: --piloto y --doble no se combinan", file=sys.stderr)
        return 1
    ruta_hoja = RUTA_ANOTACIONES / "hojas" / f"{anotador}.csv"
    ruta_clave, ruta_doble = RUTA_ANOTACIONES / "clave_anotacion.csv", RUTA_ANOTACIONES / "doble.json"
    if ruta_hoja.exists():
        print(f"annotation-sheet: {ruta_hoja.as_posix()} ya existe; no se sobrescribe", file=sys.stderr)
        return 1
    try:
        descs = [r for r in ultimo_por_id(leer_descripciones()).values() if r["estado"] == "ok"]
        if not descs:
            print("annotation-sheet: no hay descripciones en data/descriptions/descriptions.jsonl", file=sys.stderr)
            return 1
        clave = (pd.read_csv(ruta_clave, dtype=str, keep_default_na=False) if ruta_clave.exists() else armar_clave(descs))
        por_id = {r["id_descripcion"]: r for r in descs}
        if not set(clave["id_descripcion"]) <= set(por_id):
            print("annotation-sheet: la clave existente tiene descripciones que ya no están en el registro", file=sys.stderr)
            return 1
        doble_ids = (json.loads(ruta_doble.read_text(encoding="utf-8"))["id_items"] if ruta_doble.exists()
                     else seleccionar_doble(clave, descs))
        if piloto:
            ids = list(clave.loc[clave["piloto"].astype(int) == 1, "id_item"])
        elif doble:
            ids = doble_ids
        else:
            ids = [i for i, d in zip(clave["id_item"], clave["id_descripcion"]) if por_id[d]["analisis"]]
        perfiles = {}
        for d in clave[clave["id_item"].isin(ids)]["id_descripcion"]:
            k = (por_id[d]["familia_id"], por_id[d]["archivo_id"])
            if k not in perfiles:
                if not ruta_perfil(*k).exists():
                    print(f"annotation-sheet: perfil de verdad ausente: se esperaba {ruta_perfil(*k).as_posix()}", file=sys.stderr)
                    return 1
                perfiles[k] = cargar_perfil(*k)
        hoja = armar_hoja(clave, descs, perfiles, ids)
    except (ErrorConfig, ErrorRegistro, KeyError) as e:
        print(f"annotation-sheet: {e}", file=sys.stderr)
        return 1
    if not ruta_clave.exists():
        _escribir_csv(clave, ruta_clave)
    if not ruta_doble.exists():
        _escribir(ruta_doble, lambda p: p.write_text(json.dumps(
            {"semilla": SEMILLA, "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "id_items": doble_ids},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"))
    _escribir_csv(hoja, ruta_hoja)
    print(f"annotation-sheet: {len(hoja)} ítems -> {ruta_hoja.as_posix()}")
    return 0


COLUMNAS_BINARIAS = (*COLUMNAS_ERR, "otro_error", "no_verificable", "duda")
COLUMNAS_FIJAS = ("id_item", "familia_id", "columna", "descripcion", "perfil_verdad")


def kappa_cohen(a: list[int], b: list[int]) -> float | None:
    """Kappa de Cohen; None si es indefinido (sin ítems o acuerdo esperado 1). Nunca 0 ni 1 de relleno."""
    if len(a) != len(b):
        raise ValueError(f"kappa_cohen: longitudes distintas ({len(a)} y {len(b)})")
    n = len(a)
    if n == 0:
        return None
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    if pe == 1:
        return None
    return (sum(x == y for x, y in zip(a, b)) / n - pe) / (1 - pe)


def validar_fila(fila: dict) -> list[str]:
    """Errores de una fila anotada y completa; cada mensaje empieza por el nombre de la columna."""
    texto = lambda c: str(fila.get(c, "")).strip()  # noqa: E731
    errores = [f"{c}: debe ser 0 o 1, no {fila.get(c)!r}" for c in COLUMNAS_BINARIAS if texto(c) not in ("0", "1")]
    etiqueta = texto("etiqueta")
    if etiqueta not in ("con_error", "sin_error"):
        errores.append(f"etiqueta: debe ser con_error o sin_error, no {fila.get('etiqueta')!r}")
    elif not errores:
        hay_error = any(texto(c) == "1" for c in (*COLUMNAS_ERR, "otro_error"))
        if hay_error != (etiqueta == "con_error"):
            errores.append(f"etiqueta: es {etiqueta} pero " + ("hay un err_* u otro_error en 1" if hay_error else "ningún err_* ni otro_error vale 1"))
    if not texto("anotador"):
        errores.append("anotador: no puede estar vacío")
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", texto("fecha_anotacion")):
            raise ValueError
        datetime.strptime(texto("fecha_anotacion"), "%Y-%m-%d")
    except ValueError:
        errores.append(f"fecha_anotacion: debe ser AAAA-MM-DD, no {fila.get('fecha_anotacion')!r}")
    return errores


def leer_hoja(ruta: Path) -> pd.DataFrame:
    """Hoja con BOM y separador `,` o `;` (Excel en español); aborta si la cabecera no es `COLUMNAS_HOJA`."""
    ruta = Path(ruta)
    texto = ruta.read_text(encoding="utf-8-sig")
    cabecera = texto.split("\n", 1)[0].strip()
    for sep in (",", ";"):
        if next(csv.reader([cabecera], delimiter=sep), []) == list(COLUMNAS_HOJA):
            df = pd.read_csv(io.StringIO(texto), sep=sep, dtype=str, keep_default_na=False)
            return df[(df != "").any(axis=1)].reset_index(drop=True)  # Excel añade filas vacías
    raise ValueError(f"{ruta}: la cabecera no coincide con las columnas de la hoja de anotación")


def guardar_fila_atomica(ruta_hoja: Path, fila: dict) -> None:
    """Valida y reemplaza la fila con el mismo `id_item`; temporal + `os.replace`. Un error no toca el archivo."""
    hoja = leer_hoja(ruta_hoja)
    previo = hoja.index[hoja["id_item"] == fila.get("id_item")]
    if len(previo) != 1:
        raise ValueError(f"{ruta_hoja}: id_item desconocido: {fila.get('id_item')!r}")
    for c in COLUMNAS_FIJAS:
        if str(fila.get(c, hoja.at[previo[0], c])) != hoja.at[previo[0], c]:
            raise ValueError(f"{ruta_hoja}: {fila['id_item']}: la columna fija {c} no se puede modificar")
    errores = validar_fila(fila)
    if errores:
        raise ValueError(f"{fila.get('id_item')}: " + "; ".join(errores))
    for c in COLUMNAS_HOJA:
        if c in fila:
            hoja.at[previo[0], c] = str(fila[c])
    _escribir_csv(hoja, Path(ruta_hoja))


COLUMNAS_FINALES = ("id_descripcion", *COLUMNAS_ERR, "otro_error", "etiqueta_final", "n_anotadores", "doble", "fuente_etiqueta",
                    "fragmento_error_final", "notas_resolucion")
CAMPOS_ACUERDO = ("etiqueta", *COLUMNAS_ERR, "otro_error")
COLUMNAS_RES = tuple(f"res_{c}" for c in (*COLUMNAS_ERR, "otro_error"))
COLUMNAS_HUMANAS = ("res_etiqueta", *COLUMNAS_RES, "resolucion", "notas_resolucion")
COLUMNAS_DESACUERDO = ("id_item", "id_descripcion", "anotador_a", "anotador_b",
                       *(f"{c}_{lado}" for c in CAMPOS_ACUERDO for lado in "ab"), *COLUMNAS_HUMANAS)
_NORMAL = lambda t: str(t).replace("\r\n", "\n").strip()  # noqa: E731


def _anotaciones(hojas: list[pd.DataFrame], clave: pd.DataFrame, descripciones: list[dict] | None = None) -> tuple[dict, int]:
    """Filas anotadas por `id_item` y número de filas pendientes. Una fila pendiente (etiqueta y binarios vacíos) no se valida."""
    por_item_clave = dict(zip(clave["id_item"], clave["id_descripcion"]))
    por_id = {r["id_descripcion"]: r for r in descripciones} if descripciones is not None else None
    anotadas: dict[str, list[dict]] = {}
    pendientes = 0
    for h in hojas:
        nombre, vistos = h.attrs.get("ruta", "hoja"), set()
        for i, fila in h.iterrows():
            donde = f"{nombre}: fila {i + 2}"
            id_item = fila["id_item"]
            if id_item not in por_item_clave:
                raise ValueError(f"{donde}: id_item desconocido: {id_item!r}")
            if id_item in vistos:
                raise ValueError(f"{donde}: id_item repetido: {id_item!r}")
            vistos.add(id_item)
            if por_id is not None:
                desc = por_id[por_item_clave[id_item]]
                for c in ("familia_id", "columna", "descripcion"):
                    if _NORMAL(fila[c]) != _NORMAL(desc[c]):
                        raise ValueError(f"{donde}: {id_item}: la columna fija {c} fue modificada")
            anotadas.setdefault(id_item, [])
            if all(fila[c] == "" for c in ("etiqueta", *COLUMNAS_BINARIAS)):
                pendientes += 1
                continue
            errores = validar_fila(fila.to_dict())
            if errores:
                raise ValueError(f"{donde}: {id_item}: " + "; ".join(errores))
            if any(a["anotador"] == fila["anotador"] for a in anotadas[id_item]):
                raise ValueError(f"{donde}: {id_item}: el anotador {fila['anotador']!r} aparece dos veces")
            anotadas[id_item].append(fila.to_dict())
    return anotadas, pendientes


def _resolucion(previo: dict) -> dict | None:
    """Resolución humana de un desacuerdo; None si no se ha escrito. Aborta si está incompleta o es incoherente."""
    if previo.get("res_etiqueta", "") == "":
        return None
    fila = {"etiqueta": previo["res_etiqueta"], "anotador": "resolucion", "fecha_anotacion": "2000-01-01",
            **{c: previo.get(f"res_{c}", "") for c in (*COLUMNAS_ERR, "otro_error")}, "no_verificable": "0", "duda": "0"}
    errores = validar_fila(fila)
    if errores:
        raise ValueError(f"desacuerdos.csv: {previo['id_item']}: resolución incompleta o incoherente: " + "; ".join(errores))
    return fila


def _binario(valor) -> int:
    return int(str(valor).strip() == "1")


def fusionar(hojas: list[pd.DataFrame], clave: pd.DataFrame, descripciones: list[dict],
             desacuerdos_previos: pd.DataFrame | None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """(finales, desacuerdos, reporte). Nunca infiere etiquetas: un ítem sin anotación humana queda sin etiqueta."""
    anotadas, pendientes = _anotaciones(hojas, clave, descripciones)
    id_de = dict(zip(clave["id_item"], clave["id_descripcion"]))
    previos = ({f["id_item"]: f for f in desacuerdos_previos.to_dict("records")} if desacuerdos_previos is not None else {})
    finales, desacuerdos, dobles = [], [], []
    for id_item in sorted(anotadas, key=lambda i: id_de[i]):
        anots = sorted(anotadas[id_item], key=lambda a: a["anotador"])
        final = {c: "" for c in COLUMNAS_FINALES} | {"id_descripcion": id_de[id_item], "n_anotadores": len(anots), "doble": int(len(anots) == 2)}
        if len(anots) > 2:
            raise ValueError(f"{id_item}: más de dos anotadores ({', '.join(a['anotador'] for a in anots)})")
        fragmentos = " || ".join(dict.fromkeys(f for a in anots for f in [a["fragmento_error"].strip()] if f))
        origen = None
        if len(anots) == 1:
            origen, final["fuente_etiqueta"] = anots[0], "unico"
        elif len(anots) == 2:
            a, b = anots
            dobles.append((a, b))
            if all(a[c] == b[c] for c in CAMPOS_ACUERDO):
                origen, final["fuente_etiqueta"] = a, "acuerdo"
            else:
                previo = previos.get(id_item, {})
                desacuerdos.append({"id_item": id_item, "id_descripcion": id_de[id_item], "anotador_a": a["anotador"], "anotador_b": b["anotador"],
                                    **{f"{c}_{lado}": x[c] for c in CAMPOS_ACUERDO for lado, x in (("a", a), ("b", b))},
                                    **{c: previo.get(c, "") for c in COLUMNAS_HUMANAS}})
                origen = _resolucion(previo)
                if origen:
                    final["fuente_etiqueta"], final["notas_resolucion"] = "resolucion", previo.get("notas_resolucion", "")
        if origen:
            final.update({c: origen[c] for c in (*COLUMNAS_ERR, "otro_error")}, etiqueta_final=origen["etiqueta"], fragmento_error_final=fragmentos)
        finales.append(final)
    finales_df = pd.DataFrame(finales, columns=list(COLUMNAS_FINALES))
    desacuerdos_df = pd.DataFrame(desacuerdos, columns=list(COLUMNAS_DESACUERDO))
    etiqueta = lambda x: int(x["etiqueta"] == "con_error")  # noqa: E731
    reporte = {
        "n_doble": len(dobles),
        "acuerdo_observado": sum(etiqueta(a) == etiqueta(b) for a, b in dobles) / len(dobles) if dobles else None,
        "kappa_etiqueta": kappa_cohen([etiqueta(a) for a, _ in dobles], [etiqueta(b) for _, b in dobles]),
        "kappa_por_tipo": {t: kappa_cohen([_binario(a[f"err_{t}"]) for a, _ in dobles], [_binario(b[f"err_{t}"]) for _, b in dobles])
                           for t in TIPOS_ERROR},
        "matriz_2x2": [[sum(etiqueta(a) == i and etiqueta(b) == j for a, b in dobles) for j in (0, 1)] for i in (0, 1)],
        "n_pendientes": pendientes, "n_sin_etiqueta_final": int((finales_df["etiqueta_final"] == "").sum()),
        "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return finales_df, desacuerdos_df, reporte


def resumen_piloto(hojas: list[pd.DataFrame], clave: pd.DataFrame) -> dict:
    """Tasa de `con_error` del piloto con las etiquetas humanas. Un ítem sin etiqueta única (pendiente o en desacuerdo) cuenta como pendiente."""
    anotadas, _ = _anotaciones(hojas, clave)
    n = {"total": 0, "con": 0}
    por_modelo: dict[str, dict] = {}
    pendientes = 0
    for f in clave[clave["piloto"].astype(int) == 1].itertuples():
        etiquetas = {a["etiqueta"] for a in anotadas.get(f.id_item, [])}
        if len(etiquetas) != 1:
            pendientes += 1
            continue
        con = int(etiquetas == {"con_error"})
        n["total"], n["con"] = n["total"] + 1, n["con"] + con
        m = por_modelo.setdefault(f.modelo_alias, {"n": 0, "con": 0})
        m["n"], m["con"] = m["n"] + 1, m["con"] + con
    return {"n_items": n["total"], "n_pendientes": pendientes, "tasa_con_error": n["con"] / n["total"] if n["total"] else None,
            "por_modelo": {a: {"n": m["n"], "tasa_con_error": m["con"] / m["n"]} for a, m in sorted(por_modelo.items())}}


def faltantes_etiqueta(ids_analisis: list[str], finales: pd.DataFrame) -> list[str]:
    """`id_descripcion` de análisis sin `etiqueta_final` (VER-018: `train` y `evaluate` abortan salvo `--parcial`)."""
    con_etiqueta = set(finales.loc[finales["etiqueta_final"] != "", "id_descripcion"])
    return [i for i in ids_analisis if i not in con_etiqueta]


def _json_indefinido(obj):
    """None (kappa o acuerdo indefinido) se escribe como "indefinido", nunca como 0 ni 1."""
    if isinstance(obj, dict):
        return {k: _json_indefinido(v) for k, v in obj.items()}
    return "indefinido" if obj is None else obj


def ejecutar_merge(piloto: bool = False) -> int:
    ruta_clave = RUTA_ANOTACIONES / "clave_anotacion.csv"
    rutas = sorted((RUTA_ANOTACIONES / "hojas").glob("*.csv"))
    if not ruta_clave.exists() or not rutas:
        print("merge-annotations: faltan data/annotations/clave_anotacion.csv u hojas en data/annotations/hojas/", file=sys.stderr)
        return 1
    try:
        clave = pd.read_csv(ruta_clave, dtype=str, keep_default_na=False)
        hojas = []
        for r in rutas:
            h = leer_hoja(r)
            h.attrs["ruta"] = r.as_posix()
            hojas.append(h)
        if piloto:
            resumen = resumen_piloto(hojas, clave)
            _escribir(RUTA_ANOTACIONES / "resumen_piloto.json", lambda p: p.write_text(
                json.dumps(_json_indefinido(resumen), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"))
            print(f"piloto: {resumen['n_items']} anotados, {resumen['n_pendientes']} pendientes, tasa con_error {resumen['tasa_con_error']}")
            return 0
        ruta_des = RUTA_ANOTACIONES / "desacuerdos.csv"
        previos = pd.read_csv(ruta_des, dtype=str, keep_default_na=False, encoding="utf-8-sig") if ruta_des.exists() else None
        finales, desacuerdos, reporte = fusionar(hojas, clave, [r for r in ultimo_por_id(leer_descripciones()).values()], previos)
    except (ValueError, KeyError, ErrorRegistro) as e:
        print(f"merge-annotations: {e}", file=sys.stderr)
        return 1
    _escribir_csv(finales, RUTA_ANOTACIONES / "anotaciones_finales.csv")
    _escribir_csv(desacuerdos, RUTA_ANOTACIONES / "desacuerdos.csv")
    _escribir(RUTA_ANOTACIONES / "reporte_acuerdo.json", lambda p: p.write_text(
        json.dumps(_json_indefinido(reporte), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"))
    print(f"merge-annotations: {len(finales)} ítems, {len(desacuerdos)} desacuerdos, {reporte['n_pendientes']} filas pendientes, "
          f"{reporte['n_sin_etiqueta_final']} sin etiqueta final; kappa {_json_indefinido(reporte)['kappa_etiqueta']}, "
          f"acuerdo observado {_json_indefinido(reporte)['acuerdo_observado']}")
    return 0
