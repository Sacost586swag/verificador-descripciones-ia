import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api")
RUTA = Path("reports/metrics.json")


@router.get("/metricas")
def metricas():
    """Contenido de reports/metrics.json tal cual. Sin el archivo no hay valores de relleno: 404 con el comando que lo genera."""
    if not RUTA.exists():
        raise HTTPException(404, "Aún no hay métricas. Se generan con `python -m ia5 evaluate` una vez anotadas las descripciones.")
    try:
        return json.loads(RUTA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise HTTPException(500, "reports/metrics.json no se pudo leer; vuelva a ejecutar `python -m ia5 evaluate`.") from None
