# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-05: Cotizaciones, Pedidos y Despachos
# Historias: HU-009 (FUN-057..063), HU-010 (FUN-064..070), HU-011 (FUN-071..077)
# Reglas RN-20..RN-25 + AIN-01, AIN-02, AIN-03, AIN-04, AIN-05.
# ─────────────────────────────────────────────────────────────

from app.domain.pedidos import (
    PAR_13_MODALIDADES_VENTA,
    PAR_15_ACCIONES_DESPACHO,
    PAR_16_ROLES_PEDIDOS,
    CancelacionPedidoIn,
    CotizacionIn,
    DespachoIn,
    PedidoComercial,
    PedidoIn,
    PedidoOut,
    UrgenciaPedidoPatchIn,
)
from typing import Any, Optional
from app.repositories.clientes_repository import ClientesRepository
from app.repositories.inventario_repository import InventarioRepository
from app.repositories.pedidos_repository import PedidosRepository


class ErrorParametrosPedidos(Exception):
    """400 Bad Request: parámetros comerciales o logísticos inválidos."""


class ErrorRecursoNoEncontradoPedidos(Exception):
    """404 Not Found: cotización, pedido, cliente o tela no encontrada."""


class ErrorReglaNegocioPedidos(Exception):
    """409 Conflict: violación de reglas RN-20..RN-25."""


class ErrorDependenciaPedidos(Exception):
    """503 Service Unavailable: falla en BD o APIs internas AIN-01..05."""


