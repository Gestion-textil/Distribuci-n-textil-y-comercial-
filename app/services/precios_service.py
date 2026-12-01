# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-06: Precios, Descuentos y Tarifas Comerciales
# Historias: HU-012 (FUN-078..084) y HU-013 (FUN-085..091)
# Reglas RN-26..RN-30 + AIN-10 (ConsultarCostoCompra).
# ─────────────────────────────────────────────────────────────

from app.domain.precios import (
    PAR_17_MODALIDADES_TARIFA,
    PAR_19_ROLES_PRECIOS,
    CalculoPrecioIn,
    DescuentoTarifaPatchIn,
    PrecioOut,
    TarifaComercial,
    TarifaIn,
)
from app.repositories.inventario_repository import InventarioRepository
from app.repositories.precios_repository import PreciosRepository


class ErrorParametrosPrecios(Exception):
    """400 Bad Request: parámetros de tarifa o descuento fuera de rango/catálogo."""


class ErrorRecursoNoEncontradoPrecios(Exception):
    """404 Not Found: tarifa o referencia textil inexistente."""


class ErrorReglaNegocioPrecios(Exception):
    """409 Conflict: violación de reglas RN-26..RN-30 (venta a pérdida o margen mínimo)."""


class ErrorDependenciaPrecios(Exception):
    """503 Service Unavailable: indisponibilidad en BD de precios o AIN-10."""


