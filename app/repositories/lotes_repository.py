# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-03: Lotes, Calidad y Trazabilidad
# Persistencia en memoria (_seed), bitácora auditable y simulación 503.
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.lotes import LoteTextil

SIMULAR_FALLA_SERVIDOR: bool = False


class LotesRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._datos: list[LoteTextil] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._datos = [
            LoteTextil(1, "LOT-2026-A1", "Textiles Lafayette",  "TEL-LINO-A",  "Blanco Perla Tono A", "PAS-A", "EST-01", 420.5, 0.5, 45,  "APROBADO",          "FT-LINO-2026"),
            LoteTextil(2, "LOT-2026-B2", "Fabricato Nacional",  "TEL-DENIM-B", "Azul Oscuro Tono B",  "PAS-B", "EST-03", 650.0, 1.2, 105, "APROBADO",          "FT-DENIM-2026"),
            LoteTextil(3, "LOT-2026-C3", "Coltejer Industrial", "TEL-SEDA-D",  "Marfil Natural",      "PAS-C", "EST-02", 90.0,  0.0, 140, "BLOQUEADO_DEFECTO", "FT-SEDA-2026"),
        ]
        self._sig_id = 4

    def verificar_disponibilidad(self, fuente: str = "BD_LOTES", forzar_falla: bool = False) -> None:
        env_falla = os.getenv("SIMULAR_FALLA_SERVIDOR", "").strip().lower() in {"1", "true", "si", "sí"}
        if SIMULAR_FALLA_SERVIDOR or self.simular_falla_servidor or forzar_falla or env_falla:
            self._incidentes.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "codigo": "503_DEPENDENCIA_NO_DISPONIBLE",
                "fuente": fuente,
            })
            raise ConnectionError(f"503: Servicio '{fuente}' no disponible temporalmente")

    def crear_snapshot(self) -> tuple[Any, int]:
        return copy.deepcopy(self._datos), self._sig_id

    def restaurar_snapshot(self, snapshot: tuple[Any, int]) -> None:
        self._datos, self._sig_id = snapshot

    def registrar_bitacora(self, accion: str, recurso: str, usuario: str) -> dict[str, Any]:
        evento = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "modulo": "MOD-03",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    def obtener_todos(self) -> list[LoteTextil]:
        return self._datos.copy()

    def obtener_por_id(self, id: int) -> Optional[LoteTextil]:
        return next((l for l in self._datos if l.id == id), None)

    def obtener_por_codigo(self, codigo_lote: str) -> Optional[LoteTextil]:
        busq = codigo_lote.strip().upper()
        return next((l for l in self._datos if l.codigo_lote == busq), None)

    def obtener_ordenados_fifo(self) -> list[LoteTextil]:
        return sorted(self._datos, key=lambda l: l.dias_antiguedad, reverse=True)

    def crear_lote(
        self,
        codigo_lote: str,
        fabricante: str,
        codigo_tela: str,
        tono: str,
        pasillo: str,
        estante: str,
        metros_lote: float,
        merma_liquidada_dia: float,
        dias_antiguedad: int,
        estado_calidad: str,
        ficha_tecnica: str,
    ) -> LoteTextil:
        nuevo = LoteTextil(
            id                  = self._sig_id,
            codigo_lote         = codigo_lote,
            fabricante          = fabricante,
            codigo_tela         = codigo_tela,
            tono                = tono,
            pasillo             = pasillo,
            estante             = estante,
            metros_lote         = metros_lote,
            merma_liquidada_dia = merma_liquidada_dia,
            dias_antiguedad     = dias_antiguedad,
            estado_calidad      = estado_calidad,
            ficha_tecnica       = ficha_tecnica,
            traslados           = [],
        )
        self._datos.append(nuevo)
        self._sig_id += 1
        return nuevo

    def eliminar_lote(self, id: int) -> bool:
        lote = self.obtener_por_id(id)
        if not lote:
            return False
        self._datos.remove(lote)
        return True


lotes_repository = LotesRepository()
