# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-06: Precios, Descuentos y Tarifas Comerciales
# Expone HU-012, HU-013 y API-025..027 bajo /api/v1/precios
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.precios import (
    CalculoPrecioIn,
    DescuentoTarifaPatchIn,
    PrecioOut,
    TarifaIn,
)
from app.repositories.inventario_repository import inventario_repository
from app.repositories.precios_repository import precios_repository
from app.services.precios_service import (
    ErrorDependenciaPrecios,
    ErrorParametrosPrecios,
    ErrorRecursoNoEncontradoPrecios,
    ErrorReglaNegocioPrecios,
    PreciosService,
)

router = APIRouter(
    prefix="/api/v1/precios",
    tags=["MOD-06 · Precios y Tarifas Comerciales (HU-012, HU-013)"],
)

service = PreciosService(
    repo=precios_repository,
    inv_repo=inventario_repository,
)


@router.get(
    "/tarifas",
    responses=RESPUESTAS_LECTURA,
    response_model=PrecioOut,
    summary="[API-025] Consultar catálogo de tarifas por mayor y detal",
    description="Lista las tarifas vigentes con margen real calculado, filtrables por modalidad valores permitidos.",
)
def consultar_tarifas(
    modalidad: Optional[str] = Query(default=None, description="MAYORISTA, DETAL, ESPECIAL o TEMPORADA"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.listar_tarifas(modalidad=modalidad, simular_falla=simular_falla)
    except ErrorParametrosPrecios as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-06")
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
    except ErrorDependenciaPrecios as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-06")


@router.post(
    "/calcular",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PrecioOut,
    summary="[HU-012 / API-026 / API-027] Aplicar precios, descuentos y margen mínimo",
    description=(
        "Calcula precio unitario y total aplicando escalas por volumen, recargo por corte pequeño, "
        "autorización de supervisor para descuentos >10% y validación contra costo real en MOD-01 (AIN-10)."
    ),
)
def calcular_precio(datos: CalculoPrecioIn, simular_falla: bool = Query(default=False)):
    try:
        return service.calcular_y_validar_precio(datos, simular_falla=simular_falla)
    except ErrorParametrosPrecios as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-06")
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
    except ErrorReglaNegocioPrecios as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-06")
    except ErrorDependenciaPrecios as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-06")


@router.post(
    "",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PrecioOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-013] Simular y administrar tarifas comerciales",
    description=(
        "Registra una nueva lista de precios con recargos por transporte/corte pequeño, "
        "bloqueando tarifas a pérdida o inferiores al margen mínimo."
    ),
)
def registrar_tarifa(datos: TarifaIn, simular_falla: bool = Query(default=False)):
    try:
        return service.registrar_tarifa(datos, simular_falla=simular_falla)
    except ErrorParametrosPrecios as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-06")
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
    except ErrorReglaNegocioPrecios as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-06")
    except ErrorDependenciaPrecios as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-06")


@router.get(
    "/{tarifa_id}",
    responses=RESPUESTAS_LECTURA,
    response_model=PrecioOut,
    summary="Obtener tarifa comercial por ID",
    description="Consulta el detalle de una tarifa registrada.",
)
def obtener_tarifa(tarifa_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_tarifa(tarifa_id, simular_falla=simular_falla)
    except ErrorParametrosPrecios as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-06")
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
    except ErrorDependenciaPrecios as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-06")


@router.patch(
    "/{tarifa_id}/descuento",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PrecioOut,
    summary="Actualizar porcentaje de descuento comercial",
    description="Modifica el descuento de una lista validando que conserve el margen mínimo exigido.",
)
def actualizar_descuento(tarifa_id: int, datos: DescuentoTarifaPatchIn):
    try:
        return service.actualizar_descuento_patch(tarifa_id, datos)
    except ErrorParametrosPrecios as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-06")
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
    except ErrorReglaNegocioPrecios as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-06")


@router.delete(
    "/{tarifa_id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PrecioOut,
    summary="Eliminar tarifa comercial",
    description="Elimina una tarifa del catálogo en memoria.",
)
def eliminar_tarifa(tarifa_id: int):
    try:
        return service.eliminar_tarifa(tarifa_id)
    except ErrorRecursoNoEncontradoPrecios as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-06")