class PreciosService:

    def __init__(self, repo: PreciosRepository, inv_repo: InventarioRepository):
        self.repo = repo
        self.inv_repo = inv_repo

    def listar_tarifas(self, modalidad: str | None = None, simular_falla: bool = False) -> PrecioOut:
        if modalidad and modalidad.strip().upper() not in PAR_17_MODALIDADES_TARIFA:
            raise ErrorParametrosPrecios(f"Modalidad inválida según PAR-17: {modalidad}")
        try:
            self.repo.verificar_disponibilidad("BD_PRECIOS_CATALOGO", forzar_falla=simular_falla)
            items = self.repo.obtener_todos()
            if modalidad:
                mod = modalidad.strip().upper()
                items = [t for t in items if t.modalidad == mod]
        except ConnectionError as exc:
            raise ErrorDependenciaPrecios(str(exc)) from exc

        if not items:
            raise ErrorRecursoNoEncontradoPrecios("No existen tarifas registradas para el criterio solicitado")

        return PrecioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-013",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-081", "FUN-082", "FUN-088", "FUN-090"],
                "total_tarifas": len(items),
                "tarifas": [t.to_response() for t in items],
            },
        )

    def obtener_tarifa(self, tarifa_id: int, simular_falla: bool = False) -> PrecioOut:
        if tarifa_id <= 0:
            raise ErrorParametrosPrecios("tarifa_id debe ser mayor a 0")
        try:
            self.repo.verificar_disponibilidad("BD_PRECIOS_DETALLE", forzar_falla=simular_falla)
            tarifa = self.repo.obtener_por_id(tarifa_id)
        except ConnectionError as exc:
            raise ErrorDependenciaPrecios(str(exc)) from exc

        if not tarifa:
            raise ErrorRecursoNoEncontradoPrecios(f"Tarifa con id {tarifa_id} no encontrada")

        return PrecioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={"historia": "HU-013", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-081"], "tarifa": tarifa.to_response()},
        )

    # ── HU-012: Aplicar precios, descuentos y margen mínimo ───

    def calcular_y_validar_precio(self, datos: CalculoPrecioIn, simular_falla: bool = False) -> PrecioOut:
        modalidad = datos.modalidad.strip().upper()
        if modalidad not in PAR_17_MODALIDADES_TARIFA:
            raise ErrorParametrosPrecios(f"Modalidad inválida. Catálogo PAR-17: {sorted(PAR_17_MODALIDADES_TARIFA)}")
        if datos.cantidad_metros <= 0 or not (0 <= datos.descuento_manual_pct <= 50):
            raise ErrorParametrosPrecios("cantidad_metros debe ser > 0 y descuento_manual_pct entre 0 y 50")
        if datos.rol_usuario.strip().upper() not in PAR_19_ROLES_PRECIOS:
            raise ErrorParametrosPrecios(f"Rol inválido según PAR-19: {datos.rol_usuario}")

        try:
            self.repo.verificar_disponibilidad("BD_PRECIOS_CALCULO", forzar_falla=simular_falla)
            tarifa = self.repo.buscar_tarifa(datos.codigo_tela, modalidad)
            if not tarifa:
                raise ErrorRecursoNoEncontradoPrecios(
                    f"No existe tarifa configurada para la tela '{datos.codigo_tela.strip().upper()}'"
                )

            # AIN-10: ConsultarCostoCompra real desde MOD-01 si existe
            costo_vigente = self.inv_repo.ain_consultar_costo_compra(tarifa.codigo_tela) or tarifa.costo_base_metro
        except ConnectionError as exc:
            raise ErrorDependenciaPrecios(str(exc)) from exc

        # RN-26: Descuento manual mayor al 10% exige credencial de supervisor comercial (API-027)
        if datos.descuento_manual_pct > 10.0 and datos.credencial_supervisor != "SUP-TEXTIL-OK":
            raise ErrorReglaNegocioPrecios(
                "RN-26: Los descuentos manuales superiores al 10% requieren autorización válida del supervisor"
            )

        desc_volumen = TarifaComercial.descuento_escala_volumen(datos.cantidad_metros)
        desc_extra = desc_volumen + datos.descuento_manual_pct
        precio_unitario = tarifa.calcular_precio_final_metro(
            cantidad_metros=datos.cantidad_metros,
            descuento_extra=desc_extra,
        )
        margen_real = round(((precio_unitario - costo_vigente) / costo_vigente) * 100.0, 2)

        # RN-27: Bloquear venta a pérdida
        if precio_unitario <= costo_vigente:
            raise ErrorReglaNegocioPrecios(
                f"RN-27: Venta a pérdida bloqueada (${precio_unitario:,.2f} <= costo ${costo_vigente:,.2f})"
            )

        # RN-28: Respetar margen mínimo institucional
        if margen_real < tarifa.margen_minimo_porcentaje:
            raise ErrorReglaNegocioPrecios(
                f"RN-28: El margen resultante ({margen_real}%) es inferior al mínimo permitido ({tarifa.margen_minimo_porcentaje}%)"
            )

        traza = self.repo.registrar_bitacora("CALCULAR_PRECIO", tarifa.codigo_tela, datos.usuario_responsable)
        return PrecioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-012",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-078", "FUN-079", "FUN-080", "FUN-081", "FUN-082", "FUN-083", "FUN-084"],
                "simulacion": {
                    "codigo_tela": tarifa.codigo_tela,
                    "modalidad": modalidad,
                    "cantidad_metros": datos.cantidad_metros,
                    "costo_vigente_metro": costo_vigente,
                    "descuento_volumen_pct": desc_volumen,
                    "descuento_manual_pct": datos.descuento_manual_pct,
                    "aplica_recargo_corte_pequeno": datos.cantidad_metros < 5.0,
                    "precio_unitario_aplicado": precio_unitario,
                    "total_estimado": round(precio_unitario * datos.cantidad_metros, 2),
                    "margen_real_pct": margen_real,
                },
                "trazabilidad": traza,
            },
        )

    # ── HU-013: Simular y administrar tarifas comerciales ─────

    def registrar_tarifa(self, datos: TarifaIn, simular_falla: bool = False) -> PrecioOut:
        modalidad = datos.modalidad.strip().upper()
        if modalidad not in PAR_17_MODALIDADES_TARIFA:
            raise ErrorParametrosPrecios(f"Modalidad inválida. Catálogo PAR-17: {sorted(PAR_17_MODALIDADES_TARIFA)}")
        if len(datos.nombre_lista.strip()) < 3 or any(c.isdigit() for c in datos.nombre_lista):
            raise ErrorParametrosPrecios("El nombre de la lista debe tener al menos 3 letras y no contener números")
        if datos.precio_lista_metro <= 0 or not (0 <= datos.descuento_porcentaje <= 50):
            raise ErrorParametrosPrecios("precio_lista_metro debe ser > 0 y descuento_porcentaje entre 0 y 50")
        if datos.recargo_transporte < 0 or datos.recargo_corte_pequeno < 0 or not (5 <= datos.margen_minimo_porcentaje <= 80):
            raise ErrorParametrosPrecios("Recargos no negativos y margen_minimo_porcentaje entre 5 y 80")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_PRECIOS_ESCRITURA", forzar_falla=simular_falla)
            costo_base = datos.costo_base_metro
            if costo_base is None:
                costo_base = self.inv_repo.ain_consultar_costo_compra(datos.codigo_tela)
            if costo_base is None or costo_base <= 0:
                raise ErrorRecursoNoEncontradoPrecios(
                    f"No se encontró costo de compra en MOD-01 para '{datos.codigo_tela.strip().upper()}'"
                )

            temp = TarifaComercial(
                0, datos.codigo_tela, datos.nombre_lista, modalidad,
                costo_base, datos.precio_lista_metro, datos.descuento_porcentaje,
                datos.recargo_transporte, datos.recargo_corte_pequeno, datos.margen_minimo_porcentaje,
            )
            precio_final = temp.calcular_precio_final_metro()
            margen = temp.calcular_margen_real(precio_final)

            # RN-29 / RN-30: Bloquear creación de lista a pérdida o bajo margen mínimo
            if precio_final <= costo_base:
                raise ErrorReglaNegocioPrecios("RN-29: Bloqueo de tarifa a pérdida: precio final menor o igual al costo")
            if margen < datos.margen_minimo_porcentaje:
                raise ErrorReglaNegocioPrecios(
                    f"RN-30: Margen de la tarifa ({margen}%) inferior al margen mínimo exigido ({datos.margen_minimo_porcentaje}%)"
                )

            creada = self.repo.crear_tarifa(
                codigo_tela              = datos.codigo_tela,
                nombre_lista             = datos.nombre_lista,
                modalidad                = modalidad,
                costo_base_metro         = costo_base,
                precio_lista_metro       = datos.precio_lista_metro,
                descuento_porcentaje     = datos.descuento_porcentaje,
                recargo_transporte       = datos.recargo_transporte,
                recargo_corte_pequeno    = datos.recargo_corte_pequeno,
                margen_minimo_porcentaje = datos.margen_minimo_porcentaje,
            )
            traza = self.repo.registrar_bitacora("REGISTRAR_TARIFA", creada.codigo_tela, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaPrecios(str(exc)) from exc

        return PrecioOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-013",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-085", "FUN-086", "FUN-087", "FUN-088", "FUN-089", "FUN-090", "FUN-091"],
                "tarifa": creada.to_response(),
                "trazabilidad": traza,
            },
        )

    def actualizar_descuento_patch(self, tarifa_id: int, datos: DescuentoTarifaPatchIn) -> PrecioOut:
        if not (0 <= datos.descuento_porcentaje <= 50):
            raise ErrorParametrosPrecios("descuento_porcentaje debe estar entre 0 y 50")
        tarifa = self.repo.obtener_por_id(tarifa_id)
        if not tarifa:
            raise ErrorRecursoNoEncontradoPrecios(f"Tarifa {tarifa_id} no encontrada")

        precio_nuevo = tarifa.precio_lista_metro * (1 - datos.descuento_porcentaje / 100.0) + tarifa.recargo_transporte
        margen_nuevo = round(((precio_nuevo - tarifa.costo_base_metro) / tarifa.costo_base_metro) * 100.0, 2)
        if margen_nuevo < tarifa.margen_minimo_porcentaje:
            raise ErrorReglaNegocioPrecios(
                f"RN-30: El descuento deja un margen de {margen_nuevo}%, por debajo del mínimo ({tarifa.margen_minimo_porcentaje}%)"
            )
        tarifa.descuento_porcentaje = round(datos.descuento_porcentaje, 2)
        return PrecioOut(
            success=True,
            mensaje="Descuento de tarifa actualizado",
            data={"historia": "HU-012", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-078"], "tarifa": tarifa.to_response()},
        )

    def eliminar_tarifa(self, tarifa_id: int) -> PrecioOut:
        if not self.repo.eliminar_tarifa(tarifa_id):
            raise ErrorRecursoNoEncontradoPrecios(f"Tarifa {tarifa_id} no encontrada")
        return PrecioOut(
            success=True,
            mensaje="Tarifa comercial eliminada",
            data={"historia": "HU-013", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-088"], "id_eliminado": tarifa_id},
        )
