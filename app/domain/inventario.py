# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-01: Inventario y Stock Multiformato
# Historias: HU-001 (FUN-001..007) y HU-002 (FUN-008..014)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_01_TIPOS_TELA = {"Algodón", "Algodon", "Lino", "Denim", "Dril", "Seda", "Poliéster", "Poliester"}
PAR_02_TIPOS_MOVIMIENTO = {
    "ENTRADA_COMPRA",       # FUN-003 / API-002
    "SALIDA_AVERIA",        # FUN-004 / API-003
    "BLOQUEO_CUARENTENA",   # FUN-005 / API-004
    "DESBLOQUEO_CUARENTENA",# FUN-006
    "AJUSTE_CONTEO",        # FUN-009
    "RESERVA_PEDIDO",       # FUN-010
    "LIBERACION_PEDIDO",    # FUN-011
    "DESCARGA_FACTURA",     # FUN-012
    "REINGRESO_DEVOLUCION", # FUN-013
}
PAR_03_ROLES_INVENTARIO = {"ENCARGADO_BODEGA", "JEFE_BODEGA", "SUPERVISOR_BODEGA", "SISTEMA"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class ExistenciaIn(BaseModel):
    codigo_tela:         str   = Field(..., description="Código único de referencia textil (ej. TEL-LINO-A)")
    nombre_tela:         str   = Field(..., description="Nombre comercial de la tela")
    tipo_tela:           str   = Field(..., description="Categoría textil permitida: Lino, Denim, Dril, Seda, Algodón o Poliéster")
    rollos_cerrados:     int   = Field(..., description="Cantidad de rollos completos cerrados")
    metros_disponibles:  float = Field(..., description="Metraje libre disponible para venta")
    stock_minimo_metros: float = Field(..., description="Umbral mínimo en metros para alerta de stock crítico")
    costo_metro:         float = Field(..., description="Costo de compra por metro en COP")
    estante:             str   = Field(default="PAS-A-EST-01", description="Ubicación física del rollo en bodega")
    en_cuarentena:       bool  = Field(default=False, description="Estado de bloqueo por cuarentena")
    usuario_responsable: str   = Field(default="encargado_bodega", description="Usuario que ejecuta la operación")
    rol_usuario:         str   = Field(default="ENCARGADO_BODEGA", description="Rol operativo autorizado de bodega")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_tela": "TEL-ALGODON-E",
                "nombre_tela": "Algodon Pima Peruano",
                "tipo_tela": "Algodón",
                "rollos_cerrados": 6,
                "metros_disponibles": 300.0,
                "stock_minimo_metros": 80.0,
                "costo_metro": 24500.0,
                "estante": "PAS-A-EST-02",
                "en_cuarentena": False,
                "usuario_responsable": "encargado_bodega",
                "rol_usuario": "ENCARGADO_BODEGA",
            }
        }
    )


class ExistenciaUpdateIn(ExistenciaIn):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_tela": "TEL-LINO-A",
                "nombre_tela": "Lino Belga Imperial",
                "tipo_tela": "Lino",
                "rollos_cerrados": 10,
                "metros_disponibles": 480.0,
                "stock_minimo_metros": 100.0,
                "costo_metro": 29000.0,
                "estante": "PAS-A-EST-01",
                "en_cuarentena": False,
                "usuario_responsable": "encargado_bodega",
                "rol_usuario": "ENCARGADO_BODEGA",
            }
        }
    )


class MovimientoInventarioIn(BaseModel):
    codigo_tela:         str   = Field(..., description="Código de la tela sobre la cual aplicar el movimiento")
    tipo_movimiento:     str   = Field(..., description="Operación permitida: ENTRADA_COMPRA, SALIDA_AVERIA, RESERVA_PEDIDO, LIBERACION_PEDIDO, AJUSTE_CONTEO, DESCARGA_FACTURA o REINGRESO_DEVOLUCION")
    metros:              float = Field(..., description="Cantidad en metros involucrada en el movimiento")
    rollos:              int   = Field(default=0, description="Cantidad de rollos involucrados (opcional)")
    referencia_origen:   str   = Field(default="OP-MANUAL", description="Remisión, pedido o factura asociada")
    motivo:              str   = Field(..., description="Justificación o evidencia auditable del movimiento")
    usuario_responsable: str   = Field(default="encargado_bodega", description="Usuario responsable de bodega")
    rol_usuario:         str   = Field(default="ENCARGADO_BODEGA", description="Rol operativo autorizado de bodega")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_tela": "TEL-LINO-A",
                "tipo_movimiento": "ENTRADA_COMPRA",
                "metros": 50.0,
                "rollos": 1,
                "referencia_origen": "REM-2026-105",
                "motivo": "Ingreso de rollo nuevo verificado por remisión",
                "usuario_responsable": "encargado_bodega",
                "rol_usuario": "ENCARGADO_BODEGA",
            }
        }
    )


