import argparse
import json
import sys
from pathlib import Path

from ia5.clientes import comprobar_clientes
from ia5.config import (
    ErrorConfig, cargar_models, cargar_sources, cargar_units, cargar_yaml, familias_admitidas, validar_sources,
)
from ia5.corpus import escribir_resumen, motivo_fuera, perfilar_familia, resumen_corpus
from ia5.descarga import ErrorDescarga, FuenteExcluida, descargar
from ia5.exclusion import ErrorIdentificador
from ia5.normalizacion import (
    ErrorAlias, ErrorColumna, ErrorDecimal, ErrorFecha, ErrorLectura, diagnosticar, escribir_diagnostico, normalizar_familia,
)
from ia5.generacion import GeneracionAbortada, congelar, generar
from ia5.perfilado import ruta_perfil
from ia5.prompts_es import PromptsIncompatibles, cargar_prompts
from ia5.piloto import RUTA_PILOTO, cargar_piloto
from ia5.registro import ErrorRegistro, verificar_registro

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
    "rules": (("--calibrar", True),),
    "merge-annotations": (("--piloto", True),),
    "split": (("--congelar", True), ("--forzar", True), ("--motivo", False), ("--tolerancia", False), ("--n-familias-test", False)),
    "train": (("--con-aumento", True), ("--parcial", True)),
    "predict": (("--familia", False), ("--csv", False), ("--columna", False), ("--descripcion", False), ("--verificador", False),
                ("--unidad", False)),
    "evaluate": (("--parcial", True),),
    "reproduce": (("--check", True), ("--retrain", True), ("--actualizar", True)),
    "annotation-sheet": (("--anotador", False), ("--piloto", True), ("--doble", True)),
    "generate": (("--piloto", True), ("--condicion", False), ("--columnas", False), ("--si", True),
                 ("--comprobar-clientes", True), ("--verificar", True), ("--congelar", False), ("--forzar", True)),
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
            print(f"fuera del corpus: {f['familia_id']}: {motivo_fuera(f)}")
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


