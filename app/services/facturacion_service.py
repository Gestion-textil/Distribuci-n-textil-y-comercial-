# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-07: Facturación Electrónica y Cartera
# Historias: HU-014 (FUN-092..098) y HU-015 (FUN-099..105)
# Reglas RN-31..RN-36 + AIN-06, AIN-07, AIN-08, AIN-09, AIN-11 + AEX DIAN.
# ─────────────────────────────────────────────────────────────

from app.domain.facturacion import (
    PAR_20_TIPOS_DOCUMENTO,
    PAR_21_ESTADOS_DIAN,
    PAR_22_MEDIOS_PAGO,
    PAR_23_ROLES_FACTURACION,
    DocumentoElectronicoIn,
    EstadoDianPatchIn,
    FacturacionOut,
    MovimientoCarteraIn,
)
from app.repositories.clientes_repository import ClientesRepository
from app.repositories.facturacion_repository import FacturacionRepository
from app.repositories.inventario_repository import InventarioRepository
from app.repositories.pedidos_repository import PedidosRepository


class ErrorParametrosFacturacion(Exception):
    """400 Bad Request: parámetros tributarios o de pago inválidos."""


class ErrorRecursoNoEncontradoFacturacion(Exception):
    """404 Not Found: factura, pedido o cliente no encontrado."""


class ErrorReglaNegocioFacturacion(Exception):
    """409 Conflict: violación de reglas fiscales o de cartera RN-31..RN-36."""


class ErrorDependenciaFacturacion(Exception):
    """503 Service Unavailable: indisponibilidad en AEX DIAN o repositorios AIN."""


