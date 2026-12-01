# Punto de entrada compatible con `uvicorn app.main:app` y `uvicorn main:app`
from main import app

__all__ = ["app"]
