import hashlib
import http.client
import json
import os
import shutil
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from ia5.config import familia as buscar_familia

RUTA_MANIFIESTO = Path("data/profiles/manifiesto_fuentes.json")


class FuenteExcluida(Exception):
    """La fuente tiene `excluida: true`; nunca se descarga ni se procesa."""


class ErrorDescarga(Exception):
    """La descarga falló tras agotar los reintentos."""


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with Path(ruta).open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def ruta_raw(familia_id: str, archivo_id: str) -> Path:
    return Path("data/raw") / familia_id / f"{archivo_id}.csv"


def descargar_archivo(url: str, destino: Path, esperas: tuple[float, ...] = (1, 2, 4)) -> None:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(destino.name + ".part")
    intentos = len(esperas) + 1
    for i in range(intentos):
        try:
            with urllib.request.urlopen(url, timeout=60) as respuesta, temporal.open("wb") as f:
                shutil.copyfileobj(respuesta, f)
            os.replace(temporal, destino)
            return
        except (OSError, http.client.HTTPException) as e:
            ultimo = e
            if i < len(esperas):
                time.sleep(esperas[i])
    temporal.unlink(missing_ok=True)
    raise ErrorDescarga(f"{url}: falló tras {intentos} intentos ({ultimo})")


def _leer_manifiesto() -> list[dict]:
    if not RUTA_MANIFIESTO.exists():
        return []
    return json.loads(RUTA_MANIFIESTO.read_text(encoding="utf-8"))


def registrar_manifiesto(entrada: dict, aceptar_cambio: bool = False) -> bool:
    """Registra la entrada; `sha256_esperado` (opcional) manda sobre el SHA ya registrado y no se guarda."""
    entrada = dict(entrada)
    esperado = entrada.pop("sha256_esperado", None)
    clave = (entrada["familia_id"], entrada["archivo_id"])
    actual = _leer_manifiesto()
    manifiesto = [e for e in actual if (e["familia_id"], e["archivo_id"]) != clave]
    if not esperado and len(manifiesto) < len(actual):
        esperado = next(e["sha256"] for e in actual if (e["familia_id"], e["archivo_id"]) == clave)
    if esperado and esperado.lower() != entrada["sha256"] and not aceptar_cambio:
        print(f"ADVERTENCIA {clave[0]}/{clave[1]}: SHA-256 distinto del esperado "
              f"(esperado {esperado}, obtenido {entrada['sha256']}); use --aceptar-cambio para actualizar",
              file=sys.stderr)
        return False
    manifiesto.append(entrada)
    manifiesto.sort(key=lambda e: (e["familia_id"], e["archivo_id"]))
    RUTA_MANIFIESTO.parent.mkdir(parents=True, exist_ok=True)
    temporal = RUTA_MANIFIESTO.with_name(RUTA_MANIFIESTO.name + ".part")
    temporal.write_text(json.dumps(manifiesto, sort_keys=True, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporal, RUTA_MANIFIESTO)
    return True


def descargar(cfg: dict, familia_id: str | None = None, aceptar_cambio: bool = False,
              esperas=(1, 2, 4)) -> list[dict]:
    if familia_id is None:
        for f in cfg["familias"]:
            if f["excluida"]:
                print(f"excluida: {f['familia_id']} omitida", file=sys.stderr)
        familias = [f for f in cfg["familias"] if not f["excluida"]]
    else:
        f = buscar_familia(cfg, familia_id)
        if f["excluida"]:
            raise FuenteExcluida(f"{familia_id}: fuente excluida ({f.get('motivo_exclusion') or 'sin motivo'}); no se descarga")
        familias = [f]
    entradas, fallos = [], []
    for f in familias:
        for a in f["archivos"]:
            destino = ruta_raw(f["familia_id"], a["archivo_id"])
            if a["descarga"] == "manual":
                print(f"manual: coloque {f['familia_id']}/{a['archivo_id']} en {destino}", file=sys.stderr)
                continue
            nuevo = destino.with_name(destino.name + ".nuevo")  # no se pisa el crudo hasta aceptar el SHA
            try:
                descargar_archivo(a["url"], nuevo, esperas)
                entrada = {
                    "familia_id": f["familia_id"], "archivo_id": a["archivo_id"], "url": a["url"],
                    "fecha_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "bytes": nuevo.stat().st_size, "sha256": sha256_archivo(nuevo),
                    "codificacion": a["codificacion"],
                }
                if registrar_manifiesto({**entrada, "sha256_esperado": a.get("sha256_esperado")}, aceptar_cambio):
                    os.replace(nuevo, destino)
                    entradas.append(entrada)
                    print(f"descargado: {f['familia_id']}/{a['archivo_id']} ({entrada['bytes']} bytes, sha256 {entrada['sha256']})")
                else:
                    print(f"sin cambios: {f['familia_id']}/{a['archivo_id']} (SHA-256 distinto, no se sobrescribe)")
            except ErrorDescarga as e:
                fallos.append(f"{f['familia_id']}/{a['archivo_id']}: {e}; descargue a mano en {destino}")
            finally:
                nuevo.unlink(missing_ok=True)
    if fallos:
        raise ErrorDescarga("\n".join(fallos))
    return entradas