class PedidosService:

    def __init__(
        self,
        repo: PedidosRepository,
        inv_repo: InventarioRepository,
        cli_repo: ClientesRepository,
        pre_repo: Optional[Any] = None,
    ):
        self.repo = repo
        self.inv_repo = inv_repo
        self.cli_repo = cli_repo
        self.pre_repo = pre_repo

    def listar_cotizaciones(self, simular_falla: bool = False) -> PedidoOut:
        try:
            self.repo.verificar_disponibilidad("BD_COTIZACIONES", forzar_falla=simular_falla)
            items = self.repo.obtener_cotizaciones()
        except ConnectionError as exc:
            raise ErrorDependenciaPedidos(str(exc)) from exc

        if not items:
            raise ErrorRecursoNoEncontradoPedidos("No existen cotizaciones registradas")

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={"historia": "HU-009", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-061"], "cotizaciones": [c.to_response() for c in items]},
        )

    def listar_pedidos(self, estado: str | None = None, simular_falla: bool = False) -> PedidoOut:
        try:
            self.repo.verificar_disponibilidad("BD_PEDIDOS", forzar_falla=simular_falla)
            items = self.repo.obtener_pedidos()
            if estado:
                est = estado.strip().upper()
                items = [p for p in items if p.estado == est]
        except ConnectionError as exc:
            raise ErrorDependenciaPedidos(str(exc)) from exc

        if not items:
            raise ErrorRecursoNoEncontradoPedidos("No existen pedidos para el filtro solicitado")

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={"historia": "HU-010", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-066", "FUN-074"], "pedidos": [p.to_response() for p in items]},
        )

    def obtener_estado_pedido(self, pedido_id: int, simular_falla: bool = False) -> PedidoOut:
        if pedido_id <= 0:
            raise ErrorParametrosPedidos("pedido_id debe ser mayor a 0")
        try:
            self.repo.verificar_disponibilidad("BD_PEDIDOS_ESTADO", forzar_falla=simular_falla)
            pedido = self.repo.obtener_pedido_por_id(pedido_id)
        except ConnectionError as exc:
            raise ErrorDependenciaPedidos(str(exc)) from exc

        if not pedido:
            raise ErrorRecursoNoEncontradoPedidos(f"Pedido con id {pedido_id} no encontrado")

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={"historia": "HU-010", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-066"], "pedido": pedido.to_response()},
        )

    # ── HU-009: Gestionar referencias, cupo y cotizaciones ────

    def crear_cotizacion(self, datos: CotizacionIn, simular_falla: bool = False) -> PedidoOut:
        modalidad = datos.modalidad_venta.strip().upper()
        if modalidad not in PAR_13_MODALIDADES_VENTA:
            raise ErrorParametrosPedidos(f"Modalidad inválida. Catálogo PAR-13: {sorted(PAR_13_MODALIDADES_VENTA)}")
        if len(datos.codigo_cotizacion.strip()) < 3 or datos.cliente_id <= 0 or datos.metros_cotizados <= 0 or datos.vigencia_dias <= 0:
            raise ErrorParametrosPedidos("Código de cotización, cliente_id, metros_cotizados (>0) y vigencia_dias (>0) requeridos")
        if datos.rol_usuario.strip().upper() not in PAR_16_ROLES_PEDIDOS:
            raise ErrorParametrosPedidos(f"Rol inválido según PAR-16: {datos.rol_usuario}")

        if self.repo.obtener_cotizacion_por_codigo(datos.codigo_cotizacion):
            raise ErrorReglaNegocioPedidos(f"RN-20: La cotización '{datos.codigo_cotizacion.strip().upper()}' ya existe")

        # RN-21: Modalidad mayorista exige mínimo 50 metros
        if modalidad == "MAYORISTA" and datos.metros_cotizados < 50.0:
            raise ErrorReglaNegocioPedidos("RN-21: Las cotizaciones y pedidos MAYORISTA exigen mínimo 50 metros")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_COTIZACIONES", forzar_falla=simular_falla)
            # AIN-01: ConsultarStockDisponible
            rollo = self.inv_repo.ain_consultar_stock_disponible(datos.codigo_tela)
            if not rollo:
                raise ErrorRecursoNoEncontradoPedidos(f"La tela '{datos.codigo_tela.strip().upper()}' no existe en inventario")
            if not rollo.puede_comprometer(datos.metros_cotizados):
                raise ErrorReglaNegocioPedidos(
                    f"RN-22: La tela '{rollo.codigo_tela}' no cuenta con disponibilidad libre suficiente o está en cuarentena"
                )

            # AIN-02: CalcularPrecioUnitario si no fue suministrado
            precio_aplicado = datos.precio_metro
            if precio_aplicado is None:
                if self.pre_repo is not None:
                    precio_aplicado = self.pre_repo.ain_calcular_precio_unitario(rollo.codigo_tela, modalidad, datos.metros_cotizados)
                else:
                    precio_aplicado = round(rollo.costo_metro * 1.35, 2)
            if not precio_aplicado or precio_aplicado <= 0:
                raise ErrorParametrosPedidos("Precio unitario inválido o no parametrizado para la referencia")

            # AIN-03: ValidarEstadoCredito preliminar del cliente
            subtotal_est = round(datos.metros_cotizados * precio_aplicado, 2)
            flete_est = 0.0 if subtotal_est >= 2_000_000 else 45_000.0
            ok_cred, causal, cliente = self.cli_repo.ain_validar_estado_credito(datos.cliente_id, subtotal_est + flete_est)
            if cliente is None:
                raise ErrorRecursoNoEncontradoPedidos(f"Cliente con id {datos.cliente_id} no encontrado")
            if not ok_cred:
                raise ErrorReglaNegocioPedidos(f"RN-23: Cotización rechazada por cartera ({causal})")

            cot = self.repo.crear_cotizacion(
                codigo_cotizacion = datos.codigo_cotizacion,
                cliente_id        = cliente.id,
                cliente_nombre    = cliente.razon_social,
                codigo_tela       = rollo.codigo_tela,
                modalidad_venta   = modalidad,
                metros_cotizados  = datos.metros_cotizados,
                precio_metro      = precio_aplicado,
                vigencia_dias     = datos.vigencia_dias,
            )
            traza = self.repo.registrar_bitacora("CREAR_COTIZACION", cot.codigo_cotizacion, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaPedidos(str(exc)) from exc

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-009",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-057", "FUN-058", "FUN-059", "FUN-060", "FUN-061", "FUN-062", "FUN-063"],
                "cotizacion": cot.to_response(),
                "paz_y_salvo_cliente": cliente.emitir_paz_y_salvo(),
                "trazabilidad": traza,
            },
        )

    # ── HU-010: Formalizar y controlar pedidos ────────────────

    def formalizar_pedido(self, datos: PedidoIn, simular_falla: bool = False) -> PedidoOut:
        modalidad = datos.modalidad_venta.strip().upper()
        if modalidad not in PAR_13_MODALIDADES_VENTA:
            raise ErrorParametrosPedidos(f"Modalidad inválida según PAR-13: {modalidad}")
        if len(datos.codigo_pedido.strip()) < 3 or len(datos.direccion_despacho.strip()) < 5:
            raise ErrorParametrosPedidos("codigo_pedido (>=3) y direccion_despacho (>=5) son obligatorios")
        if datos.metros_solicitados <= 0 or datos.precio_metro <= 0 or datos.entregas_parciales <= 0:
            raise ErrorParametrosPedidos("metros_solicitados, precio_metro y entregas_parciales deben ser > 0")

        if self.repo.obtener_pedido_por_codigo(datos.codigo_pedido):
            raise ErrorReglaNegocioPedidos(f"RN-20: El código de pedido '{datos.codigo_pedido.strip().upper()}' ya existe")
        if modalidad == "MAYORISTA" and datos.metros_solicitados < 50.0:
            raise ErrorReglaNegocioPedidos("RN-21: Los pedidos MAYORISTA requieren al menos 50 metros")

        snap_ped = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        snap_cli = self.cli_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_PEDIDOS_FORMALIZACION", forzar_falla=simular_falla)
            rollo = self.inv_repo.ain_consultar_stock_disponible(datos.codigo_tela)
            if not rollo:
                raise ErrorRecursoNoEncontradoPedidos(f"La tela '{datos.codigo_tela.strip().upper()}' no existe en inventario")
            if not rollo.puede_comprometer(datos.metros_solicitados):
                raise ErrorReglaNegocioPedidos(
                    f"RN-22: Stock insuficiente o cuarentena activa en '{rollo.codigo_tela}' ({rollo.metros_disponibles}m libres)"
                )

            temp = PedidoComercial(
                0, datos.codigo_pedido, datos.cliente_id, "TEMP", rollo.codigo_tela,
                modalidad, datos.metros_solicitados, datos.precio_metro, datos.direccion_despacho,
                "RESERVADO", datos.urgente, datos.venta_a_credito,
            )
            total_orden = temp.calcular_total()

            if datos.venta_a_credito:
                ok_cred, causal, cliente = self.cli_repo.ain_validar_estado_credito(datos.cliente_id, total_orden)
                if cliente is None:
                    raise ErrorRecursoNoEncontradoPedidos(f"Cliente con id {datos.cliente_id} no encontrado")
                if not ok_cred:
                    raise ErrorReglaNegocioPedidos(f"RN-23: Crédito no autorizado para el pedido ({causal})")
                self.cli_repo.ain_comprometer_cupo(cliente.id, total_orden)
            else:
                cliente = self.cli_repo.obtener_por_id(datos.cliente_id)
                if not cliente:
                    raise ErrorRecursoNoEncontradoPedidos(f"Cliente con id {datos.cliente_id} no encontrado")

            # AIN-04: ReservarTelaPedido en MOD-01
            self.inv_repo.ain_reservar_tela_pedido(rollo.codigo_tela, datos.metros_solicitados, datos.codigo_pedido.strip().upper())

            if datos.cotizacion_origen:
                cot = self.repo.obtener_cotizacion_por_codigo(datos.cotizacion_origen)
                if cot:
                    cot.estado = "CONVERTIDA"

            creado = self.repo.crear_pedido(
                codigo_pedido      = datos.codigo_pedido,
                cliente_id         = cliente.id,
                cliente_nombre     = cliente.razon_social,
                codigo_tela        = rollo.codigo_tela,
                modalidad_venta    = modalidad,
                metros_solicitados = datos.metros_solicitados,
                precio_metro       = datos.precio_metro,
                direccion_despacho = datos.direccion_despacho,
                urgente            = datos.urgente,
                venta_a_credito    = datos.venta_a_credito,
                entregas_parciales = datos.entregas_parciales,
            )
            traza = self.repo.registrar_bitacora("FORMALIZAR_PEDIDO", creado.codigo_pedido, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_ped)
            self.inv_repo.restaurar_snapshot(snap_inv)
            self.cli_repo.restaurar_snapshot(snap_cli)
            raise ErrorDependenciaPedidos(str(exc)) from exc

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-010",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-064", "FUN-065", "FUN-066", "FUN-067", "FUN-068", "FUN-069", "FUN-070"],
                "pedido": creado.to_response(),
                "metros_disponibles_restantes": rollo.metros_disponibles,
                "trazabilidad": traza,
            },
        )

    # ── HU-011: Gestionar despacho y entregas ─────────────────

    def gestionar_despacho(self, datos: DespachoIn, simular_falla: bool = False) -> PedidoOut:
        accion = datos.accion_despacho.strip().upper()
        if accion not in PAR_15_ACCIONES_DESPACHO:
            raise ErrorParametrosPedidos(f"Acción logística inválida. Catálogo PAR-15: {sorted(PAR_15_ACCIONES_DESPACHO)}")
        if accion != "CONSULTAR_PENDIENTES" and datos.pedido_id <= 0:
            raise ErrorParametrosPedidos("pedido_id debe ser mayor a 0")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_DESPACHOS_LOGISTICA", forzar_falla=simular_falla)

            if accion == "CONSULTAR_PENDIENTES":
                pendientes = self.repo.obtener_pedidos_pendientes_despacho()
                if not pendientes:
                    raise ErrorRecursoNoEncontradoPedidos("No existen pedidos pendientes por despachar")
                return PedidoOut(
                    success=True,
                    mensaje="Operación procesada con éxito",
                    data={
                        "historia": "HU-011",
                        "estado": "PROCESADA",
                        "funciones_cubiertas": ["FUN-074"],
                        "pedidos_por_despachar": [p.to_response() for p in pendientes],
                    },
                )

            pedido = self.repo.obtener_pedido_por_id(datos.pedido_id)
            if not pedido:
                raise ErrorRecursoNoEncontradoPedidos(f"Pedido con id {datos.pedido_id} no encontrado")

            # RN-24: No despachar ni modificar pedidos cancelados
            if pedido.estado == "CANCELADO":
                raise ErrorReglaNegocioPedidos(f"RN-24: El pedido '{pedido.codigo_pedido}' se encuentra CANCELADO")

            if accion == "CONFIRMAR_EMPAQUE":
                if not datos.bultos_empacados or datos.bultos_empacados <= 0:
                    raise ErrorParametrosPedidos("bultos_empacados (>0) es obligatorio para CONFIRMAR_EMPAQUE")
                pedido.bultos_empacados = datos.bultos_empacados
                pedido.estado = "EMPACADO"
            elif accion == "ASIGNAR_GUIA":
                if not datos.guia_transporte or len(datos.guia_transporte.strip()) < 4:
                    raise ErrorParametrosPedidos("guia_transporte (>=4 caracteres) es obligatoria para ASIGNAR_GUIA")
                pedido.guia_transporte = datos.guia_transporte.strip().upper()
                pedido.estado = "DESPACHADO"
            elif accion == "CAMBIAR_DIRECCION":
                # RN-25: No cambiar dirección una vez entregado
                if pedido.estado == "ENTREGADO":
                    raise ErrorReglaNegocioPedidos("RN-25: No se puede cambiar la dirección de un pedido ya ENTREGADO")
                if not datos.nueva_direccion or len(datos.nueva_direccion.strip()) < 5:
                    raise ErrorParametrosPedidos("nueva_direccion (>=5 caracteres) es obligatoria")
                pedido.direccion_despacho = datos.nueva_direccion.strip()
            elif accion == "REGISTRAR_ENTREGA":
                if not pedido.guia_transporte:
                    raise ErrorReglaNegocioPedidos("RN-25: No se puede registrar entrega al cliente sin guía de transporte asignada")
                pedido.estado = "ENTREGADO"

            traza = self.repo.registrar_bitacora(f"DESPACHO_{accion}", pedido.codigo_pedido, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaPedidos(str(exc)) from exc

        return PedidoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-011",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-071", "FUN-072", "FUN-073", "FUN-074", "FUN-075", "FUN-076", "FUN-077"],
                "pedido": pedido.to_response(),
                "trazabilidad": traza,
            },
        )

    # ── API-024: Cancelación y liberación de reserva ──────────

    def cancelar_pedido(self, pedido_id: int, datos: CancelacionPedidoIn, simular_falla: bool = False) -> PedidoOut:
        if len(datos.motivo.strip()) < 3:
            raise ErrorParametrosPedidos("El motivo de cancelación es obligatorio")

        snap_ped = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_PEDIDOS_CANCELACION", forzar_falla=simular_falla)
            pedido = self.repo.obtener_pedido_por_id(pedido_id)
            if not pedido:
                raise ErrorRecursoNoEncontradoPedidos(f"Pedido con id {pedido_id} no encontrado")
            if pedido.estado in {"DESPACHADO", "ENTREGADO", "CANCELADO"}:
                raise ErrorReglaNegocioPedidos(f"RN-24: No se puede cancelar un pedido en estado '{pedido.estado}'")

            # AIN-05: LiberarTelaCancelada en MOD-01
            if pedido.tiene_reserva_activa():
                self.inv_repo.ain_liberar_tela_cancelada(pedido.codigo_tela, pedido.metros_solicitados, pedido.codigo_pedido)

            pedido.estado = "CANCELADO"
            traza = self.repo.registrar_bitacora("CANCELAR_PEDIDO", pedido.codigo_pedido, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_ped)
            self.inv_repo.restaurar_snapshot(snap_inv)
            raise ErrorDependenciaPedidos(str(exc)) from exc

        return PedidoOut(
            success=True,
            mensaje="Pedido cancelado y reserva liberada exitosamente",
            data={
                "historia": "HU-010",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-067"],
                "pedido": pedido.to_response(),
                "trazabilidad": traza,
            },
        )

    def actualizar_urgencia_patch(self, pedido_id: int, datos: UrgenciaPedidoPatchIn) -> PedidoOut:
        pedido = self.repo.obtener_pedido_por_id(pedido_id)
        if not pedido:
            raise ErrorRecursoNoEncontradoPedidos(f"Pedido con id {pedido_id} no encontrado")
        pedido.urgente = datos.urgente
        return PedidoOut(
            success=True,
            mensaje="Urgencia del pedido actualizada",
            data={"historia": "HU-010", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-068"], "pedido": pedido.to_response()},
        )

    def eliminar_pedido(self, pedido_id: int) -> PedidoOut:
        pedido = self.repo.obtener_pedido_por_id(pedido_id)
        if not pedido:
            raise ErrorRecursoNoEncontradoPedidos(f"Pedido con id {pedido_id} no encontrado")
        if pedido.tiene_reserva_activa():
            raise ErrorReglaNegocioPedidos("RN-24: Cancele primero el pedido para liberar la tela reservada antes de eliminarlo")
        self.repo.eliminar_pedido(pedido_id)
        return PedidoOut(
            success=True,
            mensaje="Pedido eliminado correctamente",
            data={"historia": "HU-010", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-066"], "id_eliminado": pedido_id},
        )
