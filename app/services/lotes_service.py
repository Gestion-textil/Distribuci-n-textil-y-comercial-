# ─────────────────────────────────────────────────────────────
# CAPA SERVICIO — MOD-03: Lotes, Calidad y Trazabilidad
# Historias: HU-005 (FUN-029..035) y HU-006 (FUN-036..042)
# Reglas de negocio: RN-11 a RN-14. Sin imports de FastAPI.
# ─────────────────────────────────────────────────────────────

from typing import Optional
from app.domain.lotes import (
    PAR_07_ESTADOS_CALIDAD,
    PAR_08_PASILLOS_BODEGA,
    PAR_09_ROLES_LOTES,
    CalidadLotePatchIn,
    LoteIn,
    LoteOut,
    UbicacionLoteIn,
)
from app.repositories.lotes_repository import LotesRepository


class ErrorParametrosLotes(Exception):
    """400 Bad Request: datos de lote o ubicación inválidos."""


class ErrorRecursoNoEncontradoLotes(Exception):
    """404 Not Found: lote no encontrado."""


class ErrorReglaNegocioLotes(Exception):
    """409 Conflict: violación de reglas RN-11..RN-14."""


class ErrorDependenciaLotes(Exception):
    """503 Service Unavailable: falla controlada en repositorio de lotes."""


