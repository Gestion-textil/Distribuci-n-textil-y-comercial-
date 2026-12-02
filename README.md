# API Gestión Comercial y Operativa para Distribución Textil

**Autor:** Camilo Andrés Torres Pinto  
**Docente:** Ing. Edward Villamizar  
**Programa:** Ingeniería de Sistemas — Unidades Tecnológicas de Santander (UTS)

---

## 1. Arquitectura de 4 Capas (`app/`)

```text
ParcialCamiloT/
├── app/
│   ├── domain/          # Valores permitidos, esquemas Pydantic *In / *Out (success, mensaje, data) y entidades con to_response()
│   ├── repositories/    # Persistencia en memoria (_seed), bitácora auditable, snapshots y simulación 503 (SIMULAR_FALLA_SERVIDOR)
│   ├── services/        # Lógica y reglas del negocio textil con excepciones tipadas (400, 404, 409 y 503)
│   └── api/             # Routers REST bajo /api/v1/... documentados con ejemplos reales para Swagger UI
├── tests/
│   └── test_historias_usuario.py  # Suite automatizada de las 15 historias de usuario y sus casos de error
├── main.py              # Punto de entrada FastAPI, registro de routers y contrato JSON global
└── requirements.txt
```

---

## 2. Módulos e Historias de Usuario Implementadas (`HU-001` a `HU-015`)

| Módulo | Archivos en `app/` | Historias | Rutas Principales (`/api/v1/...`) |
|---|---|---|---|
| **MOD-01** Inventario y Stock | `inventario*.py` | `HU-001`, `HU-002` | `GET /api/v1/inventario/existencias`, `POST /api/v1/inventario/movimientos` |
| **MOD-02** Fraccionamiento y Cortes | `fraccionamiento*.py` | `HU-003`, `HU-004` | `POST /api/v1/fraccionamientos`, `POST /api/v1/fraccionamientos/control` |
| **MOD-03** Lotes y Trazabilidad | `lotes*.py` | `HU-005`, `HU-006` | `POST /api/v1/lotes`, `GET /api/v1/lotes/trazabilidad` |
| **MOD-04** Clientes y Créditos | `clientes*.py` | `HU-007`, `HU-008` | `POST /api/v1/clientes`, `POST /api/v1/clientes/credito` |
| **MOD-05** Cotizaciones y Pedidos | `pedidos*.py` | `HU-009`, `HU-010`, `HU-011` | `POST /api/v1/cotizaciones`, `POST /api/v1/pedidos`, `POST /api/v1/pedidos/despachos` |
| **MOD-06** Precios y Tarifas | `precios*.py` | `HU-012`, `HU-013` | `POST /api/v1/precios/calcular`, `POST /api/v1/precios` |
| **MOD-07** Facturación y Cartera | `facturacion*.py` | `HU-014`, `HU-015` | `POST /api/v1/facturacion/documentos`, `POST /api/v1/cartera/movimientos` |

---

## 3. Cómo levantar el servidor y abrir la documentación (Windows PowerShell)

```powershell
cd C:\Users\catorres\Documents\ParcialCamiloT
.\venv\Scripts\uvicorn.exe main:app --reload
```

Rutas del servicio disponibles:
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **Health check:** http://localhost:8000/health

### Guía rápida para demostrar los 4 códigos en Swagger UI
1. **`200` / `201` (Exitoso)**: abrir cualquier ruta, clic en **Try it out → Execute** (todos los formularios ya traen datos textiles reales precargados).
2. **`409 Conflict` (Regla de negocio)**: volver a pulsar **Execute** con el mismo código único (duplicado), intentar cortar el rollo `4` (en cuarentena) o evaluar crédito del cliente `3` (en mora).
3. **`400 Bad Request` (Datos inválidos)**: escribir una opción no permitida (ej. `"tipo_tela": "Carton"` o `"metros": -5`) o borrar un campo requerido.
4. **`503 Service Unavailable` (Falla controlada)**: cambiar el selector **`simular_falla`** a **`true`** en Swagger UI (o definir `$env:SIMULAR_FALLA_SERVIDOR="true"`).

---

## 4. Ejecutar Pruebas Automatizadas (`pytest`)

```powershell
.\venv\Scripts\pytest.exe -v
```
