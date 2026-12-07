import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from ia5.azar import SEMILLA, rng
from ia5.config import cargar_sources, familias_admitidas
from ia5.corpus import descriptibles
from ia5.perfilado import cargar_perfil, columna_perfil, ruta_perfil

RUTA_PILOTO = Path("data/descriptions/piloto.json")


def seleccionar_piloto(perfiles: list[dict], n: int = 20, semilla: int = SEMILLA) -> list[dict]:
    """n columnas por turnos entre familias; en cada turno, un tipo lógico aún no cubierto si la familia lo tiene."""
    g = rng(semilla)
    restantes = {p["familia_id"]: [{"familia_id": p["familia_id"], "archivo_id": p["archivo_id"], "columna": c["clave"],
                                    "tipo_logico": c["tipo_logico"]} for c in descriptibles(p)] for p in perfiles}
    orden = sorted(f for f, cs in restantes.items() if cs)
    g.shuffle(orden)  # con más de n familias, cuáles entran lo decide la semilla, no el alfabeto
    elegidas, cubiertos = [], set()
    while len(elegidas) < n and any(restantes[f] for f in orden):
        for f in orden:
            if len(elegidas) == n:
                break
            if not restantes[f]:
                continue
            nuevas = [c for c in restantes[f] if c["tipo_logico"] not in cubiertos] or restantes[f]
            c = nuevas[int(g.integers(len(nuevas)))]
            restantes[f].remove(c)
            cubiertos.add(c["tipo_logico"])
            elegidas.append(c)
    return elegidas


def guardar_piloto(columnas: list[dict], ruta: Path = RUTA_PILOTO) -> None:
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    datos = {"semilla": SEMILLA, "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "columnas": columnas}
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(datos, ensure_ascii=False, indent=2) + "\n")
    os.replace(tmp, ruta)


def cargar_piloto(ruta: Path = RUTA_PILOTO) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def perfiles_corpus() -> list[dict]:
    return [cargar_perfil(f["familia_id"]) for f in familias_admitidas(cargar_sources())
            if ruta_perfil(f["familia_id"], f["archivo_principal"]).exists()]


def columnas_piloto(ruta: Path = RUTA_PILOTO, guardar: bool = True) -> list[dict]:
    """Columnas del piloto en el formato de `generar`. Usa piloto.json si existe; si no, las elige con semilla 42
    y solo las guarda con `guardar` (un ensayo sin --si no escribe archivos)."""
    if Path(ruta).exists():
        elegidas = cargar_piloto(ruta)["columnas"]
    else:
        elegidas = seleccionar_piloto(perfiles_corpus())
        if guardar:
            guardar_piloto(elegidas, ruta)
    return [{**c, "nombre_original": columna_perfil(cargar_perfil(c["familia_id"], c["archivo_id"]), c["columna"])["nombre_original"]}
            for c in elegidas]
