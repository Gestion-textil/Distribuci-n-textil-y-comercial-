# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-04: Clientes, Perfil Fiscal RUT y Créditos
# Historias: HU-007 (FUN-043..049) y HU-008 (FUN-050..056)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_10_TIPOS_CLIENTE = {"MAYORISTA", "DETALLISTA", "CONFECCIONISTA", "ESPECIAL"}
PAR_11_ACCIONES_CREDITO = {
    "EVALUAR_CARTERA",      # FUN-050 / FUN-054
    "BLOQUEAR_MORA",        # FUN-051
    "DESBLOQUEAR_PAGO",     # FUN-052
    "MODIFICAR_PLAZO",      # FUN-053
    "ASIGNAR_CUPO",         # FUN-049 / API-019
    "CATEGORIZAR_CLIENTE",  # FUN-056
}
PAR_12_ROLES_CLIENTES = {"ADMINISTRADOR_COMERCIAL", "ANALISTA_CARTERA", "ASESOR_COMERCIAL"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class ClienteIn(BaseModel):
    nit:                 str   = Field(..., description="NIT o identificación tributaria RUT (ej. 900452180-3)")
    razon_social:        str   = Field(..., description="Razón social o nombre comercial")
    ciudad:              str   = Field(..., description="Ciudad fiscal del cliente")
    direccion_fiscal:    str   = Field(default="Zona Industrial", description="Dirección registrada en el RUT")
    contacto_empresa:    str   = Field(default="Gerencia Comercial", description="Contacto principal (FUN-055)")
    tipo_cliente:        str   = Field(..., description="Categoría permitida (MAYORISTA, DETALLISTA, CONFECCIONISTA, ESPECIAL)")
    cupo_credito:        float = Field(default=0.0, description="Cupo máximo de crédito autorizado en COP")
    cupo_usado:          float = Field(default=0.0, description="Cupo actualmente comprometido en COP")
    dias_plazo:          int   = Field(default=30, description="Días de plazo autorizados (0 a 120)")
    en_mora:             bool  = Field(default=False, description="Indica si presenta facturas vencidas")
    usuario_responsable: str   = Field(default="admin_comercial", description="Usuario responsable")
    rol_usuario:         str   = Field(default="ADMINISTRADOR_COMERCIAL", description="Rol comercial o de cartera")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nit": "900888444-1",
                "razon_social": "Textiles Del Oriente Sas",
                "ciudad": "Bucaramanga",
                "direccion_fiscal": "Carrera 33 # 45-10 Cabecera",
                "contacto_empresa": "Carolina Rueda",
                "tipo_cliente": "MAYORISTA",
                "cupo_credito": 18000000.0,
                "cupo_usado": 0.0,
                "dias_plazo": 60,
                "en_mora": False,
                "usuario_responsable": "admin_comercial",
                "rol_usuario": "ADMINISTRADOR_COMERCIAL",
            }
        }
    )


class EvaluacionCreditoIn(BaseModel):
    cliente_id:          int            = Field(..., description="ID del cliente a evaluar o ajustar")
    accion:              str            = Field(..., description="Operación permitida: EVALUAR_CARTERA, BLOQUEAR_MORA, DESBLOQUEAR_PAGO, MODIFICAR_PLAZO, ASIGNAR_CUPO o CATEGORIZAR_CLIENTE")
    nuevo_cupo:          Optional[float]= Field(default=None, description="Nuevo cupo autorizado cuando accion=ASIGNAR_CUPO")
    nuevos_dias_plazo:   Optional[int]  = Field(default=None, description="Nuevos días de plazo cuando accion=MODIFICAR_PLAZO")
    nuevo_tipo_cliente:  Optional[str]  = Field(default=None, description="Nueva categoría (MAYORISTA, DETALLISTA, CONFECCIONISTA, ESPECIAL) cuando accion=CATEGORIZAR_CLIENTE")
    monto_operacion:     float          = Field(default=0.0, description="Monto a evaluar contra el cupo disponible")
    observacion:         str            = Field(default="Evaluación de riesgo crediticio", description="Concepto del analista")
    usuario_responsable: str            = Field(default="analista_cartera", description="Analista de cartera")
    rol_usuario:         str            = Field(default="ANALISTA_CARTERA", description="Rol de cartera")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "cliente_id": 1,
                "accion": "EVALUAR_CARTERA",
                "monto_operacion": 3000000.0,
                "observacion": "Validación crediticia previa a pedido mayorista",
                "usuario_responsable": "analista_cartera",
                "rol_usuario": "ANALISTA_CARTERA",
            }
        }
    )