class CuarentenaPatchIn(BaseModel):
    en_cuarentena:       bool = Field(..., description="True para bloquear en cuarentena, False para desbloquear")
    motivo:              str  = Field(..., description="Motivo de inspección o liberación de calidad")
    usuario_responsable: str  = Field(default="encargado_bodega", description="Usuario responsable")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "en_cuarentena": False,
                "motivo": "Liberación tras inspección satisfactoria de tono y apresto",
                "usuario_responsable": "encargado_bodega",
            }
        }
    )


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class InventarioOut(BaseModel):
    success: bool           = Field(default=True, description="Indica si la operación terminó con éxito")
    mensaje: str            = Field(..., description="Mensaje descriptivo de la operación")
    data:    dict[str, Any] = Field(..., description="Datos procesados, historia cubierta y trazabilidad")


class ErrorInventarioOut(BaseModel):
    success: bool           = Field(default=False)
    mensaje: str            = Field(..., description="Resumen del error para frontend")
    error:   dict[str, Any] = Field(..., description="Detalle estructurado con código, mensaje y campo/regla")


# ── Entidades del Dominio ─────────────────────────────────────
class RolloInventario:
    def __init__(
        self,
        id: int,
        codigo_tela: str,
        nombre_tela: str,
        tipo_tela: str,
        rollos_cerrados: int,
        metros_disponibles: float,
        metros_reservados: float,
        stock_minimo_metros: float,
        costo_metro: float,
        estante: str = "PAS-A-EST-01",
        en_cuarentena: bool = False,
    ):
        self.id                  = id
        self.codigo_tela         = codigo_tela.strip().upper()
        self.nombre_tela         = nombre_tela.strip().title()
        self.tipo_tela           = tipo_tela.strip().title()
        self.rollos_cerrados     = rollos_cerrados
        self.metros_disponibles  = round(metros_disponibles, 2)
        self.metros_reservados   = round(metros_reservados, 2)
        self.stock_minimo_metros = round(stock_minimo_metros, 2)
        self.costo_metro         = round(costo_metro, 2)
        self.estante             = estante.strip().upper()
        self.en_cuarentena       = en_cuarentena

    def esta_en_stock_critico(self) -> bool:
        return self.metros_disponibles <= self.stock_minimo_metros

    def metros_totales_fisicos(self) -> float:
        return round(self.metros_disponibles + self.metros_reservados, 2)

    def puede_comprometer(self, metros: float) -> bool:
        return (not self.en_cuarentena) and (self.metros_disponibles >= metros)

    def to_response(self) -> dict[str, Any]:
        return {
            "id":                  self.id,
            "codigo_tela":         self.codigo_tela,
            "nombre_tela":         self.nombre_tela,
            "tipo_tela":           self.tipo_tela,
            "rollos_cerrados":     self.rollos_cerrados,
            "metros_disponibles":  self.metros_disponibles,
            "metros_reservados":   self.metros_reservados,
            "metros_fisicos":      self.metros_totales_fisicos(),
            "stock_minimo_metros": self.stock_minimo_metros,
            "costo_metro":         self.costo_metro,
            "estante":             self.estante,
            "en_cuarentena":       self.en_cuarentena,
            "disponible_venta":    (not self.en_cuarentena) and (self.metros_disponibles > 0),
            "stock_critico":       self.esta_en_stock_critico(),
        }


class MovimientoKardex:
    def __init__(
        self,
        id: int,
        codigo_tela: str,
        tipo_movimiento: str,
        metros: float,
        referencia_origen: str,
        motivo: str,
        usuario_responsable: str,
        saldo_posterior: float,
    ):
        self.id                  = id
        self.codigo_tela         = codigo_tela
        self.tipo_movimiento     = tipo_movimiento
        self.metros              = round(metros, 2)
        self.referencia_origen   = referencia_origen
        self.motivo              = motivo
        self.usuario_responsable = usuario_responsable
        self.saldo_posterior     = round(saldo_posterior, 2)

    def to_response(self) -> dict[str, Any]:
        return {
            "id":                  self.id,
            "codigo_tela":         self.codigo_tela,
            "tipo_movimiento":     self.tipo_movimiento,
            "metros":              self.metros,
            "referencia_origen":   self.referencia_origen,
            "motivo":              self.motivo,
            "usuario_responsable": self.usuario_responsable,
            "saldo_posterior":     self.saldo_posterior,
        }
