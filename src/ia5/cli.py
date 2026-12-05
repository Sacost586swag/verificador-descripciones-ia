import argparse
import sys
from pathlib import Path

from ia5.config import ErrorConfig, cargar_sources, cargar_yaml, familias_admitidas, validar_sources
from ia5.descarga import ErrorDescarga, FuenteExcluida, descargar
from ia5.exclusion import ErrorIdentificador
from ia5.normalizacion import (
    ErrorAlias, ErrorColumna, ErrorDecimal, ErrorFecha, ErrorLectura, diagnosticar, escribir_diagnostico, normalizar_familia,
)

SUBCOMANDOS = (
    "download", "normalize", "profile", "generate", "rules", "annotation-sheet",
    "merge-annotations", "features", "split", "augment", "train", "evaluate",
    "figures", "predict", "reproduce",
)
# Banderas por subcomando: (nombre, es_booleana)
OPCIONES = {
    "profile": (("--validar-config", True), ("--resumen", True), ("--familia", False)),
    "normalize": (("--familia", False), ("--diagnostico", True), ("--aceptar-cambio", True)),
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
        descargar(cargar_sources(), familia_id, aceptar_cambio)
    except FuenteExcluida as e:
        print(e, file=sys.stderr)
        return 2
    except (ErrorConfig, ErrorDescarga) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


_ERRORES_NORMALIZAR = (ErrorConfig, ErrorDescarga, ErrorLectura, ErrorAlias, ErrorColumna,
                       ErrorFecha, ErrorDecimal, ErrorIdentificador)


def _normalizar(familia_id: str | None, aceptar_cambio: bool) -> int:
    try:
        cfg = cargar_sources()
    except ErrorConfig as e:
        print(e, file=sys.stderr)
        return 1
    ids = [familia_id]
    if familia_id is None:
        ids = [f["familia_id"] for f in cfg["familias"] if not f["excluida"]]
        for f in cfg["familias"]:
            if f["excluida"]:
                print(f"excluida: {f['familia_id']} omitida", file=sys.stderr)
    codigo = 0
    for fid in ids:
        try:
            print(f"normalizado: {fid} -> {normalizar_familia(cfg, fid, aceptar_cambio)}")
        except FuenteExcluida as e:
            print(e, file=sys.stderr)
            return 2
        except _ERRORES_NORMALIZAR as e:
            print(f"{fid}: {e}", file=sys.stderr)
            codigo = 1
    return codigo


def _diagnosticar(familia_id: str) -> int:
    try:
        diag = diagnosticar(cargar_sources(), familia_id)
    except ErrorConfig as e:
        print(e, file=sys.stderr)
        return 1
    print(f"diagnóstico: {familia_id} -> {escribir_diagnostico(diag, familia_id)} ({len(diag['anios'])} años)")
    for h in diag["hipotesis"]:
        print(f"{h['id']}: {h['estado']}")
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
    if args.subcomando == "normalize":
        if args.diagnostico:
            return _diagnosticar(args.familia or "vehiculos_nuevos")
        return _normalizar(args.familia, args.aceptar_cambio)
    print(f"{args.subcomando}: no implementado", file=sys.stderr)
    return 1
