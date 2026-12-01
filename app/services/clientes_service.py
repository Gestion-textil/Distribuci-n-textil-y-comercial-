# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-04: Clientes, Perfil Fiscal RUT y Créditos
# Historias: HU-007 (FUN-043..049) y HU-008 (FUN-050..056)
# Reglas de negocio: RN-15 a RN-19. Sin imports de FastAPI.
# ─────────────────────────────────────────────────────────────

from app.domain.clientes import (
    PAR_10_TIPOS_CLIENTE,
    PAR_11_ACCIONES_CREDITO,
    PAR_12_ROLES_CLIENTES,
    ClienteIn,
    ClienteOut,
    CupoCreditoPutIn,
    EvaluacionCreditoIn,
    MoraPatchIn,
    PerfilFiscalIn,
)
from app.repositories.clientes_repository import ClientesRepository


class ErrorParametrosClientes(Exception):
    """400 Bad Request: datos fiscales o parámetros crediticios inválidos."""


class ErrorRecursoNoEncontradoClientes(Exception):
    """404 Not Found: cliente no encontrado."""


class ErrorReglaNegocioClientes(Exception):
    """409 Conflict: violación de reglas RN-15..RN-19."""


class ErrorDependenciaClientes(Exception):
    """503 Service Unavailable: falla controlada en repositorio de clientes."""


