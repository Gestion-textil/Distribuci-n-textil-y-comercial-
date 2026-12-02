# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-07: Facturación Electrónica y Cartera
# Expone HU-014, HU-015 y API-028..030 bajo /api/v1
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.facturacion import (
    DocumentoElectronicoIn,
    EstadoDianPatchIn,
    FacturacionOut,
    MovimientoCarteraIn,
)
from app.repositories.clientes_repository import clientes_repository
from app.repositories.facturacion_repository import facturacion_repository
from app.repositories.inventario_repository import inventario_repository
from app.repositories.pedidos_repository import pedidos_repository
from app.services.facturacion_service import (
    ErrorDependenciaFacturacion,
    ErrorParametrosFacturacion,
    ErrorRecursoNoEncontradoFacturacion,
    ErrorReglaNegocioFacturacion,
    FacturacionService,
)

router = APIRouter(
    prefix="/api/v1",
    tags=["MOD-07 · Facturación Electrónica y Cartera (HU-014, HU-015)"],
)

service = FacturacionService(
    repo=facturacion_repository,
    cli_repo=clientes_repository,
    ped_repo=pedidos_repository,
    inv_repo=inventario_repository,
)


@router.get(
    "/facturacion/documentos",
    responses=RESPUESTAS_LECTURA,
    response_model=FacturacionOut,
    summary="Consultar documentos electrónicos y consolidado de impuestos",
    description="Lista facturas y notas electrónicas junto con el IVA consolidado y saldo total de cartera.",
)
def listar_documentos(
    solo_pendientes: bool = Query(default=False, description="Filtrar solo documentos con saldo por cobrar"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.listar_documentos(solo_pendientes_cobro=solo_pendientes, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorDependenciaFacturacion as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-07")


@router.post(
    "/facturacion/documentos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FacturacionOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-014 / API-028 / API-029] Emitir y transmitir documentos electrónicos",
    description=(
        "Genera Factura Electrónica, Nota Crédito o Nota Débito en formato XML, consulta datos fiscales (AIN-07) "
        "y pedido (AIN-06), transmite ante AEX DIAN obteniendo CUFE, y descarga o reintegra Kardex (AIN-08/09)."
    ),
)
def emitir_documento(datos: DocumentoElectronicoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.emitir_documento(datos, simular_falla=simular_falla)
    except ErrorParametrosFacturacion as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-07")
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorReglaNegocioFacturacion as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-07")
    except ErrorDependenciaFacturacion as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-07")


@router.post(
    "/cartera/movimientos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FacturacionOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-015 / API-030] Liquidar impuestos, pagos y estados de cuenta",
    description=(
        "Registra pagos totales de contado o abonos parciales a crédito, actualiza el estado de cuenta, "
        "notifica por correo y libera automáticamente el cupo disponible del cliente en MOD-04 (AIN-11)."
    ),
)
def registrar_pago_cartera(datos: MovimientoCarteraIn, simular_falla: bool = Query(default=False)):
    try:
        return service.registrar_movimiento_cartera(datos, simular_falla=simular_falla)
    except ErrorParametrosFacturacion as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-07")
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorReglaNegocioFacturacion as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-07")
    except ErrorDependenciaFacturacion as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-07")


@router.get(
    "/cartera/estados-cuenta",
    responses=RESPUESTAS_LECTURA,
    response_model=FacturacionOut,
    summary="Generar estado de cuenta con saldos pendientes (FUN-104)",
    description="Retorna los documentos electrónicos con saldo pendiente de cobro.",
)
def consultar_estados_cuenta(simular_falla: bool = Query(default=False)):
    try:
        return service.listar_documentos(solo_pendientes_cobro=True, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorDependenciaFacturacion as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-07")


@router.get(
    "/facturacion/documentos/{doc_id}",
    responses=RESPUESTAS_LECTURA,
    response_model=FacturacionOut,
    summary="Obtener documento electrónico por ID",
    description="Consulta CUFE, impuestos, XML y saldo de un documento electrónico.",
)
def obtener_documento(doc_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_documento(doc_id, simular_falla=simular_falla)
    except ErrorParametrosFacturacion as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-07")
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorDependenciaFacturacion as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-07")


@router.patch(
    "/facturacion/documentos/{doc_id}/estado-dian",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FacturacionOut,
    summary="Actualizar o retransmitir estado DIAN (FUN-096)",
    description="Actualiza el estado de validación fiscal de un documento electrónico.",
)
def actualizar_estado_dian(doc_id: int, datos: EstadoDianPatchIn):
    try:
        return service.actualizar_estado_dian_patch(doc_id, datos)
    except ErrorParametrosFacturacion as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-07")
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")


@router.delete(
    "/facturacion/documentos/{doc_id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=FacturacionOut,
    summary="Eliminar documento electrónico",
    description="Elimina un documento electrónico siempre que no posea abonos aplicados.",
)
def eliminar_documento(doc_id: int):
    try:
        return service.eliminar_documento(doc_id)
    except ErrorRecursoNoEncontradoFacturacion as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-07")
    except ErrorReglaNegocioFacturacion as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-07")
