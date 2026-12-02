# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-05: Cotizaciones, Pedidos y Despachos
# Historias: HU-009 (FUN-057..063), HU-010 (FUN-064..070), HU-011 (FUN-071..077)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_13_MODALIDADES_VENTA = {"MAYORISTA", "DETAL"}
PAR_14_ESTADOS_PEDIDO = {
    "COTIZADO",
    "RESERVADO",
    "EN_ALISTAMIENTO",
    "EMPACADO",
    "DESPACHADO",
    "ENTREGADO",
    "CANCELADO",
}
PAR_15_ACCIONES_DESPACHO = {
    "ASIGNAR_GUIA",          # FUN-071
    "CONFIRMAR_EMPAQUE",     # FUN-070
    "CAMBIAR_DIRECCION",     # FUN-073
    "REGISTRAR_ENTREGA",     # FUN-072
    "CONSULTAR_PENDIENTES",  # FUN-074
}
PAR_16_ROLES_PEDIDOS = {"ASESOR_COMERCIAL", "COORDINADOR_LOGISTICO", "ADMINISTRADOR_COMERCIAL"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class CotizacionIn(BaseModel):
    codigo_cotizacion:   str   = Field(..., description="Código único de la cotización comercial (ej. COT-2026-01)")
    cliente_id:          int   = Field(..., description="ID del cliente en MOD-04")
    codigo_tela:         str   = Field(..., description="Código de la tela a cotizar")
    modalidad_venta:     str   = Field(..., description="Modalidad permitida (MAYORISTA o DETAL)")
    metros_cotizados:    float = Field(..., description="Cantidad en metros cotizada")
    precio_metro:        Optional[float] = Field(default=None, description="Precio por metro (si se omite se consulta de MOD-06)")
    referencia_comercial:str   = Field(default="REF-COMERCIAL-OK", description="Referencia comercial verificada (FUN-058)")
    vigencia_dias:       int   = Field(default=15, description="Días de validez de la propuesta comercial")
    usuario_responsable: str   = Field(default="asesor_comercial", description="Asesor comercial responsable")
    rol_usuario:         str   = Field(default="ASESOR_COMERCIAL", description="Rol asesor comercial")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_cotizacion": "COT-2026-010",
                "cliente_id": 1,
                "codigo_tela": "TEL-LINO-A",
                "modalidad_venta": "MAYORISTA",
                "metros_cotizados": 60.0,
                "vigencia_dias": 15,
                "usuario_responsable": "asesor_comercial",
                "rol_usuario": "ASESOR_COMERCIAL",
            }
        }
    )


class PedidoIn(BaseModel):
    codigo_pedido:       str            = Field(..., description="Consecutivo único del pedido (ej. PED-2026-001)")
    cliente_id:          int            = Field(..., description="ID del cliente comprador")
    codigo_tela:         str            = Field(..., description="Código de tela solicitada")
    modalidad_venta:     str            = Field(..., description="Modalidad permitida (MAYORISTA o DETAL)")
    metros_solicitados:  float          = Field(..., description="Cantidad de metros del pedido")
    precio_metro:        float          = Field(..., description="Precio unitario pactado por metro en COP")
    direccion_despacho:  str            = Field(..., description="Dirección física de entrega")
    cotizacion_origen:   Optional[str]  = Field(default=None, description="Código de cotización convertida (FUN-064)")
    venta_a_credito:     bool           = Field(default=True, description="Indica si valida y compromete cupo de crédito")
    urgente:             bool           = Field(default=False, description="Prioridad urgente de alistamiento (FUN-068)")
    entregas_parciales:  int            = Field(default=1, description="Número de entregas programadas (FUN-069)")
    usuario_responsable: str            = Field(default="asesor_comercial", description="Asesor comercial")
    rol_usuario:         str            = Field(default="ASESOR_COMERCIAL", description="Rol asesor comercial")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_pedido": "PED-2026-015",
                "cliente_id": 1,
                "codigo_tela": "TEL-DENIM-B",
                "modalidad_venta": "MAYORISTA",
                "metros_solicitados": 60.0,
                "precio_metro": 34000.0,
                "direccion_despacho": "Parque Industrial Etapa 1 Bodega 4, Bucaramanga",
                "venta_a_credito": True,
                "urgente": False,
                "entregas_parciales": 1,
                "usuario_responsable": "asesor_comercial",
                "rol_usuario": "ASESOR_COMERCIAL",
            }
        }
    )


class DespachoIn(BaseModel):
    pedido_id:           int            = Field(..., description="ID del pedido sobre el cual operar logística")
    accion_despacho:     str            = Field(..., description="Acción permitida (ASIGNAR_GUIA, CONFIRMAR_EMPAQUE, CAMBIAR_DIRECCION, REGISTRAR_ENTREGA)")
    guia_transporte:     Optional[str]  = Field(default=None, description="Número de guía asignada (FUN-071)")
    bultos_empacados:    Optional[int]  = Field(default=None, description="Cantidad de bultos confirmados (FUN-070)")
    nueva_direccion:     Optional[str]  = Field(default=None, description="Nueva dirección si accion_despacho=CAMBIAR_DIRECCION")
    usuario_responsable: str            = Field(default="coordinador_logistico", description="Coordinador logístico")
    rol_usuario:         str            = Field(default="COORDINADOR_LOGISTICO", description="Rol logístico")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "pedido_id": 1,
                "accion_despacho": "ASIGNAR_GUIA",
                "guia_transporte": "GUIA-TCC-202699",
                "usuario_responsable": "coordinador_logistico",
                "rol_usuario": "COORDINADOR_LOGISTICO",
            }
        }
    )


