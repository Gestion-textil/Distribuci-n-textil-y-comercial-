# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-03: Lotes, Calidad y Trazabilidad
# Historias: HU-005 (FUN-029..035) y HU-006 (FUN-036..042)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_07_ESTADOS_CALIDAD = {"APROBADO", "EN_REVISION", "BLOQUEADO_DEFECTO"}
PAR_08_PASILLOS_BODEGA = {"PAS-A", "PAS-B", "PAS-C", "PAS-D", "MESA-SALDOS"}
PAR_09_ROLES_LOTES = {"JEFE_BODEGA", "ANALISTA_CALIDAD", "ENCARGADO_BODEGA"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class LoteIn(BaseModel):
    codigo_lote:         str   = Field(..., description="Código único del lote de proveedor (ej. LOT-2026-A1)")
    fabricante:          str   = Field(..., description="Nombre del fabricante o proveedor textil")
    codigo_tela:         str   = Field(..., description="Referencia de tela asociada al lote")
    tono:                str   = Field(..., description="Tono y partida de tintura (FUN-041)")
    pasillo:             str   = Field(default="PAS-A", description="Pasillo físico permitido: PAS-A, PAS-B, PAS-C, PAS-D o MESA-SALDOS")
    estante:             str   = Field(..., description="Estantería física asignada (ej. EST-01)")
    metros_lote:         float = Field(..., description="Metraje recibido en el lote")
    merma_liquidada_dia: float = Field(default=0.0, description="Merma liquidada asociada en recepción/corte (FUN-030)")
    dias_antiguedad:     int   = Field(default=0, description="Días de ingreso en bodega para control FIFO")
    estado_calidad:      str   = Field(default="APROBADO", description="Estado de calidad permitido: APROBADO, EN_REVISION o BLOQUEADO_DEFECTO")
    ficha_tecnica:       str   = Field(default="FT-ESTANDAR", description="Código de ficha técnica y certificado (FUN-037/042)")
    usuario_responsable: str   = Field(default="jefe_bodega", description="Responsable de registro")
    rol_usuario:         str   = Field(default="JEFE_BODEGA", description="Rol operativo de bodega o calidad")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "codigo_lote": "LOT-2026-D4",
                "fabricante": "Textiles Lafayette",
                "codigo_tela": "TEL-LINO-A",
                "tono": "Azul Marino Tono A",
                "pasillo": "PAS-A",
                "estante": "EST-05",
                "metros_lote": 240.0,
                "merma_liquidada_dia": 0.5,
                "dias_antiguedad": 15,
                "estado_calidad": "APROBADO",
                "ficha_tecnica": "FT-LINO-04",
                "usuario_responsable": "jefe_bodega",
                "rol_usuario": "JEFE_BODEGA",
            }
        }
    )


class UbicacionLoteIn(BaseModel):
    pasillo:             str = Field(..., description="Nuevo pasillo físico permitido: PAS-A, PAS-B, PAS-C, PAS-D o MESA-SALDOS")
    estante:             str = Field(..., description="Nuevo estante físico (ej. EST-04)")
    motivo_traslado:     str = Field(default="Reorganización de bodega", description="Justificación del traslado (FUN-035/039)")
    usuario_responsable: str = Field(default="jefe_bodega", description="Responsable de ubicación (FUN-043)")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "pasillo": "PAS-B",
                "estante": "EST-04",
                "motivo_traslado": "Reubicación por rotación FIFO",
                "usuario_responsable": "jefe_bodega",
            }
        }
    )


class CalidadLotePatchIn(BaseModel):
    estado_calidad:      str = Field(..., description="Nuevo estado permitido: APROBADO, EN_REVISION o BLOQUEADO_DEFECTO")
    observacion_calidad: str = Field(..., description="Hallazgo de inspección o certificado")
    usuario_responsable: str = Field(default="analista_calidad", description="Analista responsable")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "estado_calidad": "APROBADO",
                "observacion_calidad": "Inspección de tono y resistencia superada",
                "usuario_responsable": "analista_calidad",
            }
        }
    )


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class LoteOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje descriptivo")
    data:    dict[str, Any] = Field(..., description="Datos del lote, ubicación, prioridad FIFO y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class LoteTextil:
    def __init__(
        self,
        id: int,
        codigo_lote: str,
        fabricante: str,
        codigo_tela: str,
        tono: str,
        pasillo: str,
        estante: str,
        metros_lote: float,
        merma_liquidada_dia: float,
        dias_antiguedad: int,
        estado_calidad: str = "APROBADO",
        ficha_tecnica: str = "FT-ESTANDAR",
        traslados: Optional[list[dict[str, str]]] = None,
    ):
        self.id                  = id
        self.codigo_lote         = codigo_lote.strip().upper()
        self.fabricante          = fabricante.strip().title()
        self.codigo_tela         = codigo_tela.strip().upper()
        self.tono                = tono.strip().title()
        self.pasillo             = pasillo.strip().upper()
        self.estante             = estante.strip().upper()
        self.metros_lote         = round(metros_lote, 2)
        self.merma_liquidada_dia = round(merma_liquidada_dia, 2)
        self.dias_antiguedad     = dias_antiguedad
        self.estado_calidad      = estado_calidad.strip().upper()
        self.ficha_tecnica       = ficha_tecnica.strip().upper()
        self.traslados           = traslados if traslados is not None else []

    def ubicacion_completa(self) -> str:
        return f"{self.pasillo}-{self.estante}"

    def calcular_prioridad_fifo(self) -> str:
        if self.dias_antiguedad >= 90:
            return "ALTA"
        if self.dias_antiguedad >= 30:
            return "MEDIA"
        return "NORMAL"

    def es_lote_estancado(self) -> bool:
        return self.dias_antiguedad > 120

    def apresto_vencido(self) -> bool:
        return self.dias_antiguedad > 365

    def to_response(self) -> dict[str, Any]:
        return {
            "id":                  self.id,
            "codigo_lote":         self.codigo_lote,
            "fabricante":          self.fabricante,
            "codigo_tela":         self.codigo_tela,
            "tono":                self.tono,
            "pasillo":             self.pasillo,
            "estante":             self.estante,
            "ubicacion":           self.ubicacion_completa(),
            "metros_lote":         self.metros_lote,
            "merma_liquidada_dia": self.merma_liquidada_dia,
            "dias_antiguedad":     self.dias_antiguedad,
            "prioridad_fifo":      self.calcular_prioridad_fifo(),
            "lote_estancado":      self.es_lote_estancado(),
            "apresto_vencido":     self.apresto_vencido(),
            "estado_calidad":      self.estado_calidad,
            "ficha_tecnica":       self.ficha_tecnica,
            "disponible_despacho": (self.estado_calidad == "APROBADO") and (not self.apresto_vencido()),
            "historial_traslados": self.traslados,
        }
