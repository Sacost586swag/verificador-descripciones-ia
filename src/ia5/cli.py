import argparse
import sys

SUBCOMANDOS = (
    "download", "normalize", "profile", "generate", "rules", "annotation-sheet",
    "merge-annotations", "features", "split", "augment", "train", "evaluate",
    "figures", "predict", "reproduce",
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia5")
    sub = parser.add_subparsers(dest="subcomando", required=True)
    for nombre in SUBCOMANDOS:
        sub.add_parser(nombre)
    args = parser.parse_args(argv)
    print(f"{args.subcomando}: no implementado", file=sys.stderr)
    return 1
