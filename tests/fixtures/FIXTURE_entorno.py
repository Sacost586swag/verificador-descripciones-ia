"""FIXTURE: instala la familia de juguete `fam_fixture` en el árbol de datos de un directorio temporal."""
import json
import shutil
from pathlib import Path

AQUI = Path(__file__).parent
FAMILIA, ARCHIVO = "fam_fixture", "fam_fixture_2025"


def instalar_fixture(raiz: Path, familia_id: str = FAMILIA, archivo_id: str = ARCHIVO) -> None:
    for origen, destino in (
        ("FIXTURE_processed.csv", f"data/processed/{familia_id}/{archivo_id}.csv"),
        ("FIXTURE_muestra.csv", f"data/samples/{familia_id}/{archivo_id}_muestra.csv"),
        ("FIXTURE_perfil.json", f"data/profiles/{familia_id}/{archivo_id}.json"),
    ):
        (raiz / destino).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(AQUI / origen, raiz / destino)
    perfil = raiz / f"data/profiles/{familia_id}/{archivo_id}.json"
    datos = json.loads(perfil.read_text(encoding="utf-8"))
    datos.update(familia_id=familia_id, archivo_id=archivo_id)
    perfil.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
