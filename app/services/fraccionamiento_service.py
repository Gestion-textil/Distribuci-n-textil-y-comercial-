# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-02: Fraccionamiento, Cortes y Mermas
# Historias: HU-003 (FUN-015..021) y HU-004 (FUN-022..028)
# Reglas de negocio: RN-06 a RN-10 + AIN-12 (ActualizarCorteKardex).
# ─────────────────────────────────────────────────────────────

from app.domain.fraccionamiento import (
    PAR_04_TIPOS_CORTE,
    PAR_05_OPERACIONES_CONTROL,
    PAR_06_ROLES_CORTE,
    AutorizacionMermaPatchIn,
    ControlCorteIn,
    FraccionamientoIn,
    FraccionamientoOut,
    ReversionCorteIn,
)
from app.repositories.fraccionamiento_repository import FraccionamientoRepository
from app.repositories.inventario_repository import InventarioRepository


class ErrorParametrosFraccionamiento(Exception):
    """400 Bad Request: parámetros de corte inválidos o fuera de PAR-04..06."""


class ErrorRecursoNoEncontradoFraccionamiento(Exception):
    """404 Not Found: rollo o corte inexistente."""


class ErrorReglaNegocioFraccionamiento(Exception):
    """409 Conflict: violación de reglas RN-06..RN-10."""


class ErrorDependenciaFraccionamiento(Exception):
    """503 Service Unavailable: indisponibilidad en BD o AIN ActualizarCorteKardex."""


