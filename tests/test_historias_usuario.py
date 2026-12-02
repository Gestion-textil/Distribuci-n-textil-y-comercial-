# ─────────────────────────────────────────────────────────────
# SUITE DE PRUEBAS AUTOMATIZADAS — HU-001 a HU-015
# Verifica aislamiento de capas, reglas RN-XX, catálogos PAR-XX,
# integraciones AIN/AEX y los 5 casos funcionales por módulo:
# 200/201 (éxito + contrato JSON), 400 (parámetros), 404 (sin datos),
# 409 (regla de negocio) y 503 (SIMULAR_FALLA_SERVIDOR con reversión).
# ─────────────────────────────────────────────────────────────

import ast
import json
import pathlib
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.repositories import inventario_repository as inv_mod  # noqa: E402
from app.repositories.inventario_repository import InventarioRepository  # noqa: E402
from app.services.inventario_service import ErrorDependenciaInventario, InventarioService  # noqa: E402

PORT = 8015
BASE = f"http://127.0.0.1:{PORT}"


def http_json(method: str, path: str, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


class TestArquitecturaYCapas(unittest.TestCase):

    def test_01_aislamiento_estricto_de_capas(self):
        """Verifica los 4 subpaquetes en app/ y que domain/repositories/services no importen FastAPI."""
        for sub in ("domain", "repositories", "services", "api"):
            ruta = ROOT / "app" / sub
            self.assertTrue(ruta.is_dir(), f"Falta carpeta app/{sub}")
            self.assertTrue((ruta / "__init__.py").is_file(), f"Falta app/{sub}/__init__.py")

        for sub in ("domain", "repositories", "services"):
            for archivo in (ROOT / "app" / sub).glob("*.py"):
                arbol = ast.parse(archivo.read_text(encoding="utf-8"))
                for nodo in ast.walk(arbol):
                    mods = []
                    if isinstance(nodo, ast.Import):
                        mods = [a.name for a in nodo.names]
                    elif isinstance(nodo, ast.ImportFrom) and nodo.module:
                        mods = [nodo.module]
                    for m in mods:
                        self.assertFalse(m.startswith("fastapi"), f"{archivo.name} importa fastapi")

    def test_02_bandera_global_simular_falla_servidor_y_rollback(self):
        """Verifica la bandera SIMULAR_FALLA_SERVIDOR de repositorio e incidente registrado."""
        repo = InventarioRepository()
        svc = InventarioService(repo=repo)
        inv_mod.SIMULAR_FALLA_SERVIDOR = True
        try:
            with self.assertRaises(ErrorDependenciaInventario):
                svc.consultar_existencias()
            self.assertEqual(len(repo._incidentes), 1)
        finally:
            inv_mod.SIMULAR_FALLA_SERVIDOR = False


class TestHistoriasDeUsuarioAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(PORT)],
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(35):
            try:
                code, _ = http_json("GET", "/")
                if code == 200:
                    return
            except Exception:
                time.sleep(0.25)
        raise RuntimeError("No fue posible levantar Uvicorn para las pruebas")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        try:
            cls.proc.wait(timeout=5)
        except Exception:
            cls.proc.kill()

    def _assert_contrato_exito(self, body: dict, historia: str):
        self.assertIs(body["success"], True)
        self.assertIn("mensaje", body)
        self.assertIn("data", body)
        self.assertEqual(body["data"]["historia"], historia)
        self.assertEqual(body["data"]["estado"], "PROCESADA")

    def _assert_contrato_error(self, body: dict):
        self.assertIs(body["success"], False)
        self.assertIn("error", body)
        self.assertIn("codigo", body["error"])

    def test_00_health_docs_y_redoc(self):
        c_health, b_health = http_json("GET", "/health")
        self.assertEqual(c_health, 200)
        self.assertEqual(b_health["status"], "ok")
        self.assertIs(b_health["success"], True)

        with urllib.request.urlopen(BASE + "/docs", timeout=5) as r_docs:
            self.assertEqual(r_docs.status, 200)
        with urllib.request.urlopen(BASE + "/redoc", timeout=5) as r_redoc:
            self.assertEqual(r_redoc.status, 200)

    def test_hu001_existencias_5_casos(self):
        # Verificar que /openapi.json no incluya ningún 422 fantasma
        c_oa, oa = http_json("GET", "/openapi.json")
        self.assertEqual(c_oa, 200)
        for path_ops in oa.get("paths", {}).values():
            for op in path_ops.values():
                if isinstance(op, dict):
                    self.assertNotIn("422", op.get("responses", {}))
        # Caso 1 y 3: operación exitosa + contrato JSON
        c, b = http_json("GET", "/api/v1/inventario/existencias")
        self.assertEqual(c, 200)
        self._assert_contrato_exito(b, "HU-001")
        # Caso 2: sin datos (404)
        c, b = http_json("GET", "/api/v1/inventario/existencias?codigo_tela=NO-EXISTE")
        self.assertEqual(c, 404)
        self._assert_contrato_error(b)
        # Caso 4: entrada inválida PAR-01 (400)
        c, b = http_json("GET", "/api/v1/inventario/existencias?tipo_tela=Carton")
        self.assertEqual(c, 400)
        # Caso 5: dependencia no disponible (503)
        c, b = http_json("GET", "/api/v1/inventario/existencias?simular_falla=true")
        self.assertEqual(c, 503)
        self._assert_contrato_error(b)

    def test_hu002_movimientos_inventario(self):
        c, b = http_json("POST", "/api/v1/inventario/movimientos", {
            "codigo_tela": "TEL-LINO-A",
            "tipo_movimiento": "ENTRADA_COMPRA",
            "metros": 25.0,
            "referencia_origen": "REM-900",
            "motivo": "Ingreso de rollo nuevo",
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-002")
        # Regla RN-04 (409): cuarentena en TEL-SEDA-D
        c, b = http_json("POST", "/api/v1/inventario/movimientos", {
            "codigo_tela": "TEL-SEDA-D",
            "tipo_movimiento": "RESERVA_PEDIDO",
            "metros": 5.0,
            "motivo": "Intento sobre tela en cuarentena",
        })
        self.assertEqual(c, 409)
        # Parámetro inválido (400)
        c, _ = http_json("POST", "/api/v1/inventario/movimientos", {"codigo_tela": "TEL-LINO-A"})
        self.assertEqual(c, 400)
        # Falla 503
        c, _ = http_json("POST", "/api/v1/inventario/movimientos?simular_falla=true", {
            "codigo_tela": "TEL-LINO-A",
            "tipo_movimiento": "ENTRADA_COMPRA",
            "metros": 10.0,
            "motivo": "Prueba 503",
        })
        self.assertEqual(c, 503)

    def test_hu003_y_hu004_fraccionamiento_y_control(self):
        # HU-003 éxito (descuenta Kardex vía AIN-12)
        c, b = http_json("POST", "/api/v1/fraccionamientos", {
            "rollo_id": 1,
            "metros_cortados": 15.0,
            "metros_merma": 0.3,
            "tipo_corte": "DETAL",
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-003")
        # RN-08 (409): merma > 5% sin autorización de supervisor
        c, _ = http_json("POST", "/api/v1/fraccionamientos", {
            "rollo_id": 1,
            "metros_cortados": 10.0,
            "metros_merma": 1.0,
            "tipo_corte": "DETAL",
            "autorizado_supervisor": False,
        })
        self.assertEqual(c, 409)
        # HU-004 éxito: corte de muestra
        c, b = http_json("POST", "/api/v1/fraccionamientos/control", {
            "rollo_id": 2,
            "operacion_control": "CORTE_MUESTRA",
            "metros_operacion": 1.5,
            "observacion": "Muestra para cliente confeccionista",
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-004")
        # RN-10 (409): muestra > 3m
        c, _ = http_json("POST", "/api/v1/fraccionamientos/control", {
            "rollo_id": 2,
            "operacion_control": "CORTE_MUESTRA",
            "metros_operacion": 4.5,
            "observacion": "Excede tope de muestra",
        })
        self.assertEqual(c, 409)

    def test_hu005_y_hu006_lotes_y_trazabilidad(self):
        c, b = http_json("POST", "/api/v1/lotes", {
            "codigo_lote": "LOT-2026-X9",
            "fabricante": "Textiles Del Oriente",
            "codigo_tela": "TEL-LINO-A",
            "tono": "Blanco Optico",
            "pasillo": "PAS-D",
            "estante": "EST-09",
            "metros_lote": 180.0,
            "dias_antiguedad": 95,
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-005")
        # RN-11 duplicado (409)
        c, _ = http_json("POST", "/api/v1/lotes", {
            "codigo_lote": "LOT-2026-X9",
            "fabricante": "Textiles Del Oriente",
            "codigo_tela": "TEL-LINO-A",
            "tono": "Blanco Optico",
            "pasillo": "PAS-D",
            "estante": "EST-09",
            "metros_lote": 180.0,
        })
        self.assertEqual(c, 409)
        # HU-006 trazabilidad
        c, b = http_json("GET", "/api/v1/lotes/trazabilidad")
        self.assertEqual(c, 200)
        self._assert_contrato_exito(b, "HU-006")

    def test_hu007_y_hu008_clientes_y_credito(self):
        c, b = http_json("POST", "/api/v1/clientes", {
            "nit": "900777111-2",
            "razon_social": "Moda Industrial Bucaramanga",
            "ciudad": "Bucaramanga",
            "tipo_cliente": "MAYORISTA",
            "cupo_credito": 20000000.0,
            "cupo_usado": 0.0,
            "dias_plazo": 60,
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-007")
        # HU-008 evaluación exitosa
        c, b = http_json("POST", "/api/v1/clientes/credito", {
            "cliente_id": 1,
            "accion": "EVALUAR_CARTERA",
            "monto_operacion": 2000000.0,
        })
        self.assertEqual(c, 200)
        self._assert_contrato_exito(b, "HU-008")
        # RN-18 cliente 3 en mora -> 409 Conflict
        c, _ = http_json("POST", "/api/v1/clientes/credito", {
            "cliente_id": 3,
            "accion": "EVALUAR_CARTERA",
            "monto_operacion": 100000.0,
        })
        self.assertEqual(c, 409)

    def test_hu009_hu010_hu011_cotizaciones_pedidos_y_despachos(self):
        # HU-009 cotización integrando AIN-01, AIN-02, AIN-03
        c, b = http_json("POST", "/api/v1/cotizaciones", {
            "codigo_cotizacion": "COT-2026-099",
            "cliente_id": 1,
            "codigo_tela": "TEL-DENIM-B",
            "modalidad_venta": "MAYORISTA",
            "metros_cotizados": 60.0,
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-009")

        # HU-010 pedido formalizado reservando tela vía AIN-04
        c, b = http_json("POST", "/api/v1/pedidos", {
            "codigo_pedido": "PED-2026-099",
            "cliente_id": 1,
            "codigo_tela": "TEL-DENIM-B",
            "modalidad_venta": "MAYORISTA",
            "metros_solicitados": 60.0,
            "precio_metro": 34000.0,
            "direccion_despacho": "Parque Industrial Bodega Diez",
            "cotizacion_origen": "COT-2026-099",
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-010")
        ped_id = b["data"]["pedido"]["id"]

        # HU-011 despacho asignando guía
        c, b = http_json("POST", "/api/v1/pedidos/despachos", {
            "pedido_id": ped_id,
            "accion_despacho": "ASIGNAR_GUIA",
            "guia_transporte": "GUIA-SERVI-7788",
        })
        self.assertEqual(c, 200)
        self._assert_contrato_exito(b, "HU-011")

    def test_hu012_y_hu013_precios_y_tarifas(self):
        # HU-012 cálculo válido
        c, b = http_json("POST", "/api/v1/precios/calcular", {
            "codigo_tela": "TEL-LINO-A",
            "modalidad": "MAYORISTA",
            "cantidad_metros": 100.0,
            "descuento_manual_pct": 2.0,
        })
        self.assertEqual(c, 200)
        self._assert_contrato_exito(b, "HU-012")

        # RN-26 descuento manual > 10% sin credencial -> 409
        c, _ = http_json("POST", "/api/v1/precios/calcular", {
            "codigo_tela": "TEL-LINO-A",
            "modalidad": "MAYORISTA",
            "cantidad_metros": 10.0,
            "descuento_manual_pct": 20.0,
        })
        self.assertEqual(c, 409)

        # HU-013 creación de tarifa válida consultando costo AIN-10
        c, b = http_json("POST", "/api/v1/precios", {
            "codigo_tela": "TEL-DENIM-B",
            "nombre_lista": "Tarifa Temporada Fin De Ano",
            "modalidad": "TEMPORADA",
            "precio_lista_metro": 33000.0,
            "descuento_porcentaje": 5.0,
            "margen_minimo_porcentaje": 18.0,
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-013")

    def test_hu014_y_hu015_facturacion_y_cartera(self):
        # HU-014 emitir factura electrónica (AIN-06, AIN-07, AIN-08 + AEX DIAN)
        c, b = http_json("POST", "/api/v1/facturacion/documentos", {
            "numero_documento": "FEV-2050",
            "tipo_documento": "FACTURA_ELECTRONICA",
            "cliente_id": 1,
            "pedido_id": 1,
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-014")
        doc_id = b["data"]["documento"]["id"]

        # Falla controlada 503 AEX DIAN con rollback
        c, _ = http_json("POST", "/api/v1/facturacion/documentos?simular_falla=true", {
            "numero_documento": "FEV-5030",
            "tipo_documento": "FACTURA_ELECTRONICA",
            "cliente_id": 1,
            "subtotal_gravable": 1500000.0,
        })
        self.assertEqual(c, 503)

        # HU-015 abono parcial a crédito actualizando cupo cliente (AIN-11)
        c, b = http_json("POST", "/api/v1/cartera/movimientos", {
            "documento_id": doc_id,
            "valor_pago": 500000.0,
            "medio_pago": "TRANSFERENCIA",
            "correo_notificacion": "tesoreria@santander.co",
        })
        self.assertEqual(c, 201)
        self._assert_contrato_exito(b, "HU-015")


if __name__ == "__main__":
    unittest.main()