class ClientesService:

    def __init__(self, repo: ClientesRepository):
        self.repo = repo

    def _validar_nit(self, nit: str) -> str:
        limpio = nit.strip()
        if len(limpio) < 5 or not all(c.isdigit() or c == "-" for c in limpio) or not any(c.isdigit() for c in limpio):
            raise ErrorParametrosClientes("El NIT debe tener al menos 5 caracteres y contener solo dígitos y guion")
        return limpio

    def listar_clientes(self, solo_mora: bool = False, simular_falla: bool = False) -> ClienteOut:
        try:
            self.repo.verificar_disponibilidad("BD_CLIENTES", forzar_falla=simular_falla)
            clientes = self.repo.obtener_todos()
            if solo_mora:
                clientes = [c for c in clientes if c.en_mora]
        except ConnectionError as exc:
            raise ErrorDependenciaClientes(str(exc)) from exc

        if not clientes:
            raise ErrorRecursoNoEncontradoClientes("No se encontraron clientes para el criterio solicitado")

        return ClienteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-007",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-046", "FUN-048", "FUN-054"],
                "total_clientes": len(clientes),
                "clientes": [c.to_response() for c in clientes],
            },
        )

    def obtener_cliente(self, cliente_id: int, simular_falla: bool = False) -> ClienteOut:
        if cliente_id <= 0:
            raise ErrorParametrosClientes("cliente_id debe ser un entero positivo")
        try:
            self.repo.verificar_disponibilidad("BD_CLIENTES", forzar_falla=simular_falla)
            cliente = self.repo.obtener_por_id(cliente_id)
        except ConnectionError as exc:
            raise ErrorDependenciaClientes(str(exc)) from exc

        if not cliente:
            raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {cliente_id} no encontrado")

        return ClienteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-008",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-050", "FUN-054"],
                "cliente": cliente.to_response(),
            },
        )

    # ── HU-007: Administrar bodega y registrar clientes ───────

    def registrar_cliente(self, datos: ClienteIn, simular_falla: bool = False) -> ClienteOut:
        nit = self._validar_nit(datos.nit)
        tipo = datos.tipo_cliente.strip().upper()
        if len(datos.razon_social.strip()) < 3 or len(datos.ciudad.strip()) < 3 or any(c.isdigit() for c in datos.ciudad):
            raise ErrorParametrosClientes("Razón social (>=3) y ciudad válida sin números son obligatorias")
        if tipo not in PAR_10_TIPOS_CLIENTE:
            raise ErrorParametrosClientes(f"Tipo de cliente inválido. Catálogo PAR-10: {sorted(PAR_10_TIPOS_CLIENTE)}")
        if datos.cupo_credito < 0 or datos.cupo_usado < 0 or not (0 <= datos.dias_plazo <= 120):
            raise ErrorParametrosClientes("Cupos no pueden ser negativos y días de plazo debe estar entre 0 y 120")
        if datos.rol_usuario.strip().upper() not in PAR_12_ROLES_CLIENTES:
            raise ErrorParametrosClientes(f"Rol inválido según PAR-12: {datos.rol_usuario}")

        # RN-15: NIT único en maestro comercial y tributario
        if self.repo.obtener_por_nit(nit):
            raise ErrorReglaNegocioClientes(f"RN-15: Ya existe un cliente registrado con el NIT '{nit}'")

        # RN-16: El cupo usado inicial no puede superar el cupo autorizado
        if datos.cupo_usado > datos.cupo_credito:
            raise ErrorReglaNegocioClientes("RN-16: El cupo usado no puede exceder el cupo máximo autorizado")

        # RN-17: Clientes detallistas tienen plazo máximo de 30 días
        if tipo == "DETALLISTA" and datos.dias_plazo > 30:
            raise ErrorReglaNegocioClientes("RN-17: Los clientes DETALLISTA no pueden superar 30 días de plazo")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_CLIENTES_REGISTRO", forzar_falla=simular_falla)
            creado = self.repo.crear_cliente(
                nit              = nit,
                razon_social     = datos.razon_social,
                ciudad           = datos.ciudad,
                direccion_fiscal = datos.direccion_fiscal,
                contacto_empresa = datos.contacto_empresa,
                tipo_cliente     = tipo,
                cupo_credito     = datos.cupo_credito,
                cupo_usado       = datos.cupo_usado,
                dias_plazo       = datos.dias_plazo,
                en_mora          = datos.en_mora,
            )
            traza = self.repo.registrar_bitacora("REGISTRAR_CLIENTE", creado.nit, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaClientes(str(exc)) from exc

        return ClienteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-007",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-043", "FUN-044", "FUN-045", "FUN-046", "FUN-047", "FUN-048", "FUN-049"],
                "cliente": creado.to_response(),
                "trazabilidad": traza,
            },
        )

    # ── HU-008: Evaluar crédito y condiciones del cliente ─────

    def evaluar_y_gestionar_credito(self, datos: EvaluacionCreditoIn, simular_falla: bool = False) -> ClienteOut:
        accion = datos.accion.strip().upper()
        if accion not in PAR_11_ACCIONES_CREDITO:
            raise ErrorParametrosClientes(f"Acción inválida. Catálogo PAR-11: {sorted(PAR_11_ACCIONES_CREDITO)}")
        if datos.cliente_id <= 0 or datos.monto_operacion < 0:
            raise ErrorParametrosClientes("cliente_id debe ser > 0 y monto_operacion >= 0")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_CLIENTES_CREDITO", forzar_falla=simular_falla)
            cliente = self.repo.obtener_por_id(datos.cliente_id)
            if not cliente:
                raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {datos.cliente_id} no encontrado")

            dictamen = "APROBADO"
            if accion == "EVALUAR_CARTERA":
                # RN-18: Rechazar crédito si está en mora o sin cupo suficiente
                if cliente.en_mora:
                    raise ErrorReglaNegocioClientes(f"RN-18: Cliente '{cliente.razon_social}' bloqueado por mora activa")
                if datos.monto_operacion > cliente.calcular_cupo_disponible():
                    raise ErrorReglaNegocioClientes(
                        f"RN-18: Monto solicitado (${datos.monto_operacion:,.2f}) supera cupo disponible (${cliente.calcular_cupo_disponible():,.2f})"
                    )
            elif accion == "BLOQUEAR_MORA":
                cliente.en_mora = True
                dictamen = "BLOQUEADO_POR_MORA"
            elif accion == "DESBLOQUEAR_PAGO":
                cliente.en_mora = False
                dictamen = "DESBLOQUEADO"
            elif accion == "ASIGNAR_CUPO":
                if datos.nuevo_cupo is None or datos.nuevo_cupo < 0:
                    raise ErrorParametrosClientes("nuevo_cupo (>= 0) es obligatorio para ASIGNAR_CUPO")
                # RN-19: No reducir el cupo autorizado por debajo de la deuda actual del cliente
                if datos.nuevo_cupo < cliente.cupo_usado:
                    raise ErrorReglaNegocioClientes(
                        f"RN-19: El nuevo cupo (${datos.nuevo_cupo:,.2f}) no puede ser menor al cupo ya usado (${cliente.cupo_usado:,.2f})"
                    )
                cliente.cupo_credito = round(datos.nuevo_cupo, 2)
            elif accion == "MODIFICAR_PLAZO":
                if datos.nuevos_dias_plazo is None or not (0 <= datos.nuevos_dias_plazo <= 120):
                    raise ErrorParametrosClientes("nuevos_dias_plazo (0..120) es obligatorio para MODIFICAR_PLAZO")
                if cliente.tipo_cliente == "DETALLISTA" and datos.nuevos_dias_plazo > 30:
                    raise ErrorReglaNegocioClientes("RN-17: Clientes DETALLISTA no pueden exceder 30 días de plazo")
                cliente.dias_plazo = datos.nuevos_dias_plazo
            elif accion == "CATEGORIZAR_CLIENTE":
                if not datos.nuevo_tipo_cliente or datos.nuevo_tipo_cliente.strip().upper() not in PAR_10_TIPOS_CLIENTE:
                    raise ErrorParametrosClientes(f"nuevo_tipo_cliente inválido según PAR-10")
                cliente.tipo_cliente = datos.nuevo_tipo_cliente.strip().upper()

            traza = self.repo.registrar_bitacora(f"CREDITO_{accion}", cliente.nit, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaClientes(str(exc)) from exc

        return ClienteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-008",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-050", "FUN-051", "FUN-052", "FUN-053", "FUN-054", "FUN-055", "FUN-056"],
                "dictamen_credito": dictamen,
                "cliente": cliente.to_response(),
                "trazabilidad": traza,
            },
        )

    def actualizar_perfil_fiscal(self, cliente_id: int, datos: PerfilFiscalIn) -> ClienteOut:
        nit = self._validar_nit(datos.nit)
        cliente = self.repo.obtener_por_id(cliente_id)
        if not cliente:
            raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {cliente_id} no encontrado")
        colision = self.repo.obtener_por_nit(nit)
        if colision and colision.id != cliente_id:
            raise ErrorReglaNegocioClientes(f"RN-15: El NIT '{nit}' ya pertenece a otro cliente")
        cliente.nit = nit
        cliente.razon_social = datos.razon_social.strip().title()
        cliente.ciudad = datos.ciudad.strip().title()
        cliente.direccion_fiscal = datos.direccion_fiscal.strip()
        cliente.contacto_empresa = datos.contacto_empresa.strip().title()
        return ClienteOut(
            success=True,
            mensaje="Perfil fiscal RUT actualizado",
            data={"historia": "HU-007", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-047"], "cliente": cliente.to_response()},
        )

    def asignar_cupo_put(self, cliente_id: int, datos: CupoCreditoPutIn) -> ClienteOut:
        if datos.cupo_credito < 0 or not (0 <= datos.dias_plazo <= 120):
            raise ErrorParametrosClientes("Cupo >= 0 y plazo entre 0 y 120 días requeridos")
        cliente = self.repo.obtener_por_id(cliente_id)
        if not cliente:
            raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {cliente_id} no encontrado")
        if datos.cupo_credito < cliente.cupo_usado:
            raise ErrorReglaNegocioClientes("RN-19: El cupo autorizado no puede ser menor al saldo ya utilizado")
        cliente.cupo_credito = round(datos.cupo_credito, 2)
        cliente.dias_plazo = datos.dias_plazo
        return ClienteOut(
            success=True,
            mensaje="Cupo de crédito asignado correctamente",
            data={"historia": "HU-008", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-049", "FUN-053"], "cliente": cliente.to_response()},
        )

    def cambiar_mora_patch(self, cliente_id: int, datos: MoraPatchIn) -> ClienteOut:
        if len(datos.motivo.strip()) < 3:
            raise ErrorParametrosClientes("El motivo es obligatorio")
        cliente = self.repo.obtener_por_id(cliente_id)
        if not cliente:
            raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {cliente_id} no encontrado")
        cliente.en_mora = datos.en_mora
        return ClienteOut(
            success=True,
            mensaje="Estado de mora actualizado",
            data={"historia": "HU-008", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-051", "FUN-052"], "cliente": cliente.to_response()},
        )

    def eliminar_cliente(self, cliente_id: int) -> ClienteOut:
        cliente = self.repo.obtener_por_id(cliente_id)
        if not cliente:
            raise ErrorRecursoNoEncontradoClientes(f"Cliente con id {cliente_id} no encontrado")
        if cliente.cupo_usado > 0:
            raise ErrorReglaNegocioClientes("RN-19: No se puede eliminar un cliente con obligaciones activas en cartera")
        self.repo.eliminar_cliente(cliente_id)
        return ClienteOut(
            success=True,
            mensaje="Cliente eliminado correctamente",
            data={"historia": "HU-007", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-046"], "id_eliminado": cliente_id},
        )
