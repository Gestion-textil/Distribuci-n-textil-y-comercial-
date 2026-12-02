# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-05: Cotizaciones, Pedidos y Despachos
# Expone HU-009, HU-010, HU-011 y API-021..024 bajo /api/v1
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.pedidos import (
    CancelacionPedidoIn,
    CotizacionIn,
    DespachoIn,
    PedidoIn,
    PedidoOut,
    UrgenciaPedidoPatchIn,
)
from app.repositories.clientes_repository import clientes_repository
from app.repositories.inventario_repository import inventario_repository
from app.repositories.pedidos_repository import pedidos_repository

try:
    from app.repositories.precios_repository import precios_repository
except ImportError:  # pragma: no cover - antes de incorporar MOD-06
    precios_repository = None
from app.services.pedidos_service import (
    ErrorDependenciaPedidos,
    ErrorParametrosPedidos,
    ErrorRecursoNoEncontradoPedidos,
    ErrorReglaNegocioPedidos,
    PedidosService,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["MOD-05 · Cotizaciones, Pedidos y Despachos (HU-009..011)"],
)

service = PedidosService(
    repo=pedidos_repository,
    inv_repo=inventario_repository,
    cli_repo=clientes_repository,
    pre_repo=precios_repository,
)


@router.get(
    "/cotizaciones",
    responses=RESPUESTAS_LECTURA,
    response_model=PedidoOut,
    summary="Listar cotizaciones comerciales",
    description="Retorna las cotizaciones vigentes y convertidas.",
)
def listar_cotizaciones(simular_falla: bool = Query(default=False)):
    try:
        return service.listar_cotizaciones(simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.post(
    "/cotizaciones",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-009 / API-021] Gestionar referencias, cupo y cotizaciones",
    description=(
        "Valida existencias disponibles (AIN-01), calcula tarifa aplicable (AIN-02), "
        "verifica cupo y mora del cliente (AIN-03) y genera la cotización con flete (FUN-057..063)."
    ),
)
def crear_cotizacion(datos: CotizacionIn, simular_falla: bool = Query(default=False)):
    try:
        return service.crear_cotizacion(datos, simular_falla=simular_falla)
    except ErrorParametrosPedidos as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-05")
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorReglaNegocioPedidos as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.get(
    "/pedidos",
    responses=RESPUESTAS_LECTURA,
    response_model=PedidoOut,
    summary="Listar pedidos comerciales",
    description="Consulta pedidos con filtro opcional por estado (RESERVADO, EN_ALISTAMIENTO, DESPACHADO, etc.).",
)
def listar_pedidos(
    estado: Optional[str] = Query(default=None, description="Filtrar por estado (COTIZADO, RESERVADO, EN_ALISTAMIENTO, EMPACADO, DESPACHADO, ENTREGADO, CANCELADO)"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.listar_pedidos(estado=estado, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.post(
    "/pedidos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-010 / API-022] Formalizar y controlar pedidos",
    description=(
        "Formaliza una orden de compra, valida cupo crediticio (AIN-03) y "
        "reserva automáticamente la tela en bodega (AIN-04) (FUN-064..070)."
    ),
)
def formalizar_pedido(datos: PedidoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.formalizar_pedido(datos, simular_falla=simular_falla)
    except ErrorParametrosPedidos as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-05")
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorReglaNegocioPedidos as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.post(
    "/pedidos/despachos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    summary="[HU-011] Gestionar despacho y entregas",
    description=(
        "Confirma empaque de bultos, asigna guía de transportadora, actualiza dirección "
        "de despacho, consulta pendientes y registra entrega final al cliente (FUN-071..077)."
    ),
)
def gestionar_despacho(datos: DespachoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.gestionar_despacho(datos, simular_falla=simular_falla)
    except ErrorParametrosPedidos as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-05")
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorReglaNegocioPedidos as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.get(
    "/pedidos/{pedido_id}/estado",
    responses=RESPUESTAS_LECTURA,
    response_model=PedidoOut,
    summary="[API-023] Consultar estado y seguimiento de un pedido",
    description="Obtiene estado actual, guía de transporte, flete y reserva de un pedido.",
)
def consultar_estado_pedido(pedido_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_estado_pedido(pedido_id, simular_falla=simular_falla)
    except ErrorParametrosPedidos as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-05")
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.post(
    "/pedidos/{pedido_id}/cancelacion",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    summary="[API-024] Cancelar pedido y liberar tela reservada",
    description="Cancela un pedido antes de su despacho y ejecuta AIN-05 para restituir el metraje libre.",
)
def cancelar_pedido(pedido_id: int, datos: CancelacionPedidoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.cancelar_pedido(pedido_id, datos, simular_falla=simular_falla)
    except ErrorParametrosPedidos as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-05")
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorReglaNegocioPedidos as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-05")
    except ErrorDependenciaPedidos as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-05")


@router.patch(
    "/pedidos/{pedido_id}/urgencia",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    summary="Asignar urgencia al pedido (FUN-068)",
    description="Marca o desmarca atención prioritaria en bodega.",
)
def actualizar_urgencia(pedido_id: int, datos: UrgenciaPedidoPatchIn):
    try:
        return service.actualizar_urgencia_patch(pedido_id, datos)
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")


@router.delete(
    "/pedidos/{pedido_id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=PedidoOut,
    summary="Eliminar registro de pedido",
    description="Elimina un pedido siempre que no mantenga tela reservada activa.",
)
def eliminar_pedido(pedido_id: int):
    try:
        return service.eliminar_pedido(pedido_id)
    except ErrorRecursoNoEncontradoPedidos as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-05")
    except ErrorReglaNegocioPedidos as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-05")
