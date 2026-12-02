# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-04: Clientes, Perfil Fiscal RUT y Créditos
# Persistencia en memoria (_seed), bitácora auditable y simulación 503
# para APIs internas (AIN-03, AIN-07, AIN-11).
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.clientes import ClienteComercial

SIMULAR_FALLA_SERVIDOR: bool = False


class ClientesRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._datos: list[ClienteComercial] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._datos = [
            ClienteComercial(1, "900452180-3", "Confecciones Santander Sas",      "Bucaramanga",   "Parque Industrial Etapa 1", "Ana Gómez",   "MAYORISTA",      25_000_000.0, 8_500_000.0,  60, False),
            ClienteComercial(2, "804019220-7", "Boutique Moda Real",              "Floridablanca", "Carrera 27 Cañaveral",      "Luis Duarte", "DETALLISTA",     5_000_000.0,  1_200_000.0,  30, False),
            ClienteComercial(3, "901334910-5", "Dotaciones Industriales Oriente", "Giron",         "Zona Industrial Chimita",   "Marta Ruiz",  "CONFECCIONISTA", 15_000_000.0, 14_500_000.0, 45, True),
        ]
        self._sig_id = 4

    def verificar_disponibilidad(self, fuente: str = "BD_CLIENTES", forzar_falla: bool = False) -> None:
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
            "modulo": "MOD-04",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    def obtener_todos(self) -> list[ClienteComercial]:
        return self._datos.copy()

    def obtener_por_id(self, id: int) -> Optional[ClienteComercial]:
        return next((c for c in self._datos if c.id == id), None)

    def obtener_por_nit(self, nit: str) -> Optional[ClienteComercial]:
        busq = nit.strip()
        return next((c for c in self._datos if c.nit == busq), None)

    def crear_cliente(
        self,
        nit: str,
        razon_social: str,
        ciudad: str,
        direccion_fiscal: str,
        contacto_empresa: str,
        tipo_cliente: str,
        cupo_credito: float,
        cupo_usado: float,
        dias_plazo: int,
        en_mora: bool,
    ) -> ClienteComercial:
        nuevo = ClienteComercial(
            id               = self._sig_id,
            nit              = nit,
            razon_social     = razon_social,
            ciudad           = ciudad,
            direccion_fiscal = direccion_fiscal,
            contacto_empresa = contacto_empresa,
            tipo_cliente     = tipo_cliente,
            cupo_credito     = cupo_credito,
            cupo_usado       = cupo_usado,
            dias_plazo       = dias_plazo,
            en_mora          = en_mora,
        )
        self._datos.append(nuevo)
        self._sig_id += 1
        return nuevo

    def eliminar_cliente(self, id: int) -> bool:
        cliente = self.obtener_por_id(id)
        if not cliente:
            return False
        self._datos.remove(cliente)
        return True

    # ── APIs Internas (AIN) expuestas a MOD-05 y MOD-07 (Tabla 6) ──

    def ain_validar_estado_credito(self, cliente_id: int, monto_total: float) -> tuple[bool, str, Optional[ClienteComercial]]:
        self.verificar_disponibilidad("AIN_ValidarEstadoCredito")
        cliente = self.obtener_por_id(cliente_id)
        if not cliente:
            return False, "CLIENTE_NO_ENCONTRADO", None
        if cliente.en_mora:
            return False, "CLIENTE_EN_MORA", cliente
        if cliente.calcular_cupo_disponible() < monto_total:
            return False, "CUPO_INSUFICIENTE", cliente
        return True, "AUTORIZADO", cliente

    def ain_comprometer_cupo(self, cliente_id: int, monto: float) -> Optional[ClienteComercial]:
        self.verificar_disponibilidad("AIN_ComprometerCupo")
        cliente = self.obtener_por_id(cliente_id)
        if cliente:
            cliente.cupo_usado = round(cliente.cupo_usado + monto, 2)
        return cliente

    def ain_obtener_datos_fiscales(self, cliente_id: int) -> Optional[dict[str, Any]]:
        self.verificar_disponibilidad("AIN_ObtenerDatosFiscales")
        cliente = self.obtener_por_id(cliente_id)
        if not cliente:
            return None
        return {
            "cliente_id": cliente.id,
            "nit": cliente.nit,
            "razon_social": cliente.razon_social,
            "ciudad": cliente.ciudad,
            "direccion_fiscal": cliente.direccion_fiscal,
        }

    def ain_actualizar_cupo_por_pago(self, cliente_id: int, valor_pago: float) -> Optional[ClienteComercial]:
        self.verificar_disponibilidad("AIN_ActualizarCupoPorPago")
        cliente = self.obtener_por_id(cliente_id)
        if not cliente:
            return None
        cliente.cupo_usado = round(max(0.0, cliente.cupo_usado - valor_pago), 2)
        if cliente.cupo_usado == 0.0:
            cliente.en_mora = False
        return cliente


clientes_repository = ClientesRepository()
