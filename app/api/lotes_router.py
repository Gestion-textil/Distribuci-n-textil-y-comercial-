# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-03: Lotes, Calidad y Trazabilidad
# Expone endpoints de HU-005, HU-006 y API-011..015 bajo /api/v1/lotes
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_ESTANDAR, respuesta_error
from app.domain.lotes import (
    CalidadLotePatchIn,
    LoteIn,
    LoteOut,
    UbicacionLoteIn,
)
from app.repositories.lotes_repository import lotes_repository
from app.services.lotes_service import (
    ErrorDependenciaLotes,
    ErrorParametrosLotes,
    ErrorRecursoNoEncontradoLotes,
    ErrorReglaNegocioLotes,
    LotesService,
)

router = APIRouter(
    prefix="/api/v1/lotes",
    tags=["MOD-03 · Lotes y Trazabilidad (HU-005, HU-006)"],
    responses=RESPUESTAS_ESTANDAR,
)

service = LotesService(repo=lotes_repository)


@router.post(
    "",
    response_model=LoteOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-005 / API-011] Liquidar mermas y registrar lotes",
    description=(
        "Registra un nuevo lote de proveedor con su referencia, tono, ficha técnica, "
        "merma del día y ubicación física inicial en pasillo/estante (FUN-029..035)."
    ),
)
def registrar_lote(datos: LoteIn, simular_falla: bool = Query(default=False)):
    try:
        return service.registrar_lote(datos, simular_falla=simular_falla)
    except ErrorParametrosLotes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-03")
    except ErrorReglaNegocioLotes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-03")
    except ErrorDependenciaLotes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-03")


@router.put(
    "/{lote_id}/ubicacion",
    response_model=LoteOut,
    summary="[API-013 / API-015] Reubicar lote en pasillo y estantería",
    description="Actualiza la ubicación física de un lote conservando el historial de traslado (RN-13).",
)
def reubicar_lote(lote_id: int, datos: UbicacionLoteIn, simular_falla: bool = Query(default=False)):
    try:
        return service.reubicar_lote(lote_id, datos, simular_falla=simular_falla)
    except ErrorParametrosLotes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-03")
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
    except ErrorReglaNegocioLotes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-03")
    except ErrorDependenciaLotes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-03")


@router.delete(
    "/{lote_id}",
    response_model=LoteOut,
    summary="Eliminar registro de lote",
    description="Elimina un lote textil del repositorio por su ID.",
)
def eliminar_lote(lote_id: int):
    try:
        return service.eliminar_lote(lote_id)
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