class LotesService:

    def __init__(self, repo: LotesRepository):
        self.repo = repo

    # ── HU-005: Liquidar mermas y registrar lotes ─────────────

    def registrar_lote(self, datos: LoteIn, simular_falla: bool = False) -> LoteOut:
        pasillo = datos.pasillo.strip().upper()
        calidad = datos.estado_calidad.strip().upper()
        if len(datos.codigo_lote.strip()) < 3 or len(datos.fabricante.strip()) < 2:
            raise ErrorParametrosLotes("codigo_lote (>=3) y fabricante (>=2) son obligatorios")
        if any(c.isdigit() for c in datos.fabricante):
            raise ErrorParametrosLotes("El nombre del fabricante no puede contener números")
        if pasillo not in PAR_08_PASILLOS_BODEGA:
            raise ErrorParametrosLotes(f"Pasillo inválido. Catálogo PAR-08: {sorted(PAR_08_PASILLOS_BODEGA)}")
        if calidad not in PAR_07_ESTADOS_CALIDAD:
            raise ErrorParametrosLotes(f"Estado de calidad inválido. Catálogo PAR-07: {sorted(PAR_07_ESTADOS_CALIDAD)}")
        if datos.metros_lote <= 0 or datos.merma_liquidada_dia < 0 or datos.dias_antiguedad < 0:
            raise ErrorParametrosLotes("metros_lote debe ser > 0 y merma/antigüedad no negativas")
        if datos.rol_usuario.strip().upper() not in PAR_09_ROLES_LOTES:
            raise ErrorParametrosLotes(f"Rol inválido según PAR-09: {datos.rol_usuario}")

        # RN-11: Código de lote único por proveedor/recepción
        if self.repo.obtener_por_codigo(datos.codigo_lote):
            raise ErrorReglaNegocioLotes(f"RN-11: El lote '{datos.codigo_lote.strip().upper()}' ya está registrado")

        # RN-12: Un lote con apresto vencido (> 365 días) no puede ingresar como APROBADO
        if datos.dias_antiguedad > 365 and calidad == "APROBADO":
            raise ErrorReglaNegocioLotes("RN-12: Lote con más de 365 días tiene apresto vencido y exige revisión de calidad")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_LOTES_REGISTRO", forzar_falla=simular_falla)
            creado = self.repo.crear_lote(
                codigo_lote         = datos.codigo_lote,
                fabricante          = datos.fabricante,
                codigo_tela         = datos.codigo_tela,
                tono                = datos.tono,
                pasillo             = pasillo,
                estante             = datos.estante,
                metros_lote         = datos.metros_lote,
                merma_liquidada_dia = datos.merma_liquidada_dia,
                dias_antiguedad     = datos.dias_antiguedad,
                estado_calidad      = calidad,
                ficha_tecnica       = datos.ficha_tecnica,
            )
            traza = self.repo.registrar_bitacora("REGISTRAR_LOTE", creado.codigo_lote, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaLotes(str(exc)) from exc

        return LoteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-005",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-029", "FUN-030", "FUN-031", "FUN-032", "FUN-033", "FUN-034", "FUN-035"],
                "lote": creado.to_response(),
                "trazabilidad": traza,
            },
        )

    # ── HU-006: Trazar lotes y controlar ubicaciones ──────────

    def consultar_trazabilidad(
        self,
        codigo_lote: Optional[str] = None,
        solo_estancados: bool = False,
        orden_fifo: bool = True,
        usuario_responsable: str = "analista_calidad",
        simular_falla: bool = False,
    ) -> LoteOut:
        if codigo_lote is not None and len(codigo_lote.strip()) < 2:
            raise ErrorParametrosLotes("El filtro codigo_lote debe tener al menos 2 caracteres")

        try:
            self.repo.verificar_disponibilidad("BD_LOTES_TRAZABILIDAD", forzar_falla=simular_falla)
            lotes = self.repo.obtener_ordenados_fifo() if orden_fifo else self.repo.obtener_todos()
            if codigo_lote:
                busq = codigo_lote.strip().upper()
                lotes = [l for l in lotes if l.codigo_lote == busq]
            if solo_estancados:
                lotes = [l for l in lotes if l.es_lote_estancado()]
        except ConnectionError as exc:
            raise ErrorDependenciaLotes(str(exc)) from exc

        if not lotes:
            raise ErrorRecursoNoEncontradoLotes("No existen lotes registrados para el filtro suministrado")

        traza = self.repo.registrar_bitacora("CONSULTAR_TRAZABILIDAD", codigo_lote or "FIFO", usuario_responsable)
        return LoteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-006",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-036", "FUN-037", "FUN-038", "FUN-039", "FUN-040", "FUN-041", "FUN-042"],
                "total_lotes": len(lotes),
                "lotes": [l.to_response() for l in lotes],
                "trazabilidad": traza,
            },
        )

    def obtener_lote_por_id(self, lote_id: int, simular_falla: bool = False) -> LoteOut:
        if lote_id <= 0:
            raise ErrorParametrosLotes("El identificador del lote debe ser positivo")
        try:
            self.repo.verificar_disponibilidad("BD_LOTES_DETALLE", forzar_falla=simular_falla)
            lote = self.repo.obtener_por_id(lote_id)
        except ConnectionError as exc:
            raise ErrorDependenciaLotes(str(exc)) from exc

        if not lote:
            raise ErrorRecursoNoEncontradoLotes(f"Lote con id {lote_id} no encontrado")

        return LoteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-006",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-032", "FUN-036", "FUN-039"],
                "lote": lote.to_response(),
            },
        )

    def reubicar_lote(self, lote_id: int, datos: UbicacionLoteIn, simular_falla: bool = False) -> LoteOut:
        pasillo = datos.pasillo.strip().upper()
        if pasillo not in PAR_08_PASILLOS_BODEGA:
            raise ErrorParametrosLotes(f"Pasillo inválido. Catálogo PAR-08: {sorted(PAR_08_PASILLOS_BODEGA)}")
        if len(datos.estante.strip()) < 2:
            raise ErrorParametrosLotes("El código de estante es obligatorio")

        snap = self.repo.crear_snapshot()
        try:
            self.repo.verificar_disponibilidad("BD_LOTES_REUBICACION", forzar_falla=simular_falla)
            lote = self.repo.obtener_por_id(lote_id)
            if not lote:
                raise ErrorRecursoNoEncontradoLotes(f"Lote con id {lote_id} no encontrado")

            nueva_ubic = f"{pasillo}-{datos.estante.strip().upper()}"
            # RN-13: No registrar un traslado hacia la misma ubicación actual
            if lote.ubicacion_completa() == nueva_ubic:
                raise ErrorReglaNegocioLotes(f"RN-13: El lote ya se encuentra ubicado en '{nueva_ubic}'")

            anterior = lote.ubicacion_completa()
            lote.pasillo = pasillo
            lote.estante = datos.estante.strip().upper()
            lote.traslados.append({
                "origen": anterior,
                "destino": lote.ubicacion_completa(),
                "motivo": datos.motivo_traslado,
                "responsable": datos.usuario_responsable,
            })
            traza = self.repo.registrar_bitacora("REUBICAR_LOTE", lote.codigo_lote, datos.usuario_responsable)
        except ConnectionError as exc:
            self.repo.restaurar_snapshot(snap)
            raise ErrorDependenciaLotes(str(exc)) from exc

        return LoteOut(
            success=True,
            mensaje="Operación procesada con éxito",
            data={
                "historia": "HU-005",
                "estado": "PROCESADA",
                "funciones_cubiertas": ["FUN-033", "FUN-035", "FUN-039"],
                "lote": lote.to_response(),
                "trazabilidad": traza,
            },
        )

    def actualizar_calidad(self, lote_id: int, datos: CalidadLotePatchIn) -> LoteOut:
        estado = datos.estado_calidad.strip().upper()
        if estado not in PAR_07_ESTADOS_CALIDAD:
            raise ErrorParametrosLotes(f"Estado de calidad inválido según PAR-07: {estado}")
        lote = self.repo.obtener_por_id(lote_id)
        if not lote:
            raise ErrorRecursoNoEncontradoLotes(f"Lote con id {lote_id} no encontrado")
        # RN-14: Lote con apresto vencido no puede aprobarse directamente
        if lote.apresto_vencido() and estado == "APROBADO":
            raise ErrorReglaNegocioLotes("RN-14: Lote con apresto vencido no puede pasar a estado APROBADO")
        lote.estado_calidad = estado
        return LoteOut(
            success=True,
            mensaje="Estado de calidad actualizado",
            data={"historia": "HU-006", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-038", "FUN-042"], "lote": lote.to_response()},
        )

    def eliminar_lote(self, lote_id: int) -> LoteOut:
        if not self.repo.eliminar_lote(lote_id):
            raise ErrorRecursoNoEncontradoLotes(f"Lote con id {lote_id} no encontrado")
        return LoteOut(
            success=True,
            mensaje="Lote eliminado correctamente",
            data={"historia": "HU-005", "estado": "PROCESADA", "funciones_cubiertas": ["FUN-031"], "id_eliminado": lote_id},
        )
