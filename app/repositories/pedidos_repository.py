# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-05: Cotizaciones, Pedidos y Despachos
# Persistencia en memoria (_seed), bitácora auditable y simulación 503
# para API interna AIN-06 (ConsultarDetallePedido).
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.pedidos import CotizacionComercial, PedidoComercial

SIMULAR_FALLA_SERVIDOR: bool = False


class PedidosRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._cotizaciones: list[CotizacionComercial] = []
        self._pedidos: list[PedidoComercial] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_cot_id: int = 1
        self._sig_ped_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._cotizaciones = [
            CotizacionComercial(1, "COT-2026-001", 1, "Confecciones Santander Sas", "TEL-LINO-A", "MAYORISTA", 120.0, 38_000.0, 15, "CONVERTIDA"),
            CotizacionComercial(2, "COT-2026-002", 2, "Boutique Moda Real",         "TEL-DENIM-B", "DETAL",    20.0,  35_000.0, 15, "VIGENTE"),
        ]
        self._sig_cot_id = 3
        self._pedidos = [
            PedidoComercial(1, "PED-2026-001", 1, "Confecciones Santander Sas", "TEL-LINO-A",  "MAYORISTA", 40.0, 38_000.0, "Parque Industrial Etapa 1", "RESERVADO",       True,  True,  None,          2, 1),
            PedidoComercial(2, "PED-2026-002", 2, "Boutique Moda Real",         "TEL-DENIM-B", "DETAL",     18.5, 34_500.0, "Carrera 27 Cañaveral",      "EN_ALISTAMIENTO", False, False, None,          1, 1),
            PedidoComercial(3, "PED-2026-003", 1, "Confecciones Santander Sas", "TEL-DRIL-C",  "MAYORISTA", 60.0, 29_000.0, "Parque Industrial Etapa 1", "DESPACHADO",      False, True,  "GUIA-TCC-901", 3, 1),
        ]
        self._sig_ped_id = 4

    def verificar_disponibilidad(self, fuente: str = "BD_PEDIDOS", forzar_falla: bool = False) -> None:
        env_falla = os.getenv("SIMULAR_FALLA_SERVIDOR", "").strip().lower() in {"1", "true", "si", "sí"}
        if SIMULAR_FALLA_SERVIDOR or self.simular_falla_servidor or forzar_falla or env_falla:
            self._incidentes.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "codigo": "503_DEPENDENCIA_NO_DISPONIBLE",
                "fuente": fuente,
            })
            raise ConnectionError(f"503: Servicio '{fuente}' no disponible temporalmente")

    def crear_snapshot(self) -> tuple[Any, Any, int, int]:
        return (
            copy.deepcopy(self._cotizaciones),
            copy.deepcopy(self._pedidos),
            self._sig_cot_id,
            self._sig_ped_id,
        )

    def restaurar_snapshot(self, snapshot: tuple[Any, Any, int, int]) -> None:
        self._cotizaciones, self._pedidos, self._sig_cot_id, self._sig_ped_id = snapshot

    def registrar_bitacora(self, accion: str, recurso: str, usuario: str) -> dict[str, Any]:
        evento = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "modulo": "MOD-05",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    # ── Cotizaciones ──────────────────────────────────────────

    def obtener_cotizaciones(self) -> list[CotizacionComercial]:
        return self._cotizaciones.copy()

    def obtener_cotizacion_por_codigo(self, codigo: str) -> Optional[CotizacionComercial]:
        busq = codigo.strip().upper()
        return next((c for c in self._cotizaciones if c.codigo_cotizacion == busq), None)

    def crear_cotizacion(
        self,
        codigo_cotizacion: str,
        cliente_id: int,
        cliente_nombre: str,
        codigo_tela: str,
        modalidad_venta: str,
        metros_cotizados: float,
        precio_metro: float,
        vigencia_dias: int,
    ) -> CotizacionComercial:
        nueva = CotizacionComercial(
            id                = self._sig_cot_id,
            codigo_cotizacion = codigo_cotizacion,
            cliente_id        = cliente_id,
            cliente_nombre    = cliente_nombre,
            codigo_tela       = codigo_tela,
            modalidad_venta   = modalidad_venta,
            metros_cotizados  = metros_cotizados,
            precio_metro      = precio_metro,
            vigencia_dias     = vigencia_dias,
            estado            = "VIGENTE",
        )
        self._cotizaciones.append(nueva)
        self._sig_cot_id += 1
        return nueva

    # ── Pedidos y Despachos ───────────────────────────────────

    def obtener_pedidos(self) -> list[PedidoComercial]:
        return self._pedidos.copy()

    def obtener_pedido_por_id(self, id: int) -> Optional[PedidoComercial]:
        return next((p for p in self._pedidos if p.id == id), None)

    def obtener_pedido_por_codigo(self, codigo: str) -> Optional[PedidoComercial]:
        busq = codigo.strip().upper()
        return next((p for p in self._pedidos if p.codigo_pedido == busq), None)

    def obtener_pedidos_pendientes_despacho(self) -> list[PedidoComercial]:
        return [p for p in self._pedidos if p.estado in {"RESERVADO", "EN_ALISTAMIENTO", "EMPACADO"}]

    def crear_pedido(
        self,
        codigo_pedido: str,
        cliente_id: int,
        cliente_nombre: str,
        codigo_tela: str,
        modalidad_venta: str,
        metros_solicitados: float,
        precio_metro: float,
        direccion_despacho: str,
        urgente: bool,
        venta_a_credito: bool,
        entregas_parciales: int,
    ) -> PedidoComercial:
        nuevo = PedidoComercial(
            id                 = self._sig_ped_id,
            codigo_pedido      = codigo_pedido,
            cliente_id         = cliente_id,
            cliente_nombre     = cliente_nombre,
            codigo_tela        = codigo_tela,
            modalidad_venta    = modalidad_venta,
            metros_solicitados = metros_solicitados,
            precio_metro       = precio_metro,
            direccion_despacho = direccion_despacho,
            estado             = "RESERVADO",
            urgente            = urgente,
            venta_a_credito    = venta_a_credito,
            guia_transporte    = None,
            bultos_empacados   = 1,
            entregas_parciales = entregas_parciales,
        )
        self._pedidos.append(nuevo)
        self._sig_ped_id += 1
        return nuevo

    def eliminar_pedido(self, id: int) -> bool:
        ped = self.obtener_pedido_por_id(id)
        if not ped:
            return False
        self._pedidos.remove(ped)
        return True

    # ── API Interna AIN-06 (Tabla 6) ──────────────────────────

    def ain_consultar_detalle_pedido(self, pedido_id: int) -> Optional[PedidoComercial]:
        self.verificar_disponibilidad("AIN_ConsultarDetallePedido")
        return self.obtener_pedido_por_id(pedido_id)


pedidos_repository = PedidosRepository()
