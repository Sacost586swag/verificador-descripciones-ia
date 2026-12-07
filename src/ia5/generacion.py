import importlib.metadata as md
import json


def commit_autoddg() -> str | None:
    """Commit de git con el que se instaló AutoDDG; None si no hay metadatos de instalación."""
    try:
        texto = md.distribution("autoddg").read_text("direct_url.json")
    except md.PackageNotFoundError:
        return None
    return json.loads(texto)["vcs_info"]["commit_id"] if texto else None