class PerfilFiscalIn(BaseModel):
    nit:              str = Field(..., description="NIT actualizado")
    razon_social:     str = Field(..., description="Razón social del RUT")
    ciudad:           str = Field(..., description="Ciudad fiscal")
    direccion_fiscal: str = Field(..., description="Dirección fiscal")
    contacto_empresa: str = Field(default="Contabilidad", description="Contacto tributario")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nit": "900452180-3",
                "razon_social": "Confecciones Santander Sas",
                "ciudad": "Bucaramanga",
                "direccion_fiscal": "Parque Industrial Etapa 1 Bodega 8",
                "contacto_empresa": "Departamento Contable",
            }
        }
    )


class CupoCreditoPutIn(BaseModel):
    cupo_credito:        float = Field(..., description="Nuevo cupo máximo autorizado")
    dias_plazo:          int   = Field(default=30, description="Días de plazo asociados")
    autorizado_por:      str   = Field(..., description="Analista o comité que aprueba")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "cupo_credito": 30000000.0,
                "dias_plazo": 60,
                "autorizado_por": "Comité de Crédito Comercial",
            }
        }
    )


class MoraPatchIn(BaseModel):
    en_mora: bool = Field(..., description="Estado de mora")
    motivo:  str  = Field(..., description="Motivo de bloqueo o levantamiento por pago")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "en_mora": False,
                "motivo": "Pago verificado y obligaciones al día",
            }
        }
    )


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class ClienteOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje de la operación")
    data:    dict[str, Any] = Field(..., description="Datos del cliente, cupo, estado crediticio y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class ClienteComercial:
    def __init__(
        self,
        id: int,
        nit: str,
        razon_social: str,
        ciudad: str,
        direccion_fiscal: str,
        contacto_empresa: str,
        tipo_cliente: str,
        cupo_credito: float,
        cupo_usado: float,
        dias_plazo: int,
        en_mora: bool = False,
    ):
        self.id               = id
        self.nit              = nit.strip()
        self.razon_social     = razon_social.strip().title()
        self.ciudad           = ciudad.strip().title()
        self.direccion_fiscal = direccion_fiscal.strip()
        self.contacto_empresa = contacto_empresa.strip().title()
        self.tipo_cliente     = tipo_cliente.strip().upper()
        self.cupo_credito     = round(cupo_credito, 2)
        self.cupo_usado       = round(cupo_usado, 2)
        self.dias_plazo       = dias_plazo
        self.en_mora          = en_mora

    def calcular_cupo_disponible(self) -> float:
        return round(max(0.0, self.cupo_credito - self.cupo_usado), 2)

    def habilitado_para_credito(self, monto_requerido: float = 0.0) -> bool:
        if self.en_mora:
            return False
        if monto_requerido > 0:
            return self.calcular_cupo_disponible() >= monto_requerido
        return self.calcular_cupo_disponible() > 0

    def emitir_paz_y_salvo(self) -> bool:
        return (not self.en_mora) and (self.cupo_usado == 0.0)

    def to_response(self) -> dict[str, Any]:
        disponible = self.calcular_cupo_disponible()
        return {
            "id":                 self.id,
            "nit":                self.nit,
            "razon_social":       self.razon_social,
            "ciudad":             self.ciudad,
            "direccion_fiscal":   self.direccion_fiscal,
            "contacto_empresa":   self.contacto_empresa,
            "tipo_cliente":       self.tipo_cliente,
            "cupo_credito":       self.cupo_credito,
            "cupo_usado":         self.cupo_usado,
            "cupo_disponible":    disponible,
            "dias_plazo":         self.dias_plazo,
            "en_mora":            self.en_mora,
            "habilitado_credito": self.habilitado_para_credito(),
            "paz_y_salvo":        self.emitir_paz_y_salvo(),
        }
