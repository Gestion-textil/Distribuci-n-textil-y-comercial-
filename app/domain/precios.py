# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-06: Precios, Descuentos y Tarifas Comerciales
# Historias: HU-012 (FUN-078..084) y HU-013 (FUN-085..091)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_17_MODALIDADES_TARIFA = {"MAYORISTA", "DETAL", "ESPECIAL", "TEMPORADA"}
PAR_18_ESCALAS_VOLUMEN = [
    (200.0, 12.0),  # >= 200 metros -> 12% descuento por volumen
    (100.0, 8.0),   # >= 100 metros -> 8% descuento por volumen
    (50.0,  5.0),   # >= 50 metros  -> 5% descuento por volumen
]
PAR_19_ROLES_PRECIOS = {"SUPERVISOR_COMERCIAL", "ADMINISTRADOR_PRECIOS"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class TarifaIn(BaseModel):
    codigo_tela:              str            = Field(..., description="Código de referencia textil")
    nombre_lista:             str            = Field(..., description="Nombre de la lista o tarifa comercial")
    modalidad:                str            = Field(..., description="Modalidad permitida (MAYORISTA, DETAL, ESPECIAL, TEMPORADA)")
    costo_base_metro:         Optional[float]= Field(default=None, description="Costo base por metro (si se omite se consulta de MOD-01)")
    precio_lista_metro:       float          = Field(..., description="Precio de lista base por metro en COP")
    descuento_porcentaje:     float          = Field(default=0.0, description="Porcentaje de descuento comercial (0 a 50)")
    recargo_transporte:       float          = Field(default=0.0, description="Recargo logístico por metro (FUN-087)")
    recargo_corte_pequeno:    float          = Field(default=0.0, description="Recargo por corte < 5 metros (FUN-089)")
    margen_minimo_porcentaje: float          = Field(default=18.0, description="Margen mínimo obligatorio sobre el costo (%)")
    usuario_responsable:      str            = Field(default="admin_precios", description="Administrador de precios")
    rol_usuario:              str            = Field(default="ADMINISTRADOR_PRECIOS", description="Rol administrador de precios")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_tela": "TEL-LINO-A",
                "nombre_lista": "Tarifa Corporativa Nacional",
                "modalidad": "MAYORISTA",
                "precio_lista_metro": 41000.0,
                "descuento_porcentaje": 5.0,
                "recargo_transporte": 0.0,
                "recargo_corte_pequeno": 0.0,
                "margen_minimo_porcentaje": 18.0,
                "usuario_responsable": "admin_precios",
                "rol_usuario": "ADMINISTRADOR_PRECIOS",
            }
        }
    )


class CalculoPrecioIn(BaseModel):
    codigo_tela:              str            = Field(..., description="Código de la tela a liquidar")
    modalidad:                str            = Field(..., description="Modalidad permitida: MAYORISTA, DETAL, ESPECIAL o TEMPORADA")
    cantidad_metros:          float          = Field(..., description="Cantidad solicitada en metros para simular volumen/corte")
    descuento_manual_pct:     float          = Field(default=0.0, description="Descuento manual adicional solicitado (FUN-078)")
    credencial_supervisor:    Optional[str]  = Field(default=None, description="Clave/firma de supervisor si descuento manual > 10% (API-027)")
    usuario_responsable:      str            = Field(default="supervisor_comercial", description="Usuario comercial")
    rol_usuario:              str            = Field(default="SUPERVISOR_COMERCIAL", description="Rol supervisor comercial")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_tela": "TEL-LINO-A",
                "modalidad": "MAYORISTA",
                "cantidad_metros": 100.0,
                "descuento_manual_pct": 2.0,
                "usuario_responsable": "supervisor_comercial",
                "rol_usuario": "SUPERVISOR_COMERCIAL",
            }
        }
    )


class DescuentoTarifaPatchIn(BaseModel):
    descuento_porcentaje: float = Field(..., description="Nuevo porcentaje de descuento comercial")
    usuario_responsable:  str   = Field(default="supervisor_comercial", description="Responsable del ajuste")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "descuento_porcentaje": 6.0,
                "usuario_responsable": "supervisor_comercial",
            }
        }
    )


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class PrecioOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje de la operación")
    data:    dict[str, Any] = Field(..., description="Tarifas calculadas, márgenes y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class TarifaComercial:
    def __init__(
        self,
        id: int,
        codigo_tela: str,
        nombre_lista: str,
        modalidad: str,
        costo_base_metro: float,
        precio_lista_metro: float,
        descuento_porcentaje: float,
        recargo_transporte: float = 0.0,
        recargo_corte_pequeno: float = 0.0,
        margen_minimo_porcentaje: float = 18.0,
    ):
        self.id                       = id
        self.codigo_tela              = codigo_tela.strip().upper()
        self.nombre_lista             = nombre_lista.strip().title()
        self.modalidad                = modalidad.strip().upper()
        self.costo_base_metro         = round(costo_base_metro, 2)
        self.precio_lista_metro       = round(precio_lista_metro, 2)
        self.descuento_porcentaje     = round(descuento_porcentaje, 2)
        self.recargo_transporte       = round(recargo_transporte, 2)
        self.recargo_corte_pequeno    = round(recargo_corte_pequeno, 2)
        self.margen_minimo_porcentaje = round(margen_minimo_porcentaje, 2)

    @staticmethod
    def descuento_escala_volumen(cantidad_metros: float) -> float:
        for minimo, pct in PAR_18_ESCALAS_VOLUMEN:
            if cantidad_metros >= minimo:
                return pct
        return 0.0

    def calcular_precio_final_metro(self, cantidad_metros: float = 10.0, descuento_extra: float = 0.0) -> float:
        desc_total = min(60.0, self.descuento_porcentaje + descuento_extra)
        neto = self.precio_lista_metro * (1 - desc_total / 100.0) + self.recargo_transporte
        if cantidad_metros < 5.0:
            neto += self.recargo_corte_pequeno
        return round(neto, 2)

    def calcular_margen_real(self, precio_aplicado: Optional[float] = None) -> float:
        precio = precio_aplicado if precio_aplicado is not None else self.calcular_precio_final_metro()
        return round(((precio - self.costo_base_metro) / self.costo_base_metro) * 100.0, 2)

    def to_response(self) -> dict[str, Any]:
        precio_final = self.calcular_precio_final_metro()
        margen_real = self.calcular_margen_real(precio_final)
        return {
            "id":                       self.id,
            "codigo_tela":              self.codigo_tela,
            "nombre_lista":             self.nombre_lista,
            "modalidad":                self.modalidad,
            "costo_base_metro":         self.costo_base_metro,
            "precio_lista_metro":       self.precio_lista_metro,
            "descuento_porcentaje":     self.descuento_porcentaje,
            "recargo_transporte":       self.recargo_transporte,
            "recargo_corte_pequeno":    self.recargo_corte_pequeno,
            "precio_final_metro":       precio_final,
            "margen_minimo_porcentaje": self.margen_minimo_porcentaje,
            "margen_real_porcentaje":   margen_real,
            "cumple_margen_minimo":     margen_real >= self.margen_minimo_porcentaje,
        }