_ERRORES_DATOS = (ErrorConfig, ErrorDescarga, ErrorLectura, ErrorAlias, ErrorColumna,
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
        except _ERRORES_DATOS as e:
            print(f"{fid}: {e}", file=sys.stderr)
            codigo = 1
    return codigo


def _perfilar(familia_id: str | None, resumen: bool) -> int:
    if resumen and familia_id:
        print("--resumen cubre todo el corpus: no se combina con --familia", file=sys.stderr)
        return 1
    try:
        cfg = cargar_sources()
        if Path("configs/units.yaml").exists():
            units = cargar_units()
        else:
            units = {}
            print("aviso: configs/units.yaml no existe; ninguna unidad confirmada (unidad: null)", file=sys.stderr)
    except ErrorConfig as e:
        print(e, file=sys.stderr)
        return 1
    admitidas = {f["familia_id"] for f in familias_admitidas(cfg)}
    ids = [familia_id] if familia_id else sorted(admitidas)
    if not familia_id:
        for f in cfg["familias"]:
            if f["familia_id"] not in admitidas:
                print(f"fuera del corpus: {f['familia_id']}: {motivo_fuera(f)}")
    perfiles, codigo = {}, 0
    for fid in ids:
        try:
            perfiles[fid] = perfilar_familia(cfg, fid, units)
            print(f"perfilado: {fid} -> {ruta_perfil(fid, perfiles[fid]['archivo_id'])}")
        except FuenteExcluida as e:
            print(e, file=sys.stderr)
            return 2
        except _ERRORES_DATOS as e:
            print(f"{fid}: {e}", file=sys.stderr)
            codigo = 1
    if resumen:
        r = resumen_corpus(cfg, perfiles)
        print(f"resumen: {r['n_familias']} familias, {r['n_columnas_descriptibles']} columnas descriptibles -> {escribir_resumen(r)}")
        for a in r["advertencias"]:
            print(f"ADVERTENCIA {a}")
    return codigo


def _diagnosticar(familia_id: str) -> int:
    try:
        diag = diagnosticar(cargar_sources(), familia_id)
    except FuenteExcluida as e:
        print(e, file=sys.stderr)
        return 2
    except ErrorConfig as e:
        print(e, file=sys.stderr)
        return 1
    print(f"diagnóstico: {familia_id} -> {escribir_diagnostico(diag, familia_id)} ({len(diag['anios'])} años)")
    for h in diag["hipotesis"]:
        print(f"{h['id']}: {h['estado']}")
    return 0


def _generar(args) -> int:
    from dotenv import load_dotenv

    load_dotenv()  # claves solo desde .env (nunca versionado)
    try:
        cfg = cargar_models()
        if args.comprobar_clientes:
            for e in comprobar_clientes(cfg):
                print(f"{e['alias']}: " + ("disponible" if e["disponible"] else "no disponible, falta " + ", ".join(e["falta"]))
                      + "".join(f"; aviso: {a}" for a in e["avisos"]))
            return 0
        if args.verificar:
            resultado = verificar_registro(piloto=cargar_piloto() if RUTA_PILOTO.exists() else None,
                                           modelos=[m["alias"] for m in cfg["modelos"]])
            print(json.dumps(resultado, ensure_ascii=False, indent=2))
            return 1 if resultado["duplicados_ok"] or resultado["errores_esquema"] else 0
        if args.congelar:
            marcadas = congelar(args.congelar, forzar=args.forzar)
            print(f"congelado: {args.congelar}; {marcadas} descripciones del piloto marcadas con analisis=false")
            return 0
        condicion = args.condicion or cfg["condicion_generacion"]
        limite = int(args.columnas) if args.columnas else None
        generar(cfg, cargar_prompts(), condicion, piloto=args.piloto, columnas_limite=limite, confirmar=args.si)
    except (ErrorConfig, GeneracionAbortada, PromptsIncompatibles, ErrorRegistro, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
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
    if args.subcomando == "profile":
        return _perfilar(args.familia, args.resumen)
    if args.subcomando == "download":
        return _descargar(args.familia, args.aceptar_cambio)
    if args.subcomando == "normalize":
        if args.diagnostico:
            return _diagnosticar(args.familia or "vehiculos_nuevos")
        return _normalizar(args.familia, args.aceptar_cambio)
    if args.subcomando == "generate":
        return _generar(args)
    if args.subcomando == "merge-annotations":
        from ia5.anotacion import ejecutar_merge
        return ejecutar_merge(args.piloto)
    if args.subcomando == "annotation-sheet":
        from ia5.anotacion import ejecutar_annotation_sheet
        return ejecutar_annotation_sheet(args.anotador, args.piloto, args.doble)
    if args.subcomando == "features":
        from ia5.rasgos import ejecutar_features
        return ejecutar_features()
    if args.subcomando == "rules":
        from ia5.reglas import ejecutar_calibrar, ejecutar_rules
        return ejecutar_calibrar() if args.calibrar else ejecutar_rules()
    if args.subcomando == "split":
        from ia5.particion import comando_split
        return comando_split(args)
    if args.subcomando == "reproduce":
        from ia5.reproducir import comando_reproduce
        return comando_reproduce(args)
    if args.subcomando == "predict":
        from ia5.prediccion import comando_predict
        return comando_predict(args)
    if args.subcomando == "figures":
        from ia5.figuras import comando_figures
        return comando_figures(args)
    if args.subcomando == "augment":
        from ia5.aumento import comando_augment
        return comando_augment(args)
    if args.subcomando == "train":
        from ia5.entrenamiento import comando_train
        return comando_train(args)
    if args.subcomando == "evaluate":
        from ia5.evaluacion import comando_evaluate
        return comando_evaluate(args)
    print(f"{args.subcomando}: no implementado", file=sys.stderr)
    return 1
