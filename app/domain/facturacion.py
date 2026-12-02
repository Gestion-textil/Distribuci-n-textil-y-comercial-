# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-07: Facturación Electrónica y Cartera
# Historias: HU-014 (FUN-092..098) y HU-015 (FUN-099..105)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_20_TIPOS_DOCUMENTO = {"FACTURA_ELECTRONICA", "NOTA_CREDITO", "NOTA_DEBITO"}
PAR_21_ESTADOS_DIAN = {"VALIDADA", "PENDIENTE", "RECHAZADA"}
PAR_22_MEDIOS_PAGO = {"TRANSFERENCIA", "EFECTIVO", "CONSIGNACION", "CHEQUE"}
PAR_23_ROLES_FACTURACION = {"FACTURADOR", "AUXILIAR_CARTERA", "CONTADOR"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class DocumentoElectronicoIn(BaseModel):
    numero_documento:    str            = Field(..., description="Consecutivo fiscal único (ej. FEV-1005 o NCE-0102)")
    tipo_documento:      str            = Field(default="FACTURA_ELECTRONICA", description="Tipo permitido: FACTURA_ELECTRONICA, NOTA_CREDITO o NOTA_DEBITO")
    cliente_id:          int            = Field(..., description="ID del cliente receptor en MOD-04")
    pedido_id:           Optional[int]  = Field(default=None, description="ID del pedido asociado en MOD-05")
    codigo_tela:         Optional[str]  = Field(default=None, description="Código de tela para ajuste de Kardex")
    metros_facturados:   float          = Field(default=0.0, description="Metros facturados o devueltos por nota crédito")
    subtotal_gravable:   Optional[float]= Field(default=None, description="Subtotal gravable (si se envía pedido_id puede tomarse del pedido)")
    exento_iva:          bool           = Field(default=False, description="Exención de IVA para régimen especial (FUN-100)")
    aplica_ica_municipal:bool           = Field(default=True, description="Calcula retención de ICA municipal 0.966% (FUN-099)")
    motivo_nota:         Optional[str]  = Field(default=None, description="Motivo obligatorio para NOTA_CREDITO o NOTA_DEBITO")
    usuario_responsable: str            = Field(default="facturador_dian", description="Facturador responsable")
    rol_usuario:         str            = Field(default="FACTURADOR", description="Rol de facturación electrónica")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "numero_documento": "FEV-1010",
                "tipo_documento": "FACTURA_ELECTRONICA",
                "cliente_id": 1,
                "pedido_id": 1,
                "exento_iva": False,
                "aplica_ica_municipal": True,
                "usuario_responsable": "facturador_dian",
                "rol_usuario": "FACTURADOR",
            }
        }
    )


class MovimientoCarteraIn(BaseModel):
    documento_id:        int   = Field(..., description="ID de la factura electrónica sobre la cual aplicar pago/abono")
    valor_pago:          float = Field(..., description="Monto pagado de contado o abonado a crédito (FUN-102/103)")
    medio_pago:          str   = Field(default="TRANSFERENCIA", description="Medio de pago permitido: TRANSFERENCIA, EFECTIVO, CONSIGNACION o CHEQUE")
    correo_notificacion: str   = Field(default="cartera@cliente.co", description="Correo para envío de comprobante/estado de cuenta (FUN-105)")
    usuario_responsable: str   = Field(default="auxiliar_cartera", description="Auxiliar de cartera")
    rol_usuario:         str   = Field(default="AUXILIAR_CARTERA", description="Rol auxiliar de cartera")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "documento_id": 2,
                "valor_pago": 500000.0,
                "medio_pago": "TRANSFERENCIA",
                "correo_notificacion": "pagos@modareal.co",
                "usuario_responsable": "auxiliar_cartera",
                "rol_usuario": "AUXILIAR_CARTERA",
            }
        }
    )


