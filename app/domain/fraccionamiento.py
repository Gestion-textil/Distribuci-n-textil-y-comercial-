# ─────────────────────────────────────────────────────────────
# CAPA DOMINIO — MOD-02: Fraccionamiento, Cortes y Mermas
# Historias: HU-003 (FUN-015..021) y HU-004 (FUN-022..028)
# Sin dependencias de FastAPI ni de repositorios.
# ─────────────────────────────────────────────────────────────

from typing import Any, Optional
from pydantic import BaseModel, Field

# ── Catálogos válidos del dominio (PAR-XX) ────────────────────
PAR_04_TIPOS_CORTE = {"DETAL", "MAYORISTA", "MUESTRA", "REPOSICION"}
PAR_05_OPERACIONES_CONTROL = {
    "CORTE_MUESTRA",        # FUN-024
    "UNION_SOBRANTES",      # FUN-025
    "REPORTE_DESPERDICIO",  # FUN-027
    "AUTORIZAR_MERMA_ALTA", # FUN-028
}
PAR_06_ROLES_CORTE = {"OPERARIO_CORTE", "SUPERVISOR_BODEGA", "JEFE_BODEGA"}


# ── Esquemas Pydantic de ENTRADA (*In) ────────────────────────
class FraccionamientoIn(BaseModel):
    rollo_id:            int   = Field(..., description="Identificador del rollo origen en inventario")
    metros_cortados:     float = Field(..., description="Metraje solicitado a fraccionar")
    metros_merma:        float = Field(default=0.0, description="Metraje perdido por desperdicio en el corte")
    tipo_corte:          str   = Field(default="DETAL", description="Modalidad según PAR-04 (DETAL, MAYORISTA, MUESTRA, REPOSICION)")
    codigo_retazo:       Optional[str] = Field(default=None, description="Código de retazo asignado (se autogenera si se omite)")
    autorizado_supervisor: bool = Field(default=False, description="Indica si cuenta con aval para merma entre 5% y 15% (FUN-028)")
    usuario_responsable: str   = Field(default="operario_corte", description="Operario responsable del corte")
    rol_usuario:         str   = Field(default="OPERARIO_CORTE", description="Rol operativo según PAR-06")


class ControlCorteIn(BaseModel):
    rollo_id:            int   = Field(..., description="ID del rollo sobre el cual ejecutar control de saldos/muestras")
    operacion_control:   str   = Field(..., description="Operación según PAR-05 (CORTE_MUESTRA, UNION_SOBRANTES, REPORTE_DESPERDICIO, AUTORIZAR_MERMA_ALTA)")
    metros_operacion:    float = Field(..., description="Metraje involucrado en la muestra, unión o desperdicio")
    corte_id:            Optional[int] = Field(default=None, description="ID del corte existente (requerido para AUTORIZAR_MERMA_ALTA)")
    observacion:         str   = Field(..., description="Detalle técnico del control o justificación")
    usuario_responsable: str   = Field(default="supervisor_bodega", description="Supervisor responsable")
    rol_usuario:         str   = Field(default="SUPERVISOR_BODEGA", description="Rol según PAR-06")


class ReversionCorteIn(BaseModel):
    corte_id:            int = Field(..., description="Identificador del corte a anular y restituir (API-007)")
    motivo:              str = Field(..., description="Motivo de reversión del corte")
    usuario_responsable: str = Field(default="supervisor_bodega", description="Responsable que autoriza la reversión")


class AutorizacionMermaPatchIn(BaseModel):
    autorizado_supervisor: bool = Field(..., description="Aprueba o rechaza corte con merma alta")
    supervisor:            str  = Field(..., description="Nombre del supervisor que firma")


# ── Esquemas Pydantic de SALIDA (*Out) ────────────────────────
class FraccionamientoOut(BaseModel):
    success: bool           = Field(default=True)
    mensaje: str            = Field(..., description="Mensaje de resultado")
    data:    dict[str, Any] = Field(..., description="Datos del corte, saldo del rollo, etiqueta y trazabilidad")


# ── Entidades del Dominio ─────────────────────────────────────
class CorteFraccionamiento:
    def __init__(
        self,
        id: int,
        rollo_id: int,
        codigo_tela: str,
        codigo_retazo: str,
        metros_iniciales: float,
        metros_cortados: float,
        metros_merma: float,
        tipo_corte: str,
        operario: str,
        autorizado_supervisor: bool = False,
        revertido: bool = False,
    ):
        self.id                    = id
        self.rollo_id              = rollo_id
        self.codigo_tela           = codigo_tela
        self.codigo_retazo         = codigo_retazo.strip().upper()
        self.metros_iniciales      = round(metros_iniciales, 2)
        self.metros_cortados       = round(metros_cortados, 2)
        self.metros_merma          = round(metros_merma, 2)
        self.tipo_corte            = tipo_corte.strip().upper()
        self.operario              = operario.strip()
        self.autorizado_supervisor = autorizado_supervisor
        self.revertido             = revertido

    def calcular_metros_restantes(self) -> float:
        if self.revertido:
            return self.metros_iniciales
        return round(self.metros_iniciales - self.metros_cortados - self.metros_merma, 2)

    def calcular_porcentaje_merma(self) -> float:
        if self.metros_cortados <= 0:
            return 0.0
        return round((self.metros_merma / self.metros_cortados) * 100, 2)

    def calcular_rendimiento(self) -> float:
        consumido = self.metros_cortados + self.metros_merma
        if consumido <= 0:
            return 100.0
        return round((self.metros_cortados / consumido) * 100, 2)

    def generar_etiqueta(self) -> str:
        return f"ETQ-{self.codigo_retazo}-{self.codigo_tela}-{self.metros_cortados}M"

    def to_response(self) -> dict[str, Any]:
        porcentaje_merma = self.calcular_porcentaje_merma()
        return {
            "id":                    self.id,
            "rollo_id":              self.rollo_id,
            "codigo_tela":           self.codigo_tela,
            "codigo_retazo":         self.codigo_retazo,
            "etiqueta_retazo":       self.generar_etiqueta(),
            "metros_iniciales":      self.metros_iniciales,
            "metros_cortados":       self.metros_cortados,
            "metros_merma":          self.metros_merma,
            "metros_restantes":      self.calcular_metros_restantes(),
            "porcentaje_merma":      porcentaje_merma,
            "rendimiento_pct":       self.calcular_rendimiento(),
            "tipo_corte":            self.tipo_corte,
            "operario":              self.operario,
            "autorizado_supervisor": self.autorizado_supervisor,
            "revertido":             self.revertido,
        }