class FraccionamientoService:

    def __init__(self, repo: FraccionamientoRepository, inv_repo: InventarioRepository):
        self.repo = repo
        self.inv_repo = inv_repo

    def listar_cortes(self, rollo_id: int | None = None, simular_falla: bool = False) -> FraccionamientoOut:
        try:
            self.repo.verificar_disponibilidad("BD_FRACCIONAMIENTO", forzar_falla=simular_falla)
            cortes = self.repo.obtener_por_rollo(rollo_id) if rollo_id else self.repo.obtener_todos()
        except ConnectionError as exc:
            raise ErrorDependenciaFraccionamiento(str(exc)) from exc

        if not cortes:
            raise ErrorRecursoNoEncontradoFraccionamiento("No se encontraron cortes registrados para el criterio solicitado")

        return FraccionamientoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-003",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-019", "FUN-022", "FUN-026"],
                "total_cortes": len(cortes),
                "cortes": [c.to_response() for c in cortes],
            },
        )

    def obtener_corte(self, id: int, simular_falla: bool = False) -> FraccionamientoOut:
        if id <= 0:
            raise ErrorParametrosFraccionamiento("El ID del corte debe ser mayor a 0")
        try:
            self.repo.verificar_disponibilidad("BD_FRACCIONAMIENTO", forzar_falla=simular_falla)
            corte = self.repo.obtener_por_id(id)
        except ConnectionError as exc:
            raise ErrorDependenciaFraccionamiento(str(exc)) from exc

        if not corte:
            raise ErrorRecursoNoEncontradoFraccionamiento(f"Corte con id {id} no encontrado")

        return FraccionamientoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-003",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-019", "FUN-026"],
                "corte": corte.to_response(),
            },
        )

    # ── HU-003: Alertar reposición y ejecutar fraccionamiento ─

    def ejecutar_fraccionamiento(self, datos: FraccionamientoIn, simular_falla: bool = False) -> FraccionamientoOut:
        tipo = datos.tipo_corte.strip().upper()
        if tipo not in PAR_04_TIPOS_CORTE:
            raise ErrorParametrosFraccionamiento(f"Tipo de corte inválido. Catálogo PAR-04: {sorted(PAR_04_TIPOS_CORTE)}")
        if datos.rollo_id <= 0 or datos.metros_cortados <= 0 or datos.metros_merma < 0:
            raise ErrorParametrosFraccionamiento("rollo_id y metros_cortados deben ser > 0, y metros_merma >= 0")
        if datos.rol_usuario.strip().upper() not in PAR_06_ROLES_CORTE:
            raise ErrorParametrosFraccionamiento(f"Rol inválido según PAR-06: {datos.rol_usuario}")

        snap_frac = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_FRACCIONAMIENTO", forzar_falla=simular_falla)
            rollo = self.inv_repo.obtener_por_id(datos.rollo_id)
            if not rollo:
                raise ErrorRecursoNoEncontradoFraccionamiento(f"El rollo con id {datos.rollo_id} no existe en inventario")

            # RN-06: No fraccionar un rollo bloqueado en cuarentena
            if rollo.en_cuarentena:
                raise ErrorReglaNegocioFraccionamiento(f"RN-06: El rollo {rollo.id} ({rollo.codigo_tela}) está en cuarentena")

            # RN-07: El corte + merma no puede dejar stock negativo en el rollo
            consumo = round(datos.metros_cortados + datos.metros_merma, 2)
            if consumo > rollo.metros_disponibles:
                raise ErrorReglaNegocioFraccionamiento(
                    f"RN-07: Consumo total ({consumo}m) supera el saldo disponible del rollo ({rollo.metros_disponibles}m)"
                )

            # RN-08: Tope máximo de merma 15%; entre 5% y 15% exige autorización de supervisor (FUN-028)
            pct_merma = (datos.metros_merma / datos.metros_cortados) * 100.0
            if pct_merma > 15.0:
                raise ErrorReglaNegocioFraccionamiento(f"RN-08: La merma ({pct_merma:.2f}%) supera el máximo permitido del 15%")
            if pct_merma > 5.0 and not datos.autorizado_supervisor:
                raise ErrorReglaNegocioFraccionamiento(
                    f"RN-08: Merma alta ({pct_merma:.2f}% > 5%) requiere autorización expresa del supervisor"
                )

            # RN-09: Código de retazo único
            if datos.codigo_retazo and self.repo.obtener_por_retazo(datos.codigo_retazo):
                raise ErrorReglaNegocioFraccionamiento(f"RN-09: El código de retazo '{datos.codigo_retazo}' ya existe")

            saldo_inicial = rollo.metros_disponibles
            corte = self.repo.crear_corte(
                rollo_id              = rollo.id,
                codigo_tela           = rollo.codigo_tela,
                codigo_retazo         = datos.codigo_retazo,
                metros_iniciales      = saldo_inicial,
                metros_cortados       = datos.metros_cortados,
                metros_merma          = datos.metros_merma,
                tipo_corte            = tipo,
                operario              = datos.usuario_responsable,
                autorizado_supervisor = datos.autorizado_supervisor,
            )

            # AIN-12: ActualizarCorteKardex en MOD-01
            self.inv_repo.ain_actualizar_corte_kardex(rollo.id, -consumo, corte.codigo_retazo)
            alerta_compra_fabril = rollo.esta_en_stock_critico()
            traza = self.repo.registrar_bitacora("FRACCIONAR_ROLLO", corte.codigo_retazo, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_frac)
            self.inv_repo.restaurar_snapshot(snap_inv)
            raise ErrorDependenciaFraccionamiento(str(exc)) from exc

        return FraccionamientoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-003",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-015", "FUN-016", "FUN-017", "FUN-018", "FUN-019", "FUN-020", "FUN-021"],
                "corte": corte.to_response(),
                "alerta_compra_fabril": alerta_compra_fabril,
                "saldo_rollo_actualizado": rollo.metros_disponibles,
                "trazabilidad": traza,
            },
        )

    # ── HU-004: Controlar saldos, muestras y rendimiento de cortes ─

    def controlar_saldos_y_muestras(self, datos: ControlCorteIn, simular_falla: bool = False) -> FraccionamientoOut:
        op = datos.operacion_control.strip().upper()
        if op not in PAR_05_OPERACIONES_CONTROL:
            raise ErrorParametrosFraccionamiento(f"Operación inválida. Catálogo PAR-05: {sorted(PAR_05_OPERACIONES_CONTROL)}")
        if datos.metros_operacion <= 0:
            raise ErrorParametrosFraccionamiento("metros_operacion debe ser mayor a 0")
        if len(datos.observacion.strip()) < 3:
            raise ErrorParametrosFraccionamiento("La observación técnica es obligatoria")

        snap_frac = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_CONTROL_CORTES", forzar_falla=simular_falla)
            rollo = self.inv_repo.obtener_por_id(datos.rollo_id)
            if not rollo:
                raise ErrorRecursoNoEncontradoFraccionamiento(f"Rollo con id {datos.rollo_id} no encontrado")

            resultado_op: dict = {"operacion": op, "rollo_id": rollo.id, "codigo_tela": rollo.codigo_tela}

            if op == "CORTE_MUESTRA":
                # RN-10: Corte de muestra comercial no puede exceder 3 metros
                if datos.metros_operacion > 3.0:
                    raise ErrorReglaNegocioFraccionamiento("RN-10: Un corte de muestra comercial no puede superar 3.0 metros")
                if rollo.metros_disponibles < datos.metros_operacion:
                    raise ErrorReglaNegocioFraccionamiento("RN-07: Saldo insuficiente en el rollo para extraer muestra")
                corte = self.repo.crear_corte(
                    rollo_id=rollo.id,
                    codigo_tela=rollo.codigo_tela,
                    codigo_retazo=None,
                    metros_iniciales=rollo.metros_disponibles,
                    metros_cortados=datos.metros_operacion,
                    metros_merma=0.0,
                    tipo_corte="MUESTRA",
                    operario=datos.usuario_responsable,
                    autorizado_supervisor=True,
                )
                self.inv_repo.ain_actualizar_corte_kardex(rollo.id, -datos.metros_operacion, corte.codigo_retazo)
                resultado_op["muestra"] = corte.to_response()
            elif op == "UNION_SOBRANTES":
                self.inv_repo.ain_actualizar_corte_kardex(rollo.id, datos.metros_operacion, "UNION-SOBRANTE")
                resultado_op["metros_reintegrados"] = datos.metros_operacion
            elif op == "REPORTE_DESPERDICIO":
                if rollo.metros_disponibles < datos.metros_operacion:
                    raise ErrorReglaNegocioFraccionamiento("RN-07: El desperdicio reportado supera el saldo del rollo")
                self.inv_repo.ain_actualizar_corte_kardex(rollo.id, -datos.metros_operacion, "MERMA-CONTROL")
                resultado_op["desperdicio_registrado"] = datos.metros_operacion
            elif op == "AUTORIZAR_MERMA_ALTA":
                if not datos.corte_id:
                    raise ErrorParametrosFraccionamiento("corte_id es obligatorio para AUTORIZAR_MERMA_ALTA")
                corte = self.repo.obtener_por_id(datos.corte_id)
                if not corte:
                    raise ErrorRecursoNoEncontradoFraccionamiento(f"Corte {datos.corte_id} no encontrado")
                corte.autorizado_supervisor = True
                resultado_op["corte_autorizado"] = corte.to_response()

            bloqueado_saldo_minimo = rollo.metros_disponibles < 2.0
            traza = self.repo.registrar_bitacora(f"CONTROL_{op}", rollo.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_frac)
            self.inv_repo.restaurar_snapshot(snap_inv)
            raise ErrorDependenciaFraccionamiento(str(exc)) from exc

        return FraccionamientoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-004",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-022", "FUN-023", "FUN-024", "FUN-025", "FUN-026", "FUN-027", "FUN-028"],
                "detalle_control": resultado_op,
                "metros_restantes_rollo": rollo.metros_disponibles,
                "alerta_saldo_minimo_rollo": bloqueado_saldo_minimo,
                "trazabilidad": traza,
            },
        )

    # ── API-007: Reversión de corte ───────────────────────────

    def revertir_corte(self, datos: ReversionCorteIn, simular_falla: bool = False) -> FraccionamientoOut:
        if len(datos.motivo.strip()) < 3:
            raise ErrorParametrosFraccionamiento("El motivo de reversión debe tener al menos 3 caracteres")

        snap_frac = self.repo.crear_snapshot()
        snap_inv = self.inv_repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_FRACCIONAMIENTO_REVERSION", forzar_falla=simular_falla)
            corte = self.repo.obtener_por_id(datos.corte_id)
            if not corte:
                raise ErrorRecursoNoEncontradoFraccionamiento(f"Corte {datos.corte_id} no encontrado")
            if corte.revertido:
                raise ErrorReglaNegocioFraccionamiento(f"RN-09: El corte {corte.id} ya fue revertido previamente")

            restituir = round(corte.metros_cortados + corte.metros_merma, 2)
            corte.revertido = True
            rollo = self.inv_repo.ain_actualizar_corte_kardex(corte.rollo_id, restituir, f"REV-{corte.codigo_retazo}")
            traza = self.repo.registrar_bitacora("REVERTIR_CORTE", corte.codigo_retazo, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap_frac)
            self.inv_repo.restaurar_snapshot(snap_inv)
            raise ErrorDependenciaFraccionamiento(str(exc)) from exc

        return FraccionamientoOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-003",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-017"],
                "corte": corte.to_response(),
                "metros_restituidos": restituir,
                "saldo_rollo": rollo.metros_disponibles if rollo else None,
                "trazabilidad": traza,
            },
        )

    def autorizar_merma_patch(self, id: int, datos: AutorizacionMermaPatchIn) -> FraccionamientoOut:
        if len(datos.supervisor.strip()) < 3:
            raise ErrorParametrosFraccionamiento("El nombre del supervisor es obligatorio")
        corte = self.repo.obtener_por_id(id)
        if not corte:
            raise ErrorRecursoNoEncontradoFraccionamiento(f"Corte {id} no encontrado")
        corte.autorizado_supervisor = datos.autorizado_supervisor
        return FraccionamientoOut(
            success=True,
            mensaje="Autorización de merma actualizada",
            data={"historia": "HU-004", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-028"], "corte": corte.to_response()},
        )

    def eliminar_corte(self, id: int) -> FraccionamientoOut:
        corte = self.repo.obtener_por_id(id)
        if not corte:
            raise ErrorRecursoNoEncontradoFraccionamiento(f"Corte {id} no encontrado")
        self.repo.eliminar_corte(id)
        return FraccionamientoOut(
            success=True,
            mensaje="Registro de corte eliminado",
            data={"historia": "HU-003", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-017"], "id_eliminado": id},
        )
