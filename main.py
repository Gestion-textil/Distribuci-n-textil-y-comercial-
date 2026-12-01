from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.inventario_router import router as inventario_router
from app.api.fraccionamiento_router import router as fraccionamiento_router
from app.api.lotes_router import router as lotes_router
from app.api.clientes_router import router as clientes_router
from app.api.pedidos_router import router as pedidos_router
from app.api.precios_router import router as precios_router

app = FastAPI(
    title="API Gestión Comercial y Operativa para Distribución Textil",
    description="Implementación en 4 capas (app/api, app/services, app/domain, app/repositories) para distribución textil.",
    version="2.0.0",
)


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
            "mensaje": "Parámetros de entrada ausentes o con formato incorrecto",
            "error": {
                "codigo": "PARAMETROS_INVALIDOS",
                "mensaje": "No fue posible validar el contrato de entrada",
                "detalle": errores_limpios,
            },
        },
    )


app.include_router(inventario_router)
app.include_router(fraccionamiento_router)
app.include_router(lotes_router)
app.include_router(clientes_router)
app.include_router(pedidos_router)
app.include_router(precios_router)


@app.get("/", tags=["Root"], summary="Estado general del servicio web textil")
def root():
    return {
        "success": True,
        "mensaje": "API de Distribución Textil operativa 🚀",
        "data": {"docs": "http://127.0.0.1:8000/docs", "version": "2.0.0"},
    }