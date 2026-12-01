# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-05: Cotizaciones, Pedidos y Despachos
# Expone HU-009, HU-010, HU-011 y API-021..024 bajo /api/v1
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_ESTANDAR, respuesta_error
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
    responses=RESPUESTAS_ESTANDAR,
)

service = PedidosService(
    repo=pedidos_repository,
    inv_repo=inventario_repository,
    cli_repo=clientes_repository,
    pre_repo=precios_repository,
)


@router.get(
    "/cotizaciones",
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
