# Capa API: esquema y respuestas HTTP documentadas para OpenAPI / Swagger UI

from typing import Any
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field


class ErrorRespuestaOut(BaseModel):
    success: bool           = Field(default=False, description="Indica que la operación fue rechazada")
    mensaje: str            = Field(..., description="Explicación clara del problema detectado")
    error:   dict[str, Any] = Field(..., description="Código de clasificación y módulo origen")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "mensaje": "No fue posible completar la operación solicitada",
                "error": {
                    "codigo": "VALIDACION_NEGOCIO",
                    "mensaje": "Detalle claro de la validación aplicada",
                    "detalle": {"modulo": "INVENTARIO"},
                },
            }
        }
    )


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


_R400 = {
    "model": ErrorRespuestaOut,
    "description": "Datos de entrada faltantes, fuera de rango o con una opción no permitida",
}
_R404 = {
    "model": ErrorRespuestaOut,
    "description": "No se encontraron registros para el identificador o filtro consultado",
}
_R409 = {
    "model": ErrorRespuestaOut,
    "description": "Conflicto con una regla del negocio (duplicado, cuarentena, mora, stock o margen insuficiente)",
}
_R503 = {
    "model": ErrorRespuestaOut,
    "description": "Servicio o base de datos temporalmente no disponible (falla controlada)",
}

RESPUESTAS_LECTURA     = {400: _R400, 404: _R404, 503: _R503}
RESPUESTAS_CREACION    = {400: _R400, 409: _R409, 503: _R503}
RESPUESTAS_TRANSACCION = {400: _R400, 404: _R404, 409: _R409, 503: _R503}
RESPUESTAS_ESTANDAR    = RESPUESTAS_TRANSACCION
