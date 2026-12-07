"""`python -m ia5.api`: arranca la API (y `web/dist` si existe) solo en 127.0.0.1."""
import os

import uvicorn


def main() -> None:
    uvicorn.run("ia5.api.app:crear_app", factory=True, host="127.0.0.1", port=int(os.environ.get("IA5_PUERTO", "8000")), log_level="info")


if __name__ == "__main__":
    main()