class EstadoDianPatchIn(BaseModel):
    estado_dian: str = Field(..., description="Nuevo estado permitido: VALIDADA, PENDIENTE o RECHAZADA")

    model_config = ConfigDict(json_schema_extra={"example": {"estado_dian": "VALIDADA"}})


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class FacturacionOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje de resultado")
    data:    dict[str, Any] = Field(..., description="Documento electrónico, impuestos, CUFE, cartera y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class DocumentoElectronico:
    def __init__(
        self,
        id: int,
        numero_documento: str,
        tipo_documento: str,
        cliente_id: int,
        nit_cliente: str,
        cliente_nombre: str,
        ciudad_fiscal: str,
        subtotal_gravable: float,
        valor_abonado: float = 0.0,
        exento_iva: bool = False,
        aplica_ica_municipal: bool = True,
        estado_dian: str = "VALIDADA",
        pedido_id: Optional[int] = None,
        codigo_tela: Optional[str] = None,
        metros_facturados: float = 0.0,
    ):
        self.id                   = id
        self.numero_documento     = numero_documento.strip().upper()
        self.tipo_documento       = tipo_documento.strip().upper()
        self.cliente_id           = cliente_id
        self.nit_cliente          = nit_cliente
        self.cliente_nombre       = cliente_nombre
        self.ciudad_fiscal        = ciudad_fiscal
        self.subtotal_gravable    = round(subtotal_gravable, 2)
        self.valor_abonado        = round(valor_abonado, 2)
        self.exento_iva           = exento_iva
        self.aplica_ica_municipal = aplica_ica_municipal
        self.estado_dian          = estado_dian.strip().upper()
        self.pedido_id            = pedido_id
        self.codigo_tela          = codigo_tela
        self.metros_facturados    = round(metros_facturados, 2)

    def calcular_iva(self) -> float:
        if self.exento_iva:
            return 0.0
        return round(self.subtotal_gravable * 0.19, 2)

    def calcular_retencion_fuente(self) -> float:
        if self.subtotal_gravable >= 1_271_000:
            return round(self.subtotal_gravable * 0.025, 2)
        return 0.0

    def calcular_retencion_ica(self) -> float:
        if self.aplica_ica_municipal and self.subtotal_gravable >= 1_271_000:
            return round(self.subtotal_gravable * 0.00966, 2)
        return 0.0

    def calcular_total_neto(self) -> float:
        return round(
            self.subtotal_gravable
            + self.calcular_iva()
            - self.calcular_retencion_fuente()
            - self.calcular_retencion_ica(),
            2,
        )

    def calcular_saldo_pendiente(self) -> float:
        if self.tipo_documento == "NOTA_CREDITO":
            return 0.0
        return round(max(0.0, self.calcular_total_neto() - self.valor_abonado), 2)

    def generar_cufe(self) -> str:
        return f"CUFE-DIAN-{self.numero_documento}-{self.id:04d}"

    def generar_xml_resumen(self) -> str:
        return f"<Invoice id='{self.numero_documento}' nit='{self.nit_cliente}' total='{self.calcular_total_neto()}'/>"

    def to_response(self) -> dict[str, Any]:
        iva = self.calcular_iva()
        retefuente = self.calcular_retencion_fuente()
        reteica = self.calcular_retencion_ica()
        total_neto = self.calcular_total_neto()
        saldo = self.calcular_saldo_pendiente()
        return {
            "id":                   self.id,
            "numero_documento":     self.numero_documento,
            "tipo_documento":       self.tipo_documento,
            "cliente_id":           self.cliente_id,
            "nit_cliente":          self.nit_cliente,
            "cliente_nombre":       self.cliente_nombre,
            "ciudad_fiscal":        self.ciudad_fiscal,
            "pedido_id":            self.pedido_id,
            "codigo_tela":          self.codigo_tela,
            "metros_facturados":    self.metros_facturados,
            "subtotal_gravable":    self.subtotal_gravable,
            "valor_iva":            iva,
            "retencion_fuente":     retefuente,
            "retencion_ica":        reteica,
            "total_neto":           total_neto,
            "valor_abonado":        self.valor_abonado,
            "saldo_pendiente":      saldo,
            "pagada":               saldo == 0.0,
            "exento_iva":           self.exento_iva,
            "estado_dian":          self.estado_dian,
            "cufe":                 self.generar_cufe(),
            "xml_electronico":      self.generar_xml_resumen(),
        }
