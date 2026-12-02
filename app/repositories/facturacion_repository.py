# ─────────────────────────────────────────────────────────────
# CAPA REPOSITORIO — MOD-07: Facturación Electrónica y Cartera
# Persistencia en memoria (_seed), bitácora auditable y simulación 503
# para servicios externos AEX (DIAN y notificación electrónica).
# ─────────────────────────────────────────────────────────────

import copy
import os
from datetime import datetime, timezone
from typing import Any, Optional
from app.domain.facturacion import DocumentoElectronico

SIMULAR_FALLA_SERVIDOR: bool = False


class FacturacionRepository:

    def __init__(self):
        self.simular_falla_servidor: bool = False
        self._documentos: list[DocumentoElectronico] = []
        self._pagos: list[dict[str, Any]] = []
        self._bitacora: list[dict[str, Any]] = []
        self._incidentes: list[dict[str, Any]] = []
        self._sig_doc_id: int = 1
        self._sig_pago_id: int = 1
        self._seed()

    def _seed(self) -> None:
        self._documentos = [
            DocumentoElectronico(1, "FEV-1001", "FACTURA_ELECTRONICA", 1, "900452180-3", "Confecciones Santander Sas",      "Bucaramanga",   2_500_000.0, 2_888_350.0, False, True,  "VALIDADA",  1, "TEL-LINO-A",  40.0),
            DocumentoElectronico(2, "FEV-1002", "FACTURA_ELECTRONICA", 2, "804019220-7", "Boutique Moda Real",              "Floridablanca", 1_800_000.0, 800_000.0,   False, True,  "VALIDADA",  2, "TEL-DENIM-B", 18.5),
            DocumentoElectronico(3, "FEV-1003", "FACTURA_ELECTRONICA", 3, "901334910-5", "Dotaciones Industriales Oriente", "Giron",         950_000.0,   0.0,         True,  False, "PENDIENTE", None, "TEL-DRIL-C", 25.0),
        ]
        self._sig_doc_id = 4

    def verificar_disponibilidad(self, fuente: str = "AEX_PASARELA_DIAN", forzar_falla: bool = False) -> None:
        env_falla = os.getenv("SIMULAR_FALLA_SERVIDOR", "").strip().lower() in {"1", "true", "si", "sí"}
        if SIMULAR_FALLA_SERVIDOR or self.simular_falla_servidor or forzar_falla or env_falla:
            self._incidentes.append({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "codigo": "503_DEPENDENCIA_NO_DISPONIBLE",
                "fuente": fuente,
            })
            raise ConnectionError(f"503: Servicio externo o repositorio '{fuente}' no disponible temporalmente")

    def crear_snapshot(self) -> tuple[Any, Any, int, int]:
        return (
            copy.deepcopy(self._documentos),
            copy.deepcopy(self._pagos),
            self._sig_doc_id,
            self._sig_pago_id,
        )

    def restaurar_snapshot(self, snapshot: tuple[Any, Any, int, int]) -> None:
        self._documentos, self._pagos, self._sig_doc_id, self._sig_pago_id = snapshot

    def registrar_bitacora(self, accion: str, recurso: str, usuario: str) -> dict[str, Any]:
        evento = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "modulo": "MOD-07",
            "accion": accion,
            "recurso": recurso,
            "usuario": usuario,
        }
        self._bitacora.append(evento)
        return evento

    def aex_transmitir_dian(self, numero_documento: str, forzar_falla: bool = False) -> dict[str, str]:
        self.verificar_disponibilidad("AEX_DIAN_FACTURACION", forzar_falla=forzar_falla)
        return {
            "estado_transmision": "VALIDADA",
            "protocolo": "UBL-2.1-DIAN",
            "acuse": f"DIAN-OK-{numero_documento}",
        }

    def obtener_todos(self) -> list[DocumentoElectronico]:
        return self._documentos.copy()

    def obtener_por_id(self, id: int) -> Optional[DocumentoElectronico]:
        return next((d for d in self._documentos if d.id == id), None)

    def obtener_por_numero(self, numero: str) -> Optional[DocumentoElectronico]:
        busq = numero.strip().upper()
        return next((d for d in self._documentos if d.numero_documento == busq), None)

    def obtener_pendientes_cobro(self) -> list[DocumentoElectronico]:
        return [d for d in self._documentos if d.calcular_saldo_pendiente() > 0]

    def crear_documento(
        self,
        numero_documento: str,
        tipo_documento: str,
        cliente_id: int,
        nit_cliente: str,
        cliente_nombre: str,
        ciudad_fiscal: str,
        subtotal_gravable: float,
        valor_abonado: float,
        exento_iva: bool,
        aplica_ica_municipal: bool,
        estado_dian: str,
        pedido_id: Optional[int],
        codigo_tela: Optional[str],
        metros_facturados: float,
    ) -> DocumentoElectronico:
        nuevo = DocumentoElectronico(
            id                   = self._sig_doc_id,
            numero_documento     = numero_documento,
            tipo_documento       = tipo_documento,
            cliente_id           = cliente_id,
            nit_cliente          = nit_cliente,
            cliente_nombre       = cliente_nombre,
            ciudad_fiscal        = ciudad_fiscal,
            subtotal_gravable    = subtotal_gravable,
            valor_abonado        = valor_abonado,
            exento_iva           = exento_iva,
            aplica_ica_municipal = aplica_ica_municipal,
            estado_dian          = estado_dian,
            pedido_id            = pedido_id,
            codigo_tela          = codigo_tela,
            metros_facturados    = metros_facturados,
        )
        self._documentos.append(nuevo)
        self._sig_doc_id += 1
        return nuevo

    def registrar_pago(
        self,
        documento: DocumentoElectronico,
        valor_pago: float,
        medio_pago: str,
        correo_notificacion: str,
        usuario_responsable: str,
    ) -> dict[str, Any]:
        documento.valor_abonado = round(documento.valor_abonado + valor_pago, 2)
        recibo = {
            "id": self._sig_pago_id,
            "documento_id": documento.id,
            "numero_documento": documento.numero_documento,
            "valor_pago": round(valor_pago, 2),
            "medio_pago": medio_pago,
            "saldo_restante": documento.calcular_saldo_pendiente(),
            "correo_notificado": correo_notificacion,
            "usuario_responsable": usuario_responsable,
            "fecha": datetime.now(timezone.utc).isoformat(),
        }
        self._pagos.append(recibo)
        self._sig_pago_id += 1
        return recibo

    def eliminar_documento(self, id: int) -> bool:
        doc = self.obtener_por_id(id)
        if not doc:
            return False
        self._documentos.remove(doc)
        return True


facturacion_repository = FacturacionRepository()
