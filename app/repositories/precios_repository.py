# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-06: Precios, Descuentos y Tarifas Comerciales
# Persistencia en memoria (_seed), histórico de tarifas y simulación 503
# para API interna AIN-02 (CalcularPrecioUnitario).
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.precios import TarifaComercial

SIMULAR_FALLA_SERVIDOR: bool = False


class PreciosRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._datos: list[TarifaComercial] = []
        self._historico: list[dict[str, Any]] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._datos = [
            TarifaComercial(1, "TEL-LINO-A",  "Tarifa Mayorista Lino",   "MAYORISTA", 28_500.0, 42_000.0, 8.0,  0.0,     0.0,     18.0),
            TarifaComercial(2, "TEL-LINO-A",  "Tarifa Detallista Lino",  "DETAL",     28_500.0, 46_000.0, 0.0,  1_000.0, 2_500.0, 20.0),
            TarifaComercial(3, "TEL-DENIM-B", "Tarifa Mayorista Denim",  "MAYORISTA", 22_000.0, 34_000.0, 5.0,  0.0,     0.0,     18.0),
            TarifaComercial(4, "TEL-DENIM-B", "Tarifa Detallista Denim", "DETAL",     22_000.0, 36_500.0, 0.0,  1_200.0, 2_000.0, 20.0),
            TarifaComercial(5, "TEL-DRIL-C",  "Tarifa Especial Dril",    "ESPECIAL",  19_800.0, 30_000.0, 10.0, 500.0,   1_500.0, 18.0),
        ]
        self._sig_id = 6

    def verificar_disponibilidad(self, fuente: str = "BD_PRECIOS", forzar_falla: bool = False) -> None:
        env_falla = os.getenv("SIMULAR_FALLA_SERVIDOR", "").strip().lower() in {"1", "true", "si", "sí"}
        if SIMULAR_FALLA_SERVIDOR or self.simular_falla_servidor or forzar_falla or env_falla:
            self._incidentes.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "codigo": "503_DEPENDENCIA_NO_DISPONIBLE",
                "fuente": fuente,
            })
            raise ConnectionError(f"503: Servicio '{fuente}' no disponible temporalmente")

    def crear_snapshot(self) -> tuple[Any, Any, int]:
        return copy.deepcopy(self._datos), copy.deepcopy(self._historico), self._sig_id

    def restaurar_snapshot(self, snapshot: tuple[Any, Any, int]) -> None:
        self._datos, self._historico, self._sig_id = snapshot

    def registrar_bitacora(self, accion: str, recurso: str, usuario: str) -> dict[str, Any]:
        evento = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "modulo": "MOD-06",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    def obtener_todos(self) -> list[TarifaComercial]:
        return self._datos.copy()

    def obtener_por_id(self, id: int) -> Optional[TarifaComercial]:
        return next((t for t in self._datos if t.id == id), None)

    def buscar_tarifa(self, codigo_tela: str, modalidad: str) -> Optional[TarifaComercial]:
        cod = codigo_tela.strip().upper()
        mod = modalidad.strip().upper()
        exacta = next((t for t in self._datos if t.codigo_tela == cod and t.modalidad == mod), None)
        if exacta:
            return exacta
        return next((t for t in self._datos if t.codigo_tela == cod), None)

    def crear_tarifa(
        self,
        codigo_tela: str,
        nombre_lista: str,
        modalidad: str,
        costo_base_metro: float,
        precio_lista_metro: float,
        descuento_porcentaje: float,
        recargo_transporte: float,
        recargo_corte_pequeno: float,
        margen_minimo_porcentaje: float,
    ) -> TarifaComercial:
        nueva = TarifaComercial(
            id                       = self._sig_id,
            codigo_tela              = codigo_tela,
            nombre_lista             = nombre_lista,
            modalidad                = modalidad,
            costo_base_metro         = costo_base_metro,
            precio_lista_metro       = precio_lista_metro,
            descuento_porcentaje     = descuento_porcentaje,
            recargo_transporte       = recargo_transporte,
            recargo_corte_pequeno    = recargo_corte_pequeno,
            margen_minimo_porcentaje = margen_minimo_porcentaje,
        )
        self._datos.append(nueva)
        self._historico.append({
            "tarifa_id": nueva.id,
            "codigo_tela": nueva.codigo_tela,
            "modalidad": nueva.modalidad,
            "precio_final_metro": nueva.calcular_precio_final_metro(),
            "fecha": datetime.now(timezone.utc).isoformat(),
        })
        self._sig_id += 1
        return nueva

    def eliminar_tarifa(self, id: int) -> bool:
        tarifa = self.obtener_por_id(id)
        if not tarifa:
            return False
        self._datos.remove(tarifa)
        return True

    # ── API Interna AIN-02 (Tabla 6) ──────────────────────────

    def ain_calcular_precio_unitario(self, codigo_tela: str, modalidad: str, metros: float) -> Optional[float]:
        self.verificar_disponibilidad("AIN_CalcularPrecioUnitario")
        tarifa = self.buscar_tarifa(codigo_tela, modalidad)
        if not tarifa:
            return None
        desc_vol = TarifaComercial.descuento_escala_volumen(metros)
        return tarifa.calcular_precio_final_metro(cantidad_metros=metros, descuento_extra=desc_vol)


precios_repository = PreciosRepository()