class CancelacionPedidoIn(BaseModel):
    motivo:              str = Field(..., description="Motivo de cancelación y liberación de tela (API-024)")
    usuario_responsable: str = Field(default="asesor_comercial", description="Responsable de cancelación")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "motivo": "Solicitud de cambio de referencia por parte del cliente",
                "usuario_responsable": "asesor_comercial",
            }
        }
    )


class UrgenciaPedidoPatchIn(BaseModel):
    urgente: bool = Field(..., description="Marca o desmarca urgencia logística")

    model_config = ConfigDict(json_schema_extra={"example": {"urgente": True}})


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class PedidoOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje de resultado")
    data:    dict[str, Any] = Field(..., description="Datos de cotización, pedido o despacho y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class CotizacionComercial:
    def __init__(
        self,
        id: int,
        codigo_cotizacion: str,
        cliente_id: int,
        cliente_nombre: str,
        codigo_tela: str,
        modalidad_venta: str,
        metros_cotizados: float,
        precio_metro: float,
        vigencia_dias: int = 15,
        estado: str = "VIGENTE",
    ):
        self.id                = id
        self.codigo_cotizacion = codigo_cotizacion.strip().upper()
        self.cliente_id        = cliente_id
        self.cliente_nombre    = cliente_nombre
        self.codigo_tela       = codigo_tela.strip().upper()
        self.modalidad_venta   = modalidad_venta.strip().upper()
        self.metros_cotizados  = round(metros_cotizados, 2)
        self.precio_metro      = round(precio_metro, 2)
        self.vigencia_dias     = vigencia_dias
        self.estado            = estado

    def calcular_subtotal(self) -> float:
        return round(self.metros_cotizados * self.precio_metro, 2)

    def calcular_flete(self) -> float:
        return 0.0 if self.calcular_subtotal() >= 2_000_000 else 45_000.0

    def to_response(self) -> dict[str, Any]:
        sub = self.calcular_subtotal()
        flete = self.calcular_flete()
        return {
            "id":                self.id,
            "codigo_cotizacion": self.codigo_cotizacion,
            "cliente_id":        self.cliente_id,
            "cliente_nombre":    self.cliente_nombre,
            "codigo_tela":       self.codigo_tela,
            "modalidad_venta":   self.modalidad_venta,
            "metros_cotizados":  self.metros_cotizados,
            "precio_metro":      self.precio_metro,
            "subtotal":          sub,
            "flete_estimado":    flete,
            "total_cotizado":    round(sub + flete, 2),
            "vigencia_dias":     self.vigencia_dias,
            "estado":            self.estado,
        }


class PedidoComercial:
    def __init__(
        self,
        id: int,
        codigo_pedido: str,
        cliente_id: int,
        cliente_nombre: str,
        codigo_tela: str,
        modalidad_venta: str,
        metros_solicitados: float,
        precio_metro: float,
        direccion_despacho: str,
        estado: str = "RESERVADO",
        urgente: bool = False,
        venta_a_credito: bool = True,
        guia_transporte: Optional[str] = None,
        bultos_empacados: int = 1,
        entregas_parciales: int = 1,
    ):
        self.id                 = id
        self.codigo_pedido      = codigo_pedido.strip().upper()
        self.cliente_id         = cliente_id
        self.cliente_nombre     = cliente_nombre
        self.codigo_tela        = codigo_tela.strip().upper()
        self.modalidad_venta    = modalidad_venta.strip().upper()
        self.metros_solicitados = round(metros_solicitados, 2)
        self.precio_metro       = round(precio_metro, 2)
        self.direccion_despacho = direccion_despacho.strip()
        self.estado             = estado.strip().upper()
        self.urgente            = urgente
        self.venta_a_credito    = venta_a_credito
        self.guia_transporte    = guia_transporte
        self.bultos_empacados   = bultos_empacados
        self.entregas_parciales = entregas_parciales

    def calcular_subtotal(self) -> float:
        return round(self.metros_solicitados * self.precio_metro, 2)

    def calcular_flete(self) -> float:
        base = 0.0 if self.calcular_subtotal() >= 2_000_000 else 45_000.0
        recargo = 35_000.0 if self.urgente else 0.0
        return round(base + recargo, 2)

    def calcular_total(self) -> float:
        return round(self.calcular_subtotal() + self.calcular_flete(), 2)

    def tiene_reserva_activa(self) -> bool:
        return self.estado in {"RESERVADO", "EN_ALISTAMIENTO", "EMPACADO"}

    def to_response(self) -> dict[str, Any]:
        sub = self.calcular_subtotal()
        flete = self.calcular_flete()
        return {
            "id":                 self.id,
            "codigo_pedido":      self.codigo_pedido,
            "cliente_id":         self.cliente_id,
            "cliente_nombre":     self.cliente_nombre,
            "codigo_tela":        self.codigo_tela,
            "modalidad_venta":    self.modalidad_venta,
            "metros_solicitados": self.metros_solicitados,
            "precio_metro":       self.precio_metro,
            "subtotal":           sub,
            "costo_flete":        flete,
            "total_pedido":       round(sub + flete, 2),
            "direccion_despacho": self.direccion_despacho,
            "estado":             self.estado,
            "urgente":            self.urgente,
            "venta_a_credito":    self.venta_a_credito,
            "guia_transporte":    self.guia_transporte,
            "bultos_empacados":   self.bultos_empacados,
            "entregas_parciales": self.entregas_parciales,
            "tela_reservada":     self.tiene_reserva_activa(),
        }
