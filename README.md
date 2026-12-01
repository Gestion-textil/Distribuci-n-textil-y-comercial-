# API Gestión Comercial y Operativa para Distribución Textil

**Autor:** Camilo Andrés Torres Pinto  
**Docente:** Ing. Edward Villamizar  
**Programa:** Ingeniería de Sistemas — Unidades Tecnológicas de Santander (UTS)

---

## Arquitectura de 4 Capas (`app/`)

```text
ParcialCamiloT/
├── app/
│   ├── domain/          # Catálogos PAR-XX, esquemas *In / *Out (success, mensaje, data) y entidades con to_response()
│   ├── repositories/    # Persistencia en memoria (_seed), bitácora, snapshots y SIMULAR_FALLA_SERVIDOR (503) para AIN/AEX
│   ├── services/        # Reglas de negocio RN-01..RN-36 e inyección de dependencias con excepciones tipadas (400, 404, 409, 503)
│   └── api/             # Routers REST bajo /api/v1/... documentados con summary y description para OpenAPI / Swagger
├── tests/
│   └── test_historias_usuario.py  # Pruebas unitarias, integración y los 5 casos funcionales por historia
├── main.py              # Registro de routers con app.include_router(...) y manejadores de contrato JSON
└── requirements.txt
```

## Cobertura de Módulos e Historias de Usuario (`HU-001` a `HU-015`)

| Módulo | Archivos en `app/` | Historias | Endpoints Principales | Reglas y Catálogos |
|---|---|---|---|---|
| **MOD-01** Inventario | `inventario*.py` | HU-001, HU-002 | `GET /api/v1/inventario/existencias`, `POST /api/v1/inventario/movimientos` | `PAR-01..03`, `RN-01..05` |
| **MOD-02** Fraccionamiento | `fraccionamiento*.py` | HU-003, HU-004 | `POST /api/v1/fraccionamientos`, `POST /api/v1/fraccionamientos/control` | `PAR-04..06`, `RN-06..10`, `AIN-12` |
| **MOD-03** Lotes | `lotes*.py` | HU-005, HU-006 | `POST /api/v1/lotes`, `GET /api/v1/lotes/trazabilidad` | `PAR-07..09`, `RN-11..14` |
| **MOD-04** Clientes | `clientes*.py` | HU-007, HU-008 | `POST /api/v1/clientes`, `POST /api/v1/clientes/credito` | `PAR-10..12`, `RN-15..19` |
| **MOD-05** Pedidos | `pedidos*.py` | HU-009, HU-010, HU-011 | `POST /api/v1/cotizaciones`, `POST /api/v1/pedidos`, `POST /api/v1/pedidos/despachos` | `PAR-13..16`, `RN-20..25`, `AIN-01..05` |
| **MOD-06** Precios | `precios*.py` | HU-012, HU-013 | `POST /api/v1/precios/calcular`, `POST /api/v1/precios` | `PAR-17..19`, `RN-26..30`, `AIN-10` |
| **MOD-07** Facturación | `facturacion*.py` | HU-014, HU-015 | `POST /api/v1/facturacion/documentos`, `POST /api/v1/cartera/movimientos` | `PAR-20..23`, `RN-31..36`, `AIN-06..09, 11`, `AEX` |

## Ejecución del Servidor y Pruebas

```powershell
# Activar entorno virtual
.\venv\Scripts\activate

# Levantar API REST (Swagger UI en http://127.0.0.1:8000/docs)
uvicorn main:app --reload

# Ejecutar suite completa de pruebas unitarias y funcionales
python -m unittest discover -s tests -v
```
