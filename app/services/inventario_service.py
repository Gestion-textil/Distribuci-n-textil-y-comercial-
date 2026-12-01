# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-01: Inventario y Stock Multiformato
# Historias: HU-001 (FUN-001..007) y HU-002 (FUN-008..014)
# Reglas de negocio: RN-01 a RN-05. Sin imports de FastAPI.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from app.domain.inventario import (
    PAR_01_TIPOS_TELA,
    PAR_02_TIPOS_MOVIMIENTO,
    PAR_03_ROLES_INVENTARIO,
    CuarentenaPatchIn,
    ExistenciaIn,
    InventarioOut,
    MovimientoInventarioIn,
)
from app.repositories.inventario_repository import InventarioRepository


class ErrorParametrosInventario(Exception):
    """400 Bad Request: parámetros de entrada fuera de formato o catálogo PAR-XX."""


class ErrorRecursoNoEncontradoInventario(Exception):
    """404 Not Found: existencia o filtro sin coincidencias."""


class ErrorReglaNegocioInventario(Exception):
    """409 Conflict: violación de reglas de negocio RN-01..RN-05."""


class ErrorDependenciaInventario(Exception):
    """503 Service Unavailable: falla controlada en repositorio o AIN."""


class InventarioService:

    def __init__(self, repo: InventarioRepository):
        self.repo = repo

    def _validar_existencia_in(self, datos: ExistenciaIn) -> None:
        if len(datos.codigo_tela.strip()) < 3 or " " in datos.codigo_tela.strip():
            raise ErrorParametrosInventario("El código de tela debe tener al menos 3 caracteres y sin espacios")
        if len(datos.nombre_tela.strip()) < 3 or any(c.isdigit() for c in datos.nombre_tela):
            raise ErrorParametrosInventario("El nombre de la tela debe tener mínimo 3 letras y no contener números")
        if datos.tipo_tela.strip().title() not in PAR_01_TIPOS_TELA:
            raise ErrorParametrosInventario(f"Tipo de tela inválido. Catálogo PAR-01: {sorted(PAR_01_TIPOS_TELA)}")
        if datos.rollos_cerrados < 0 or datos.metros_disponibles < 0 or datos.stock_minimo_metros <= 0 or datos.costo_metro <= 0:
            raise ErrorParametrosInventario("Rollos/metros no pueden ser negativos y stock mínimo/costo deben ser > 0")
        if datos.rol_usuario.strip().upper() not in PAR_03_ROLES_INVENTARIO:
            raise ErrorParametrosInventario(f"Rol no autorizado para inventario. Catálogo PAR-03: {sorted(PAR_03_ROLES_INVENTARIO)}")

    # ── HU-001: Consultar y controlar existencias multiformato ─

    def consultar_existencias(
        self,
        codigo_tela: Optional[str] = None,
        tipo_tela: Optional[str] = None,
        solo_criticos: bool = False,
        usuario_responsable: str = "encargado_bodega",
        simular_falla: bool = False,
    ) -> InventarioOut:
        if tipo_tela and tipo_tela.strip().title() not in PAR_01_TIPOS_TELA:
            raise ErrorParametrosInventario(f"Filtro tipo_tela inválido según PAR-01: '{tipo_tela}'")

        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_LECTURA", forzar_falla=simular_falla)
            items = self.repo.obtener_stock_critico() if solo_criticos else self.repo.obtener_todos()
            if codigo_tela:
                cod = codigo_tela.strip().upper()
                items = [r for r in items if r.codigo_tela == cod]
            if tipo_tela:
                tip = tipo_tela.strip().lower()
                items = [r for r in items if r.tipo_tela.lower() == tip]
        except ConnectionError as exc:
            raise ErrorDependenciaInventario(str(exc)) from exc

        if not items:
            raise ErrorRecursoNoEncontradoInventario("No existen registros de inventario para el criterio consultado")

        traza = self.repo.registrar_bitacora("CONSULTAR_EXISTENCIAS", codigo_tela or "TODOS", usuario_responsable)
        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-001", "FUN-002", "FUN-003", "FUN-004", "FUN-005", "FUN-006", "FUN-007"],
                "total_registros": len(items),
                "existencias": [r.to_response() for r in items],
                "trazabilidad": traza,
            },
        )

    def obtener_por_id(self, id: int, simular_falla: bool = False) -> InventarioOut:
        if id <= 0:
            raise ErrorParametrosInventario("El identificador debe ser un entero positivo")
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_DETALLE", forzar_falla=simular_falla)
            rollo = self.repo.obtener_por_id(id)
        except ConnectionError as exc:
            raise ErrorDependenciaInventario(str(exc)) from exc

        if not rollo:
            raise ErrorRecursoNoEncontradoInventario(f"Existencia con id {id} no encontrada")

        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-001", "FUN-002"],
                "existencia": rollo.to_response(),
            },
        )

    def crear_existencia(self, datos: ExistenciaIn, simular_falla: bool = False) -> InventarioOut:
        self._validar_existencia_in(datos)

        # RN-01: No se permite registrar una referencia nueva sin existencias iniciales
        if datos.metros_disponibles == 0 and datos.rollos_cerrados == 0:
            raise ErrorReglaNegocioInventario("RN-01: No se puede crear una referencia sin rollos ni metraje inicial")

        # RN-02: Código de tela único en el maestro de inventario
        if self.repo.obtener_por_codigo(datos.codigo_tela):
            raise ErrorReglaNegocioInventario(f"RN-02: El código de tela '{datos.codigo_tela.upper()}' ya existe")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_ESCRITURA", forzar_falla=simular_falla)
            creado = self.repo.crear_existencia(
                codigo_tela         = datos.codigo_tela,
                nombre_tela         = datos.nombre_tela,
                tipo_tela           = datos.tipo_tela,
                rollos_cerrados     = datos.rollos_cerrados,
                metros_disponibles  = datos.metros_disponibles,
                stock_minimo_metros = datos.stock_minimo_metros,
                costo_metro         = datos.costo_metro,
                estante             = datos.estante,
                en_cuarentena       = datos.en_cuarentena,
            )
            self.repo.registrar_kardex(
                creado.codigo_tela,
                "ENTRADA_COMPRA",
                creado.metros_disponibles,
                "ALTA-INICIAL",
                "Registro inicial por compras",
                datos.usuario_responsable,
                creado.metros_disponibles,
            )
            traza = self.repo.registrar_bitacora("CREAR_EXISTENCIA", creado.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaInventario(str(exc)) from exc

        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-001", "FUN-003"],
                "existencia": creado.to_response(),
                "trazabilidad": traza,
            },
        )

    def actualizar_existencia(self, id: int, datos: ExistenciaIn, simular_falla: bool = False) -> InventarioOut:
        self._validar_existencia_in(datos)
        existente = self.repo.obtener_por_id(id)
        if not existente:
            raise ErrorRecursoNoEncontradoInventario(f"Existencia con id {id} no encontrada")

        colision = self.repo.obtener_por_codigo(datos.codigo_tela)
        if colision and colision.id != id:
            raise ErrorReglaNegocioInventario(f"RN-02: El código '{datos.codigo_tela.upper()}' ya pertenece a otro rollo")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_ACTUALIZAR", forzar_falla=simular_falla)
            actualizado = self.repo.actualizar_existencia(
                id,
                codigo_tela         = datos.codigo_tela.strip().upper(),
                nombre_tela         = datos.nombre_tela.strip().title(),
                tipo_tela           = datos.tipo_tela.strip().title(),
                rollos_cerrados     = datos.rollos_cerrados,
                metros_disponibles  = round(datos.metros_disponibles, 2),
                stock_minimo_metros = round(datos.stock_minimo_metros, 2),
                costo_metro         = round(datos.costo_metro, 2),
                estante             = datos.estante.strip().upper(),
                en_cuarentena       = datos.en_cuarentena,
            )
            traza = self.repo.registrar_bitacora("ACTUALIZAR_EXISTENCIA", actualizado.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaInventario(str(exc)) from exc

        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-001", "FUN-005", "FUN-006"],
                "existencia": actualizado.to_response(),
                "trazabilidad": traza,
            },
        )

    def cambiar_cuarentena(self, id: int, datos: CuarentenaPatchIn, simular_falla: bool = False) -> InventarioOut:
        if len(datos.motivo.strip()) < 3:
            raise ErrorParametrosInventario("El motivo de cuarentena debe tener al menos 3 caracteres")
        rollo = self.repo.obtener_por_id(id)
        if not rollo:
            raise ErrorRecursoNoEncontradoInventario(f"Existencia con id {id} no encontrada")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_CUARENTENA", forzar_falla=simular_falla)
            rollo.en_cuarentena = datos.en_cuarentena
            tipo = "BLOQUEO_CUARENTENA" if datos.en_cuarentena else "DESBLOQUEO_CUARENTENA"
            self.repo.registrar_kardex(rollo.codigo_tela, tipo, 0.0, "CALIDAD", datos.motivo, datos.usuario_responsable, rollo.metros_disponibles)
            traza = self.repo.registrar_bitacora(tipo, rollo.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaInventario(str(exc)) from exc

        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-005", "FUN-006"],
                "existencia": rollo.to_response(),
                "trazabilidad": traza,
            },
        )

    def eliminar_existencia(self, id: int, simular_falla: bool = False) -> InventarioOut:
        rollo = self.repo.obtener_por_id(id)
        if not rollo:
            raise ErrorRecursoNoEncontradoInventario(f"Existencia con id {id} no encontrada")
        # RN-03: No eliminar tela con metraje reservado para pedidos activos
        if rollo.metros_reservados > 0:
            raise ErrorReglaNegocioInventario(f"RN-03: La referencia '{rollo.codigo_tela}' tiene {rollo.metros_reservados}m reservados")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_ELIMINAR", forzar_falla=simular_falla)
            self.repo.eliminar_existencia(id)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaInventario(str(exc)) from exc

        return InventarioOut(
            success=True,
            mensaje="Existencia eliminada correctamente",
            data={
                "historia": "HU-001",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-001"],
                "id_eliminado": id,
            },
        )

    # ── HU-002: Gestionar movimientos y reservas de inventario ─

    def registrar_movimiento(self, datos: MovimientoInventarioIn, simular_falla: bool = False) -> InventarioOut:
        tipo = datos.tipo_movimiento.strip().upper()
        if tipo not in PAR_02_TIPOS_MOVIMIENTO:
            raise ErrorParametrosInventario(f"Tipo de movimiento inválido. Catálogo PAR-02: {sorted(PAR_02_TIPOS_MOVIMIENTO)}")
        if len(datos.motivo.strip()) < 3:
            raise ErrorParametrosInventario("El motivo del movimiento es obligatorio (mínimo 3 caracteres)")
        if tipo not in {"BLOQUEO_CUARENTENA", "DESBLOQUEO_CUARENTENA"} and datos.metros <= 0:
            raise ErrorParametrosInventario("La cantidad de metros del movimiento debe ser mayor a 0")
        if datos.rol_usuario.strip().upper() not in PAR_03_ROLES_INVENTARIO:
            raise ErrorParametrosInventario(f"Rol inválido según PAR-03: {datos.rol_usuario}")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_INVENTARIO_MOVIMIENTOS", forzar_falla=simular_falla)
            rollo = self.repo.obtener_por_codigo(datos.codigo_tela)
            if not rollo:
                raise ErrorRecursoNoEncontradoInventario(f"No existe la referencia textil '{datos.codigo_tela.strip().upper()}'")

            # RN-04: Tela bloqueada en cuarentena no permite salidas ni reservas comerciales
            if rollo.en_cuarentena and tipo in {"RESERVA_PEDIDO", "DESCARGA_FACTURA"}:
                raise ErrorReglaNegocioInventario(f"RN-04: La tela '{rollo.codigo_tela}' se encuentra bloqueada en cuarentena")

            # RN-05: Impedir saldos negativos disponibles o reservados
            if tipo in {"ENTRADA_COMPRA", "REINGRESO_DEVOLUCION"}:
                rollo.metros_disponibles = round(rollo.metros_disponibles + datos.metros, 2)
                if datos.rollos > 0:
                    rollo.rollos_cerrados += datos.rollos
            elif tipo in {"SALIDA_AVERIA", "DESCARGA_FACTURA"}:
                if rollo.metros_disponibles < datos.metros:
                    raise ErrorReglaNegocioInventario(
                        f"RN-05: Saldo disponible insuficiente ({rollo.metros_disponibles}m) para descargar {datos.metros}m"
                    )
                rollo.metros_disponibles = round(rollo.metros_disponibles - datos.metros, 2)
            elif tipo == "RESERVA_PEDIDO":
                if rollo.metros_disponibles < datos.metros:
                    raise ErrorReglaNegocioInventario(
                        f"RN-05: Metraje libre insuficiente ({rollo.metros_disponibles}m) para reservar {datos.metros}m"
                    )
                rollo.metros_disponibles = round(rollo.metros_disponibles - datos.metros, 2)
                rollo.metros_reservados = round(rollo.metros_reservados + datos.metros, 2)
            elif tipo == "LIBERACION_PEDIDO":
                if rollo.metros_reservados < datos.metros:
                    raise ErrorReglaNegocioInventario(
                        f"RN-05: No se pueden liberar {datos.metros}m cuando solo hay {rollo.metros_reservados}m reservados"
                    )
                rollo.metros_reservados = round(rollo.metros_reservados - datos.metros, 2)
                rollo.metros_disponibles = round(rollo.metros_disponibles + datos.metros, 2)
            elif tipo == "AJUSTE_CONTEO":
                rollo.metros_disponibles = round(datos.metros, 2)
            elif tipo == "BLOQUEO_CUARENTENA":
                rollo.en_cuarentena = True
            elif tipo == "DESBLOQUEO_CUARENTENA":
                rollo.en_cuarentena = False

            mov = self.repo.registrar_kardex(
                codigo_tela         = rollo.codigo_tela,
                tipo_movimiento     = tipo,
                metros              = datos.metros,
                referencia_origen   = datos.referencia_origen,
                motivo              = datos.motivo,
                usuario_responsable = datos.usuario_responsable,
                saldo_posterior     = rollo.metros_disponibles,
            )
            traza = self.repo.registrar_bitacora(f"MOVIMIENTO_{tipo}", rollo.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaInventario(str(exc)) from exc

        return InventarioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-002",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-008", "FUN-009", "FUN-010", "FUN-011", "FUN-012", "FUN-013", "FUN-014"],
                "movimiento": mov.to_response(),
                "existencia_actualizada": rollo.to_response(),
                "trazabilidad": traza,
            },
        )
