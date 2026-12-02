# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-02: Fraccionamiento, Cortes y Mermas
# Persistencia en memoria (_seed), bitácora auditable y simulación 503.
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.fraccionamiento import CorteFraccionamiento

SIMULAR_FALLA_SERVIDOR: bool = False


class FraccionamientoRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._datos: list[CorteFraccionamiento] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._datos = [
            CorteFraccionamiento(1, 1, "TEL-LINO-A",  "RET-001", 446.0, 25.0, 0.5, "DETAL",     "Carlos Mantilla", False, False),
            CorteFraccionamiento(2, 2, "TEL-DENIM-B", "RET-002", 701.2, 50.0, 1.2, "MAYORISTA", "Martha Serrano",  False, False),
            CorteFraccionamiento(3, 3, "TEL-DRIL-C",  "RET-003", 85.8,  10.0, 0.8, "MUESTRA",   "Carlos Mantilla", True,  False),
        ]
        self._sig_id = 4

    def verificar_disponibilidad(self, fuente: str = "BD_FRACCIONAMIENTO", forzar_falla: bool = False) -> None:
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
            "modulo": "MOD-02",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    def obtener_todos(self) -> list[CorteFraccionamiento]:
        return self._datos.copy()

    def obtener_por_id(self, id: int) -> Optional[CorteFraccionamiento]:
        return next((c for c in self._datos if c.id == id), None)

    def obtener_por_retazo(self, codigo_retazo: str) -> Optional[CorteFraccionamiento]:
        busq = codigo_retazo.strip().upper()
        return next((c for c in self._datos if c.codigo_retazo == busq), None)

    def obtener_por_rollo(self, rollo_id: int) -> list[CorteFraccionamiento]:
        return [c for c in self._datos if c.rollo_id == rollo_id]

    def crear_corte(
        self,
        rollo_id: int,
        codigo_tela: str,
        codigo_retazo: Optional[str],
        metros_iniciales: float,
        metros_cortados: float,
        metros_merma: float,
        tipo_corte: str,
        operario: str,
        autorizado_supervisor: bool = False,
    ) -> CorteFraccionamiento:
        retazo = codigo_retazo.strip().upper() if codigo_retazo else f"RET-{self._sig_id:03d}"
        nuevo = CorteFraccionamiento(
            id                    = self._sig_id,
            rollo_id              = rollo_id,
            codigo_tela           = codigo_tela,
            codigo_retazo         = retazo,
            metros_iniciales      = metros_iniciales,
            metros_cortados       = metros_cortados,
            metros_merma          = metros_merma,
            tipo_corte            = tipo_corte,
            operario              = operario,
            autorizado_supervisor = autorizado_supervisor,
            revertido             = False,
        )
        self._datos.append(nuevo)
        self._sig_id += 1
        return nuevo

    def eliminar_corte(self, id: int) -> bool:
        corte = self.obtener_por_id(id)
        if not corte:
            return False
        self._datos.remove(corte)
        return True


fraccionamiento_repository = FraccionamientoRepository()
