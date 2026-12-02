# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-02: Fraccionamiento, Cortes y Mermas
# Expone endpoints de HU-003, HU-004 y API-006..010 bajo /api/v1/fraccionamientos
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.fraccionamiento import (
    AutorizacionMermaPatchIn,
    ControlCorteIn,
    FraccionamientoIn,
    FraccionamientoOut,
    ReversionCorteIn,
)
from app.repositories.fraccionamiento_repository import fraccionamiento_repository
from app.repositories.inventario_repository import inventario_repository
from app.services.fraccionamiento_service import (
    ErrorDependenciaFraccionamiento,
    ErrorParametrosFraccionamiento,
    ErrorRecursoNoEncontradoFraccionamiento,
    ErrorReglaNegocioFraccionamiento,
    FraccionamientoService,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["MOD-02 · Fraccionamiento y Cortes (HU-003, HU-004)"],
)

service = FraccionamientoService(
    repo=fraccionamiento_repository,
    inv_repo=inventario_repository,
)


@router.get(
    "/fraccionamientos",
    responses=RESPUESTAS_LECTURA,
    response_model=FraccionamientoOut,
    summary="Consultar historial general de cortes y retazos",
    description="Lista los cortes efectuados, sus etiquetas de retazo, mermas y porcentajes de rendimiento.",
)
def listar_fraccionamientos(
    rollo_id: Optional[int] = Query(default=None, description="Filtrar cortes por ID de rollo"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.listar_cortes(rollo_id=rollo_id, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.post(
    "/fraccionamientos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FraccionamientoOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-003] Alertar reposición y ejecutar fraccionamiento",
    description=(
        "Fracciona un rollo a metraje, calcula la merma, asigna etiqueta de retazo, "
        "actualiza Kardex en MOD-01 (AIN-12) y emite alerta de compra fabril si entra en stock crítico."
    ),
)
def ejecutar_fraccionamiento(datos: FraccionamientoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.ejecutar_fraccionamiento(datos, simular_falla=simular_falla)
    except ErrorParametrosFraccionamiento as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-02")
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorReglaNegocioFraccionamiento as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.post(
    "/fraccionamientos/control",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FraccionamientoOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-004] Controlar saldos, muestras y rendimiento de cortes",
    description=(
        "Registra cortes de muestra comercial (máx 3m), unión de sobrantes, "
        "desperdicio por cortador y autorización de merma alta (FUN-022..028)."
    ),
)
def controlar_cortes(datos: ControlCorteIn, simular_falla: bool = Query(default=False)):
    try:
        return service.controlar_saldos_y_muestras(datos, simular_falla=simular_falla)
    except ErrorParametrosFraccionamiento as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-02")
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorReglaNegocioFraccionamiento as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.post(
    "/fraccionamiento/reversiones",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FraccionamientoOut,
    summary="[API-007] Revertir corte y restituir metraje al rollo",
    description="Anula un corte no concretado y reintegra automáticamente los metros al rollo en MOD-01.",
)
def revertir_corte(datos: ReversionCorteIn, simular_falla: bool = Query(default=False)):
    try:
        return service.revertir_corte(datos, simular_falla=simular_falla)
    except ErrorParametrosFraccionamiento as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-02")
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorReglaNegocioFraccionamiento as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.get(
    "/fraccionamiento/rollos/{rollo_id}/cortes",
    responses=RESPUESTAS_LECTURA,
    response_model=FraccionamientoOut,
    summary="[API-009] Consultar historial de cortes por rollo",
    description="Devuelve todos los cortes, mermas y retazos asociados a un rollo específico.",
)
def historial_cortes_por_rollo(rollo_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.listar_cortes(rollo_id=rollo_id, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.get(
    "/fraccionamientos/{id}",
    responses=RESPUESTAS_LECTURA,
    response_model=FraccionamientoOut,
    summary="Obtener detalle de un corte por ID",
    description="Retorna los indicadores de rendimiento, etiqueta de retazo y saldo de un corte.",
)
def obtener_corte(id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_corte(id, simular_falla=simular_falla)
    except ErrorParametrosFraccionamiento as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-02")
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
    except ErrorDependenciaFraccionamiento as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-02")


@router.patch(
    "/fraccionamientos/{id}/autorizar-merma",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FraccionamientoOut,
    summary="Autorizar corte con merma alta (FUN-028)",
    description="Permite al supervisor registrar firma de autorización sobre un corte.",
)
def autorizar_merma(id: int, datos: AutorizacionMermaPatchIn):
    try:
        return service.autorizar_merma_patch(id, datos)
    except ErrorParametrosFraccionamiento as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-02")
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")


@router.delete(
    "/fraccionamientos/{id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FraccionamientoOut,
    summary="Eliminar registro de corte",
    description="Elimina un registro de corte del repositorio en memoria.",
)
def eliminar_corte(id: int):
    try:
        return service.eliminar_corte(id)
    except ErrorRecursoNoEncontradoFraccionamiento as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-02")
