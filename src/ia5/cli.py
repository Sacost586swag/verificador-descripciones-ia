import argparse
import sys
from pathlib import Path

from ia5.config import ErrorConfig, cargar_sources, cargar_yaml, familias_admitidas, validar_sources
from ia5.descarga import ErrorDescarga, FuenteExcluida, descargar

SUBCOMANDOS = (
    "download", "normalize", "profile", "generate", "rules", "annotation-sheet",
    "merge-annotations", "features", "split", "augment", "train", "evaluate",
    "figures", "predict", "reproduce",
)
# Banderas por subcomando: (nombre, es_booleana)
OPCIONES = {
    "profile": (("--validar-config", True), ("--resumen", True), ("--familia", False)),
    "normalize": (("--familia", False), ("--diagnostico", True)),
    "download": (("--familia", False), ("--aceptar-cambio", True)),
}


class _ErrorUso(Exception):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # exit 2 queda reservado a FuenteExcluida
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise _ErrorUso


def _validar_config(ruta: Path = Path("configs/sources.yaml")) -> int:
    try:
        cfg = cargar_yaml(ruta)
    except ErrorConfig as e:
        print(e, file=sys.stderr)
        return 1
    errores = validar_sources(cfg)
    for e in errores:
        print(f"{ruta}: {e}", file=sys.stderr)
    if errores:
        return 1
    admitidas = {f["familia_id"] for f in familias_admitidas(cfg)}
    for f in cfg["familias"]:
        if f["familia_id"] not in admitidas:
            motivo = (f"excluida ({f.get('motivo_exclusion') or 'sin motivo'})" if f["excluida"]
                      else f"licencia {f['licencia'].strip() or 'vacía'}")
            print(f"fuera del corpus: {f['familia_id']}: {motivo}")
    print(f"{ruta}: válido, {len(admitidas)} familias admitidas")
    return 0


def _descargar(familia_id: str | None, aceptar_cambio: bool) -> int:
    try:
        entradas = descargar(cargar_sources(), familia_id, aceptar_cambio)
    except FuenteExcluida as e:
        print(e, file=sys.stderr)
        return 2
    except (ErrorConfig, ErrorDescarga) as e:
        print(e, file=sys.stderr)
        return 1
    for e in entradas:
        print(f"descargado: {e['familia_id']}/{e['archivo_id']} ({e['bytes']} bytes, sha256 {e['sha256']})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _Parser(prog="ia5")
    sub = parser.add_subparsers(dest="subcomando", required=True)
    for nombre in SUBCOMANDOS:
        p = sub.add_parser(nombre)
        for opcion, booleana in OPCIONES.get(nombre, ()):
            p.add_argument(opcion, action="store_true" if booleana else "store")
    try:
        args = parser.parse_args(argv)
    except _ErrorUso:
        return 1
    if args.subcomando == "profile" and args.validar_config:
        return _validar_config()
    if args.subcomando == "download":
        return _descargar(args.familia, args.aceptar_cambio)
    print(f"{args.subcomando}: no implementado", file=sys.stderr)
    return 1
