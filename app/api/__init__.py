# Capa API: utilidades comunes de respuesta JSON estandarizada de error

from typing import Any
from fastapi.responses import JSONResponse


def respuesta_error(
    status_code: int,
    codigo: str,
    mensaje: str,
    modulo: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "mensaje": mensaje,
            "error": {
                "codigo": codigo,
                "mensaje": mensaje,
                "detalle": {"modulo": modulo},
            },
        },
    )


RESPUESTAS_ESTANDAR = {
    400: {"description": "Parámetros de entrada inválidos o fuera de catálogo PAR-XX"},
    404: {"description": "Recurso o filtro válido sin registros coincidentes"},
    409: {"description": "Conflicto con regla de negocio textil RN-XX"},
    503: {"description": "Servicio interno/externo (AIN/AEX) o persistencia no disponible"},
}
