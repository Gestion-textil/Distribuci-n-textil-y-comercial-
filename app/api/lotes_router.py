# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-03: Lotes, Calidad y Trazabilidad
# Expone endpoints de HU-005, HU-006 y API-011..015 bajo /api/v1/lotes
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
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
)

service = LotesService(repo=lotes_repository)


@router.post(
    "",
    responses=RESPUESTAS_TRANSACCION,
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


@router.get(
    "/trazabilidad",
    responses=RESPUESTAS_LECTURA,
    response_model=LoteOut,
    summary="[HU-006] Trazar lotes y controlar ubicaciones",
    description=(
        "Rastrea lotes por código, detecta lotes estancados (>120 días), verifica tono, "
        "certificados de calidad e historial de traslados entre estanterías (FUN-036..042)."
    ),
)
def consultar_trazabilidad(
    codigo_lote: Optional[str] = Query(default=None, description="Filtrar por código de lote"),
    solo_estancados: bool = Query(default=False, description="Retornar solo lotes estancados (>120 días)"),
    usuario_responsable: str = Query(default="analista_calidad"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.consultar_trazabilidad(codigo_lote, solo_estancados, True, usuario_responsable, simular_falla)
    except ErrorParametrosLotes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-03")
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
    except ErrorDependenciaLotes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-03")


@router.get(
    "/fifo",
    responses=RESPUESTAS_LECTURA,
    response_model=LoteOut,
    summary="[API-014] Consultar antigüedad de lotes bajo política FIFO",
    description="Retorna los lotes ordenados de mayor a menor antigüedad para priorizar su salida.",
)
def consultar_fifo(simular_falla: bool = Query(default=False)):
    try:
        return service.consultar_trazabilidad(orden_fifo=True, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
    except ErrorDependenciaLotes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-03")


@router.get(
    "/{lote_id}/trazabilidad",
    responses=RESPUESTAS_LECTURA,
    response_model=LoteOut,
    summary="[API-012] Consultar trazabilidad individual de un lote",
    description="Obtiene el detalle de ubicación, ficha técnica y traslados de un lote por ID.",
)
def obtener_trazabilidad_lote(lote_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_lote_por_id(lote_id, simular_falla=simular_falla)
    except ErrorParametrosLotes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-03")
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
    except ErrorDependenciaLotes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-03")


@router.put(
    "/{lote_id}/ubicacion",
    responses=RESPUESTAS_TRANSACCION,
    response_model=LoteOut,
    summary="[API-013 / API-015] Reubicar lote en pasillo y estantería",
    description="Actualiza la ubicación física de un lote conservando el historial de traslado.",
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


@router.patch(
    "/{lote_id}/calidad",
    responses=RESPUESTAS_TRANSACCION,
    response_model=LoteOut,
    summary="Actualizar dictamen de calidad del lote (FUN-038/042)",
    description="Permite bloquear un lote por defecto textil o registrar aprobación de calidad.",
)
def actualizar_calidad_lote(lote_id: int, datos: CalidadLotePatchIn):
    try:
        return service.actualizar_calidad(lote_id, datos)
    except ErrorParametrosLotes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-03")
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
    except ErrorReglaNegocioLotes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-03")


@router.delete(
    "/{lote_id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=LoteOut,
    summary="Eliminar registro de lote",
    description="Elimina un lote textil del repositorio por su ID.",
)
def eliminar_lote(lote_id: int):
    try:
        return service.eliminar_lote(lote_id)
    except ErrorRecursoNoEncontradoLotes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-03")
