from pathlib import Path

import yaml

ESTADOS_UNIDAD = ("confirmada", "no_documentada", "POR VERIFICAR")


class ErrorConfig(Exception):
    """Error de configuración; el mensaje lleva la ruta del archivo o de la clave."""


def cargar_yaml(ruta: Path) -> dict:
    try:
        datos = yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as e:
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
        if isinstance(factor, bool) or not isinstance(factor, (int, float)):
            raise ErrorConfig(f"{p}.factor debe ser numérico")
        fuente = u.get("fuente") or {}
        if not isinstance(fuente, dict):
            raise ErrorConfig(f"{p}.fuente debe ser un mapa")
        if u["estado"] == "confirmada":
            if not _texto(u.get("unidad")):
                raise ErrorConfig(f"{p}.unidad es obligatoria si estado es confirmada")
            for campo in ("archivo", "hoja", "referencia"):
                if not _texto(fuente.get(campo)):
                    raise ErrorConfig(f"{p}.fuente.{campo} es obligatorio si estado es confirmada")
        clave = (u["familia_id"], u["columna"])
        if clave in units:
            raise ErrorConfig(f"{p} repite {clave}")
        units[clave] = {**u, "factor": float(factor)}
    return units


def unidad_confirmada(units: dict, familia_id: str, columna: str) -> dict | None:
    u = units.get((familia_id, columna))
    if u is None or u["estado"] != "confirmada":
        return None
    return {"unidad": u["unidad"], "factor": u["factor"]}
