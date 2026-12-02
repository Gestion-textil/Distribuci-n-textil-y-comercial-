# ─────────────────────────────────────────────────────────────
# PUNTO DE ENTRADA — Sistema de Gestión Comercial y Operativa
# para Distribución Textil (MOD-01..MOD-07 | HU-001..HU-015)
# Autor: Camilo Andrés Torres Pinto — Ingeniería de Sistemas (UTS)
# ─────────────────────────────────────────────────────────────

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse

from app.api.inventario_router import router as inventario_router
from app.api.fraccionamiento_router import router as fraccionamiento_router
from app.api.lotes_router import router as lotes_router
from app.api.clientes_router import router as clientes_router
from app.api.pedidos_router import router as pedidos_router
from app.api.precios_router import router as precios_router
from app.api.facturacion_router import router as facturacion_router

app = FastAPI(
    title="API Gestión Comercial y Operativa para Distribución Textil",
    description=(
        "API REST en arquitectura de 4 capas (`app/api`, `app/services`, `app/domain`, `app/repositories`) "
        "para el control integral de inventario textil en rollos y metraje, fraccionamiento y mermas, "
        "trazabilidad de lotes FIFO, clientes y cartera crediticia, cotizaciones/pedidos/despachos, "
        "listas de precios con control de margen mínimo y facturación electrónica."
    ),
    version="2.0.0",
)


# Manejador global: cualquier campo faltante o tipo incorrecto responde 400 Bad Request
# con el contrato JSON acordado (success=false), por lo que no se usa 422.
@app.exception_handler(RequestValidationError)
async def manejar_error_validacion_entrada(_request: Request, exc: RequestValidationError):
    errores_limpios = [
        {"campo": ".".join(str(x) for x in err.get("loc", [])), "mensaje": err.get("msg", "")}
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "success": False,
            "mensaje": "Datos de entrada ausentes o con formato incorrecto",
            "error": {
                "codigo": "PARAMETROS_INVALIDOS",
                "mensaje": "Verifique los campos obligatorios y sus tipos de datos",
                "detalle": errores_limpios,
            },
        },
    )


# Registro de routers de los 7 módulos bajo /api/v1/...
app.include_router(inventario_router)
app.include_router(fraccionamiento_router)
app.include_router(lotes_router)
app.include_router(clientes_router)
app.include_router(pedidos_router)
app.include_router(precios_router)
app.include_router(facturacion_router)


@app.get("/", tags=["Sistema"], summary="Estado general del servicio web textil")
def root():
    return {
        "success": True,
        "mensaje": "API de Distribución Textil operativa 🚀",
        "data": {
            "proyecto": "Gestión comercial y operativa para distribución textil",
            "autor": "Camilo Andrés Torres Pinto",
            "historias_implementadas": "HU-001 a HU-015 (105/105 funciones)",
            "docs": "http://localhost:8000/docs",
            "redoc": "http://localhost:8000/redoc",
            "health": "http://localhost:8000/health",
            "version": "2.0.0",
        },
    }


@app.get("/health", tags=["Sistema"], summary="Health check de disponibilidad del servicio")
def health_check():
    return {
        "status": "ok",
        "success": True,
        "mensaje": "Servicio saludable y operativo",
        "data": {
            "status": "ok",
            "modulos_activos": 7,
            "historias_activas": 15,
            "version": "2.0.0",
        },
    }


def custom_openapi():
    """Elimina la respuesta automática 422 de Swagger UI ya que toda validación responde en 400."""
    if app.openapi_schema:
        return app.openapi_schema
    esquema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    for ruta in esquema.get("paths", {}).values():
        for operacion in ruta.values():
            if isinstance(operacion, dict):
                operacion.get("responses", {}).pop("422", None)
    componentes = esquema.get("components", {}).get("schemas", {})
    componentes.pop("HTTPValidationError", None)
    componentes.pop("ValidationError", None)
    app.openapi_schema = esquema
    return app.openapi_schema


app.openapi = custom_openapi


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
