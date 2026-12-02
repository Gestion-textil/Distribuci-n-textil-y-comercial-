# ─────────────────────────────────────────────────────────────
# CAPA API — MOD-01: Inventario y Stock Multiformato
# Expone endpoints de HU-001, HU-002 y API-001..005 bajo /api/v1/inventario
# ─────────────────────────────────────────────────────────────

from typing import Optional
from fastapi import APIRouter, Query, status
from app.api import RESPUESTAS_CREACION, RESPUESTAS_LECTURA, RESPUESTAS_TRANSACCION, respuesta_error
from app.domain.inventario import (
    CuarentenaPatchIn,
    ExistenciaIn,
    ExistenciaUpdateIn,
    InventarioOut,
    MovimientoInventarioIn,
)
from app.repositories.inventario_repository import inventario_repository
from app.services.inventario_service import (
    ErrorDependenciaInventario,
    ErrorParametrosInventario,
    ErrorRecursoNoEncontradoInventario,
    ErrorReglaNegocioInventario,
    InventarioService,
)

router = APIRouter(
    prefix="/api/v1/inventario",
    tags=["MOD-01 · Inventario y Stock (HU-001, HU-002)"],
)

service = InventarioService(repo=inventario_repository)


@router.get(
    "/existencias",
    responses=RESPUESTAS_LECTURA,
    response_model=InventarioOut,
    summary="[HU-001] Consultar y controlar existencias multiformato",
    description=(
        "Consulta saldos de rollos cerrados y metraje detallista (FUN-001..007), "
        "permitiendo filtrar por código de tela, categoría textil o stock crítico."
    ),
)
def consultar_existencias(
    codigo_tela: Optional[str] = Query(default=None, description="Filtrar por código exacto de referencia"),
    tipo_tela: Optional[str] = Query(default=None, description="Filtrar por tipo de tela (Lino, Denim, Dril, Seda, Algodón, Poliéster)"),
    solo_criticos: bool = Query(default=False, description="Retornar únicamente referencias en stock crítico"),
    usuario_responsable: str = Query(default="encargado_bodega", description="Usuario que ejecuta la consulta"),
    simular_falla: bool = Query(default=False, description="Simula falla controlada 503 (Caso 5)"),
):
    try:
        return service.consultar_existencias(codigo_tela, tipo_tela, solo_criticos, usuario_responsable, simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.get(
    "/stock",
    responses=RESPUESTAS_LECTURA,
    response_model=InventarioOut,
    summary="[API-001] Consultar disponibilidad puntual de stock",
    description="Consulta existencias disponibles en rollos cerrados y metros por código de tela.",
)
def consultar_stock_puntual(
    codigo_tela: Optional[str] = Query(default=None, description="Código de tela a consultar"),
    simular_falla: bool = Query(default=False),
):
    try:
        return service.consultar_existencias(codigo_tela=codigo_tela, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.get(
    "/alertas-stock-critico",
    responses=RESPUESTAS_LECTURA,
    response_model=InventarioOut,
    summary="[API-005] Listar alertas de stock crítico",
    description="Lista las referencias textiles que alcanzaron o bajaron del umbral mínimo de reposición (FUN-007).",
)
def alertas_stock_critico(simular_falla: bool = Query(default=False)):
    try:
        return service.consultar_existencias(solo_criticos=True, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.post(
    "/existencias",
    responses=RESPUESTAS_CREACION,
    response_model=InventarioOut,
    status_code=status.HTTP_201_CREATED,
    summary="[API-002] Registrar nueva referencia textil en inventario",
    description="Crea una nueva referencia en rollos y metros validando categoría textil, código único y saldo inicial.",
)
def crear_existencia(datos: ExistenciaIn, simular_falla: bool = Query(default=False)):
    try:
        return service.crear_existencia(datos, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorReglaNegocioInventario as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.post(
    "/movimientos",
    responses=RESPUESTAS_TRANSACCION,
    response_model=InventarioOut,
    status_code=status.HTTP_201_CREATED,
    summary="[HU-002] Gestionar movimientos y reservas de inventario",
    description=(
        "Ejecuta ajustes por conteo, entradas por compras, bajas por avería, reservas, "
        "liberaciones y devoluciones registrando trazabilidad en Kardex (FUN-008..014)."
    ),
)
def registrar_movimiento(datos: MovimientoInventarioIn, simular_falla: bool = Query(default=False)):
    try:
        return service.registrar_movimiento(datos, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorReglaNegocioInventario as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.get(
    "/existencias/{id}",
    responses=RESPUESTAS_LECTURA,
    response_model=InventarioOut,
    summary="Consultar existencia textil por ID",
    description="Obtiene los datos detallados de una referencia de inventario por identificador.",
)
def obtener_existencia(id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.obtener_por_id(id, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.put(
    "/existencias/{id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=InventarioOut,
    summary="Actualizar referencia de inventario completa",
    description="Reemplaza los atributos operativos y de costos de una existencia textil.",
)
def actualizar_existencia(id: int, datos: ExistenciaUpdateIn, simular_falla: bool = Query(default=False)):
    try:
        return service.actualizar_existencia(id, datos, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorReglaNegocioInventario as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.patch(
    "/existencias/{id}/cuarentena",
    responses=RESPUESTAS_TRANSACCION,
    response_model=InventarioOut,
    summary="[API-004] Bloquear o desbloquear tela en cuarentena",
    description="Cambia el estado de cuarentena de calidad dejando evidencia auditable en Kardex (FUN-005/006).",
)
def cambiar_cuarentena(id: int, datos: CuarentenaPatchIn, simular_falla: bool = Query(default=False)):
    try:
        return service.cambiar_cuarentena(id, datos, simular_falla=simular_falla)
    except ErrorParametrosInventario as e:
        return respuesta_error(status.HTTP_400_BAD_REQUEST, "PARAMETROS_INVALIDOS", str(e), "MOD-01")
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")


@router.delete(
    "/existencias/{id}",
    responses=RESPUESTAS_TRANSACCION,
    response_model=InventarioOut,
    summary="Eliminar referencia de inventario",
    description="Elimina un registro de inventario verificando que no posea metraje reservado activo.",
)
def eliminar_existencia(id: int, simular_falla: bool = Query(default=False)):
    try:
        return service.eliminar_existencia(id, simular_falla=simular_falla)
    except ErrorRecursoNoEncontradoInventario as e:
        return respuesta_error(status.HTTP_404_NOT_FOUND, "RECURSO_NO_ENCONTRADO", str(e), "MOD-01")
    except ErrorReglaNegocioInventario as e:
        return respuesta_error(status.HTTP_409_CONFLICT, "VALIDACION_NEGOCIO", str(e), "MOD-01")
    except ErrorDependenciaInventario as e:
        return respuesta_error(status.HTTP_503_SERVICE_UNAVAILABLE, "DEPENDENCIA_NO_DISPONIBLE", str(e), "MOD-01")
