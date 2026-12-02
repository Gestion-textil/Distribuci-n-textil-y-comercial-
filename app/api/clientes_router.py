# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-04: Clientes, Perfil Fiscal RUT y Créditos
# Expone endpoints de HU-007, HU-008 y API-016..020 bajo /api/v1/clientes
# ─────────────────────────────────────────────────────────────

from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.clientes import (
    ClienteIn,
    ClienteOut,
    CupoCreditoPutIn,
    EvaluacionCreditoIn,
    MoraPatchIn,
    PerfilFiscalIn,
)
from app.repositories.clientes_repository import clientes_repository
from app.services.clientes_service import (
    ClientesService,
    ErrorDependenciaClientes,
    ErrorParametrosClientes,
    ErrorRecursoNoEncontradoClientes,
    ErrorReglaNegocioClientes,
)

router = APIRouter(
    prefix="/api/v1/clientes",
    tags=["MOD-04 · Clientes y Créditos (HU-007, HU-008)"],
)

service = ClientesService(repo=clientes_repository)


@router.get(
    "",
    responses=RESPUESTAS_LECTURA,
    response_model=ClienteOut,
    summary="Listar clientes comerciales y estado crediticio",
    description="Lista los clientes registrados, su perfil fiscal RUT, cupo disponible y estado de mora.",
)
def listar_clientes(
    solo_mora: bool = Query(default=False, description="Filtrar únicamente clientes en mora"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.listar_clientes(solo_mora=solo_mora, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorDependenciaClientes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-04")


@router.post(
    "",
    responses=RESPUESTAS_CREACION,
    response_model=ClienteOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-007 / API-016] Administrar bodega y registrar clientes",
    description=(
        "Registra un nuevo cliente con datos fiscales RUT, contacto empresarial, "
        "categoría comercial y asignación de cupo de crédito inicial (FUN-043..049)."
    ),
)
def registrar_cliente(datos: ClienteIn, simular_falla: bool = Query(default=False)):
    try:
        return service.registrar_cliente(datos, simular_falla=simular_falla)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorReglaNegocioClientes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-04")
    except ErrorDependenciaClientes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-04")


@router.post(
    "/credito",
    responses=RESPUESTAS_TRANSACCION,
    response_model=ClienteOut,
    summary="[HU-008] Evaluar crédito y condiciones del cliente",
    description=(
        "Evalúa obligaciones vencidas, bloquea o desbloquea clientes por mora/pago, "
        "ajusta cupos, modifica días de plazo y categoriza clientes (FUN-050..056)."
    ),
)
def evaluar_credito_cliente(datos: EvaluacionCreditoIn, simular_falla: bool = Query(default=False)):
    try:
        return service.evaluar_y_gestionar_credito(datos, simular_falla=simular_falla)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorReglaNegocioClientes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-04")
    except ErrorDependenciaClientes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-04")


@router.get(
    "/{cliente_id}/cupo-credito",
    responses=RESPUESTAS_LECTURA,
    response_model=ClienteOut,
    summary="[API-018] Consultar cupo total, usado y disponible",
    description="Obtiene el detalle crediticio y paz y salvo de un cliente específico.",
)
def consultar_cupo_credito(cliente_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_cliente(cliente_id, simular_falla=simular_falla)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorDependenciaClientes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-04")


@router.put(
    "/{cliente_id}/cupo-credito",
    responses=RESPUESTAS_TRANSACCION,
    response_model=ClienteOut,
    summary="[API-019] Asignar o actualizar cupo máximo de crédito",
    description="Actualiza el cupo máximo autorizado y plazo del cliente respetando deuda actual.",
)
def asignar_cupo_credito(cliente_id: int, datos: CupoCreditoPutIn):
    try:
        return service.asignar_cupo_put(cliente_id, datos)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorReglaNegocioClientes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-04")


@router.put(
    "/{cliente_id}/perfil-fiscal",
    responses=RESPUESTAS_TRANSACCION,
    response_model=ClienteOut,
    summary="[API-017] Actualizar perfil fiscal RUT del cliente",
    description="Actualiza NIT, razón social, ciudad y dirección tributaria para facturación electrónica.",
)
def actualizar_perfil_fiscal(cliente_id: int, datos: PerfilFiscalIn):
    try:
        return service.actualizar_perfil_fiscal(cliente_id, datos)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorReglaNegocioClientes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-04")


@router.get(
    "/{cliente_id}/mora",
    responses=RESPUESTAS_LECTURA,
    response_model=ClienteOut,
    summary="[API-020] Verificar estado de mora del cliente",
    description="Consulta si el cliente presenta bloqueo por obligaciones vencidas.",
)
def verificar_mora_cliente(cliente_id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_cliente(cliente_id, simular_falla=simular_falla)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorDependenciaClientes as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-04")


@router.patch(
    "/{cliente_id}/mora",
    responses=RESPUESTAS_TRANSACCION,
    response_model=ClienteOut,
    summary="Bloquear o levantar mora de cliente",
    description="Actualiza puntualmente el estado de mora dejando justificación.",
)
def cambiar_mora_cliente(cliente_id: int, datos: MoraPatchIn):
    try:
        return service.cambiar_mora_patch(cliente_id, datos)
    except ErrorParametrosClientes as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-04")
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")


@router.delete(
    "/{cliente_id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=ClienteOut,
    summary="Eliminar cliente comercial",
    description="Elimina un cliente si no posee saldo comprometido en cartera.",
)
def eliminar_cliente(cliente_id: int):
    try:
        return service.eliminar_cliente(cliente_id)
    except ErrorRecursoNoEncontradoClientes as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-04")
    except ErrorReglaNegocioClientes as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-04")
