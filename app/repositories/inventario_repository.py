# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-01: Inventario y Stock Multiformato
# Persistencia en memoria (_seed), bitácora auditable y simulación 503
# para APIs internas (AIN-01, AIN-04, AIN-05, AIN-08, AIN-09, AIN-10, AIN-12).
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.inventario import MovimientoKardex, RolloInventario

SIMULAR_FALLA_SERVIDOR: bool = False


class InventarioRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._datos: list[RolloInventario] = []
        self._kardex: list[MovimientoKardex] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_id: int = 1
        self._sig_kardex_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._datos = [
            RolloInventario(1, "TEL-LINO-A",  "Lino Belga Imperial",     "Lino",    8,  420.5, 40.0, 100.0, 28_500.0, "PAS-A-EST-01", False),
            RolloInventario(2, "TEL-DENIM-B", "Denim Indigo Pesado",     "Denim",   12, 650.0, 18.5, 150.0, 22_000.0, "PAS-B-EST-03", False),
            RolloInventario(3, "TEL-DRIL-C",  "Dril Algodon Industrial", "Dril",    2,  75.0,  0.0,  120.0, 19_800.0, "PAS-A-EST-04", False),
            RolloInventario(4, "TEL-SEDA-D",  "Seda Italiana Cruda",     "Seda",    3,  90.0,  0.0,  60.0,  46_000.0, "PAS-C-EST-02", True),
        ]
        self._sig_id = 5
        self._kardex = [
            MovimientoKardex(1, "TEL-LINO-A", "ENTRADA_COMPRA", 460.5, "REM-001", "Carga inicial de rollos", "sistema", 420.5),
        ]
        self._sig_kardex_id = 2

    def verificar_disponibilidad(self, fuente: str = "BD_INVENTARIO", forzar_falla: bool = False) -> None:
        env_falla = os.getenv("SIMULAR_FALLA_SERVIDOR", "").strip().lower() in {"1", "true", "si", "sí"}
        if SIMULAR_FALLA_SERVIDOR or self.simular_falla_servidor or forzar_falla or env_falla:
            incidente = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "codigo": "503_DEPENDENCIA_NO_DISPONIBLE",
                "fuente": fuente,
                "detalle": f"Indisponibilidad simulada en {fuente}",
            }
            self._incidentes.append(incidente)
            raise ConnectionError(f"503: Servicio o persistencia '{fuente}' no disponible temporalmente")

    def crear_snapshot(self) -> tuple[Any, Any, int, int]:
        return (
            copy.deepcopy(self._datos),
            copy.deepcopy(self._kardex),
            self._sig_id,
            self._sig_kardex_id,
        )

    def restaurar_snapshot(self, snapshot: tuple[Any, Any, int, int]) -> None:
        self._datos, self._kardex, self._sig_id, self._sig_kardex_id = snapshot

    def registrar_bitacora(self, accion: str, recurso: str, usuario: str) -> dict[str, Any]:
        evento = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "modulo": "MOD-01",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    # ── Consultas y CRUD ──────────────────────────────────────

    def obtener_todos(self) -> list[RolloInventario]:
        return self._datos.copy()

    def obtener_por_id(self, id: int) -> Optional[RolloInventario]:
        return next((r for r in self._datos if r.id == id), None)

    def obtener_por_codigo(self, codigo_tela: str) -> Optional[RolloInventario]:
        busqueda = codigo_tela.strip().upper()
        return next((r for r in self._datos if r.codigo_tela == busqueda), None)

    def obtener_stock_critico(self) -> list[RolloInventario]:
        return [r for r in self._datos if r.esta_en_stock_critico()]

    def obtener_kardex(self, codigo_tela: Optional[str] = None) -> list[MovimientoKardex]:
        if not codigo_tela:
            return self._kardex.copy()
        busq = codigo_tela.strip().upper()
        return [m for m in self._kardex if m.codigo_tela == busq]

    def crear_existencia(
        self,
        codigo_tela: str,
        nombre_tela: str,
        tipo_tela: str,
        rollos_cerrados: int,
        metros_disponibles: float,
        stock_minimo_metros: float,
        costo_metro: float,
        estante: str,
        en_cuarentena: bool,
    ) -> RolloInventario:
        nuevo = RolloInventario(
            id                  = self._sig_id,
            codigo_tela         = codigo_tela,
            nombre_tela         = nombre_tela,
            tipo_tela           = tipo_tela,
            rollos_cerrados     = rollos_cerrados,
            metros_disponibles  = metros_disponibles,
            metros_reservados   = 0.0,
            stock_minimo_metros = stock_minimo_metros,
            costo_metro         = costo_metro,
            estante             = estante,
            en_cuarentena       = en_cuarentena,
        )
        self._datos.append(nuevo)
        self._sig_id += 1
        return nuevo

    def actualizar_existencia(self, id: int, **campos: Any) -> Optional[RolloInventario]:
        rollo = self.obtener_por_id(id)
        if not rollo:
            return None
        for k, v in campos.items():
            if hasattr(rollo, k):
                setattr(rollo, k, v)
        return rollo

    def eliminar_existencia(self, id: int) -> bool:
        rollo = self.obtener_por_id(id)
        if not rollo:
            return False
        self._datos.remove(rollo)
        return True

    def registrar_kardex(
        self,
        codigo_tela: str,
        tipo_movimiento: str,
        metros: float,
        referencia_origen: str,
        motivo: str,
        usuario_responsable: str,
        saldo_posterior: float,
    ) -> MovimientoKardex:
        mov = MovimientoKardex(
            id                  = self._sig_kardex_id,
            codigo_tela         = codigo_tela,
            tipo_movimiento     = tipo_movimiento,
            metros              = metros,
            referencia_origen   = referencia_origen,
            motivo              = motivo,
            usuario_responsable = usuario_responsable,
            saldo_posterior     = saldo_posterior,
        )
        self._kardex.append(mov)
        self._sig_kardex_id += 1
        return mov

    # ── APIs Internas (AIN) expuestas a otros módulos (Tabla 6) ──

    def ain_consultar_stock_disponible(self, codigo_tela: str) -> Optional[RolloInventario]:
        self.verificar_disponibilidad("AIN_ConsultarStockDisponible")
        return self.obtener_por_codigo(codigo_tela)

    def ain_consultar_costo_compra(self, codigo_tela: str) -> Optional[float]:
        self.verificar_disponibilidad("AIN_ConsultarCostoCompra")
        rollo = self.obtener_por_codigo(codigo_tela)
        return rollo.costo_metro if rollo else None

    def ain_reservar_tela_pedido(self, codigo_tela: str, metros: float, pedido_ref: str) -> RolloInventario:
        self.verificar_disponibilidad("AIN_ReservarTelaPedido")
        rollo = self.obtener_por_codigo(codigo_tela)
        rollo.metros_disponibles = round(rollo.metros_disponibles - metros, 2)
        rollo.metros_reservados = round(rollo.metros_reservados + metros, 2)
        self.registrar_kardex(rollo.codigo_tela, "RESERVA_PEDIDO", metros, pedido_ref, "Reserva automática de pedido", "MOD-05", rollo.metros_disponibles)
        return rollo

    def ain_liberar_tela_cancelada(self, codigo_tela: str, metros: float, pedido_ref: str) -> Optional[RolloInventario]:
        self.verificar_disponibilidad("AIN_LiberarTelaCancelada")
        rollo = self.obtener_por_codigo(codigo_tela)
        if not rollo:
            return None
        liberar = min(rollo.metros_reservados, metros)
        rollo.metros_reservados = round(max(0.0, rollo.metros_reservados - liberar), 2)
        rollo.metros_disponibles = round(rollo.metros_disponibles + metros, 2)
        self.registrar_kardex(rollo.codigo_tela, "LIBERACION_PEDIDO", metros, pedido_ref, "Liberación por cancelación de pedido", "MOD-05", rollo.metros_disponibles)
        return rollo

    def ain_descargar_kardex_definitivo(self, codigo_tela: str, metros: float, factura_ref: str) -> Optional[RolloInventario]:
        self.verificar_disponibilidad("AIN_DescargarKardexDefinitivo")
        rollo = self.obtener_por_codigo(codigo_tela)
        if not rollo:
            return None
        if rollo.metros_reservados >= metros:
            rollo.metros_reservados = round(rollo.metros_reservados - metros, 2)
        else:
            restante = metros - rollo.metros_reservados
            rollo.metros_reservados = 0.0
            rollo.metros_disponibles = round(max(0.0, rollo.metros_disponibles - restante), 2)
        self.registrar_kardex(rollo.codigo_tela, "DESCARGA_FACTURA", metros, factura_ref, "Salida definitiva por facturación", "MOD-07", rollo.metros_disponibles)
        return rollo

    def ain_reintegrar_por_nota_credito(self, codigo_tela: str, metros: float, nota_ref: str) -> Optional[RolloInventario]:
        self.verificar_disponibilidad("AIN_ReintegrarPorNotaCredito")
        rollo = self.obtener_por_codigo(codigo_tela)
        if not rollo:
            return None
        rollo.metros_disponibles = round(rollo.metros_disponibles + metros, 2)
        self.registrar_kardex(rollo.codigo_tela, "REINGRESO_DEVOLUCION", metros, nota_ref, "Reingreso por Nota Crédito", "MOD-07", rollo.metros_disponibles)
        return rollo

    def ain_actualizar_corte_kardex(self, rollo_id: int, delta_metros: float, corte_ref: str) -> Optional[RolloInventario]:
        self.verificar_disponibilidad("AIN_ActualizarCorteKardex")
        rollo = self.obtener_por_id(rollo_id)
        if not rollo:
            return None
        rollo.metros_disponibles = round(rollo.metros_disponibles + delta_metros, 2)
        tipo = "AJUSTE_CONTEO" if delta_metros >= 0 else "DESCARGA_FACTURA"
        self.registrar_kardex(rollo.codigo_tela, tipo, abs(delta_metros), corte_ref, "Actualización de Kardex por corte/reversión", "MOD-02", rollo.metros_disponibles)
        return rollo


inventario_repository = InventarioRepository()