class FacturacionService:

    def __init__(
        self,
        repo: FacturacionRepository,
        cli_repo: ClientesRepository,
        ped_repo: PedidosRepository,
        inv_repo: InventarioRepository,
    ):
        self.repo = repo
        self.cli_repo = cli_repo
        self.ped_repo = ped_repo
        self.inv_repo = inv_repo

    def listar_documentos(self, solo_pendientes_cobro: bool = False, simular_falla: bool = False) -> FacturacionOut:
        try:
            self.repo.verificar_disponibilidad("BD_FACTURACION", forzar_falla=simular_falla)
            docs = self.repo.obtener_pendientes_cobro() if solo_pendientes_cobro else self.repo.obtener_todos()
        except ConnectionError as exc:
            raise ErrorDependenciaFacturacion(str(exc)) from exc

        if not docs:
            raise ErrorRecursoNoEncontradoFacturacion("No existen documentos electrónicos para el criterio solicitado")

        total_iva_dia = round(sum(d.calcular_iva() for d in docs), 2)
        total_cartera = round(sum(d.calcular_saldo_pendiente() for d in docs), 2)
        return FacturacionOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-015",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-101", "FUN-104"],
                "consolidado_iva": total_iva_dia,
                "saldo_total_cartera": total_cartera,
                "documentos": [d.to_response() for d in docs],
            },
        )

    def obtener_documento(self, doc_id: int, simular_falla: bool = False) -> FacturacionOut:
        if doc_id <= 0:
            raise ErrorParametrosFacturacion("doc_id debe ser mayor a 0")
        try:
            self.repo.verificar_disponibilidad("BD_FACTURACION_DETALLE", forzar_falla=simular_falla)
            doc = self.repo.obtener_por_id(doc_id)
        except ConnectionError as exc:
            raise ErrorDependenciaFacturacion(str(exc)) from exc

        if not doc:
            raise ErrorRecursoNoEncontradoFacturacion(f"Documento electrónico con id {doc_id} no encontrado")

        return FacturacionOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={"historia": "HU-014", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-093"], "documento": doc.to_response()},
        )

    # ── HU-014: Emitir y transmitir documentos electrónicos ───

    def emitir_documento(self, datos: DocumentoElectronicoIn, simular_falla: bool = False) -> FacturacionOut:
        tipo = datos.tipo_documento.strip().upper()
        if tipo not in PAR_20_TIPOS_DOCUMENTO:
            raise ErrorParametrosFacturacion(f"Tipo de documento inválido. Catálogo PAR-20: {sorted(PAR_20_TIPOS_DOCUMENTO)}")
        if len(datos.numero_documento.strip()) < 4 or datos.cliente_id <= 0 or datos.metros_facturados < 0:
            raise ErrorParametrosFacturacion("numero_documento (>=4), cliente_id (>0) y metros_facturados (>=0) requeridos")
        if tipo in {"NOTA_CREDITO", "NOTA_DEBITO"} and (not datos.motivo_nota or len(datos.motivo_nota.strip()) < 3):
            raise ErrorParametrosFacturacion("motivo_nota es obligatorio para emitir Notas Crédito o Débito")
        if datos.rol_usuario.strip().upper() not in PAR_23_ROLES_FACTURACION:
            raise ErrorParametrosFacturacion(f"Rol inválido según PAR-23: {datos.rol_usuario}")

        # RN-31: Consecutivo electrónico único
        if self.repo.obtener_por_numero(datos.numero_documento):
            raise ErrorReglaNegocioFacturacion(f"RN-31: El documento '{datos.numero_documento.strip().upper()}' ya fue emitido")

        snap_fac = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        try:
            # AIN-07: ObtenerDatosFiscales desde MOD-04
            fiscales = self.cli_repo.ain_obtener_datos_fiscales(datos.cliente_id)
            if not fiscales:
                raise ErrorRecursoNoEncontradoFacturacion(f"Cliente con id {datos.cliente_id} no encontrado en MOD-04")

            subtotal = datos.subtotal_gravable
            codigo_tela = datos.codigo_tela
            metros = datos.metros_facturados

            # AIN-06: ConsultarDetallePedido desde MOD-05 si se asocia pedido
            if datos.pedido_id is not None:
                pedido = self.ped_repo.ain_consultar_detalle_pedido(datos.pedido_id)
                if not pedido:
                    raise ErrorRecursoNoEncontradoFacturacion(f"Pedido con id {datos.pedido_id} no encontrado en MOD-05")
                if pedido.estado == "CANCELADO":
                    raise ErrorReglaNegocioFacturacion("RN-32: No se puede facturar un pedido en estado CANCELADO")
                subtotal = subtotal if subtotal is not None else pedido.calcular_subtotal()
                codigo_tela = codigo_tela or pedido.codigo_tela
                metros = metros if metros > 0 else pedido.metros_solicitados

            if subtotal is None or subtotal <= 0:
                raise ErrorParametrosFacturacion("subtotal_gravable debe ser mayor a 0")

            # AEX-01: Transmitir a pasarela DIAN (soporta falla controlada 503)
            acuse_dian = self.repo.aex_transmitir_dian(datos.numero_documento.strip().upper(), forzar_falla=simular_falla)

            # AIN-08 / AIN-09: Movimiento definitivo en Kardex MOD-01
            if codigo_tela and metros > 0:
                if tipo == "FACTURA_ELECTRONICA":
                    self.inv_repo.ain_descargar_kardex_definitivo(codigo_tela, metros, datos.numero_documento.strip().upper())
                elif tipo == "NOTA_CREDITO":
                    self.inv_repo.ain_reintegrar_por_nota_credito(codigo_tela, metros, datos.numero_documento.strip().upper())

            creado = self.repo.crear_documento(
                numero_documento     = datos.numero_documento,
                tipo_documento       = tipo,
                cliente_id           = fiscales["cliente_id"],
                nit_cliente          = fiscales["nit"],
                cliente_nombre       = fiscales["razon_social"],
                ciudad_fiscal        = fiscales["ciudad"],
                subtotal_gravable    = subtotal,
                valor_abonado        = 0.0,
                exento_iva           = datos.exento_iva,
                aplica_ica_municipal = datos.aplica_ica_municipal,
                estado_dian          = acuse_dian["estado_transmision"],
                pedido_id            = datos.pedido_id,
                codigo_tela          = codigo_tela,
                metros_facturados    = metros,
            )
            traza = self.repo.registrar_bitacora(f"EMITIR_{tipo}", creado.numero_documento, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_fac)
            self.inv_repo.restaurar_snapshot(snap_inv)
            raise ErrorDependenciaFacturacion(str(exc)) from exc

        return FacturacionOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-014",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-092", "FUN-093", "FUN-094", "FUN-095", "FUN-096", "FUN-097", "FUN-098"],
                "documento": creado.to_response(),
                "acuse_dian": acuse_dian,
                "trazabilidad": traza,
            },
        )

    # ── HU-015: Liquidar impuestos, pagos y estados de cuenta ─

    def registrar_movimiento_cartera(self, datos: MovimientoCarteraIn, simular_falla: bool = False) -> FacturacionOut:
        medio = datos.medio_pago.strip().upper()
        if medio not in PAR_22_MEDIOS_PAGO:
            raise ErrorParametrosFacturacion(f"Medio de pago inválido. Catálogo PAR-22: {sorted(PAR_22_MEDIOS_PAGO)}")
        if datos.documento_id <= 0 or datos.valor_pago <= 0 or "@" not in datos.correo_notificacion:
            raise ErrorParametrosFacturacion("documento_id (>0), valor_pago (>0) y correo_notificacion válido son obligatorios")
        if datos.rol_usuario.strip().upper() not in PAR_23_ROLES_FACTURACION:
            raise ErrorParametrosFacturacion(f"Rol inválido según PAR-23: {datos.rol_usuario}")

        snap_fac = self.repo.crear_snapshot()
        snap_cli = self.cli_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_CARTERA_PAGOS", forzar_falla=simular_falla)
            doc = self.repo.obtener_por_id(datos.documento_id)
            if not doc:
                raise ErrorRecursoNoEncontradoFacturacion(f"Documento electrónico con id {datos.documento_id} no encontrado")

            # RN-33: No aplicar pagos sobre documentos rechazados por la DIAN
            if doc.estado_dian == "RECHAZADA":
                raise ErrorReglaNegocioFacturacion("RN-33: No se pueden aplicar pagos sobre una factura RECHAZADA por la DIAN")

            # RN-34: No aplicar pagos sobre Notas Crédito
            if doc.tipo_documento == "NOTA_CREDITO":
                raise ErrorReglaNegocioFacturacion("RN-34: Las Notas Crédito no admiten recaudos de pago")

            saldo_actual = doc.calcular_saldo_pendiente()
            # RN-35: Factura ya cancelada en su totalidad
            if saldo_actual <= 0:
                raise ErrorReglaNegocioFacturacion(f"RN-35: La factura '{doc.numero_documento}' ya se encuentra totalmente pagada")

            # RN-36: El abono o pago no puede superar el saldo pendiente
            if round(datos.valor_pago, 2) > saldo_actual:
                raise ErrorReglaNegocioFacturacion(
                    f"RN-36: El valor del pago (${datos.valor_pago:,.2f}) supera el saldo pendiente (${saldo_actual:,.2f})"
                )

            recibo = self.repo.registrar_pago(
                documento           = doc,
                valor_pago          = datos.valor_pago,
                medio_pago          = medio,
                correo_notificacion = datos.correo_notificacion,
                usuario_responsable = datos.usuario_responsable,
            )
            # AIN-11: ActualizarCupoPorPago en MOD-04
            cliente_act = self.cli_repo.ain_actualizar_cupo_por_pago(doc.cliente_id, datos.valor_pago)
            traza = self.repo.registrar_bitacora("REGISTRAR_PAGO_CARTERA", doc.numero_documento, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_fac)
            self.cli_repo.restaurar_snapshot(snap_cli)
            raise ErrorDependenciaFacturacion(str(exc)) from exc

        return FacturacionOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-015",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-099", "FUN-100", "FUN-101", "FUN-102", "FUN-103", "FUN-104", "FUN-105"],
                "recibo_pago": recibo,
                "estado_cuenta_documento": doc.to_response(),
                "cupo_cliente_disponible": cliente_act.calcular_cupo_disponible() if cliente_act else None,
                "trazabilidad": traza,
            },
        )

    def actualizar_estado_dian_patch(self, doc_id: int, datos: EstadoDianPatchIn) -> FacturacionOut:
        est = datos.estado_dian.strip().upper()
        if est not in PAR_21_ESTADOS_DIAN:
            raise ErrorParametrosFacturacion(f"Estado DIAN inválido según PAR-21: {est}")
        doc = self.repo.obtener_por_id(doc_id)
        if not doc:
            raise ErrorRecursoNoEncontradoFacturacion(f"Documento {doc_id} no encontrado")
        doc.estado_dian = est
        return FacturacionOut(
            success=True,
            mensaje="Estado DIAN actualizado",
            data={"historia": "HU-014", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-092", "FUN-096"], "documento": doc.to_response()},
        )

    def eliminar_documento(self, doc_id: int) -> FacturacionOut:
        doc = self.repo.obtener_por_id(doc_id)
        if not doc:
            raise ErrorRecursoNoEncontradoFacturacion(f"Documento {doc_id} no encontrado")
        if doc.valor_abonado > 0:
            raise ErrorReglaNegocioFacturacion("RN-35: No se puede eliminar un documento con pagos registrados en cartera")
        self.repo.eliminar_documento(doc_id)
        return FacturacionOut(
            success=True,
            mensaje="Documento electrónico eliminado",
            data={"historia": "HU-014", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-092"], "id_eliminado": doc_id},
        )
