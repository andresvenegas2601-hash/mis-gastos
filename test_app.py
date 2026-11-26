"""Pruebas con unittest de los servicios y de la API de Mis Gastos."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app
import database
import services


class BaseTemporal(unittest.TestCase):
    """Crea una base de datos temporal para cada prueba."""

    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.ruta_db = Path(self.temporal.name) / "datos.db"
        database.iniciar_db(self.ruta_db)
        self.conexion = database.conectar(self.ruta_db)

    def tearDown(self):
        self.conexion.close()
        self.temporal.cleanup()

    def vaciar(self):
        """Elimina los registros de ejemplo para pruebas con totales conocidos."""
        self.conexion.execute("DELETE FROM gastos")
        self.conexion.commit()


class TestServicios(BaseTemporal):
    """Pruebas de validaciones y operaciones de la capa de servicios."""

    def test_iniciar_db_carga_tres_ejemplos(self):
        gastos = services.listar(conexion=self.conexion)
        self.assertEqual(len(gastos), 3)
        self.assertTrue(self.ruta_db.exists())

    def test_crear_y_obtener(self):
        nuevo = services.crear(
            {
                "descripcion": "  Libro de Python  ",
                "monto": "25990",
                "categoria": "ESTUDIO",
                "fecha": "2026-02-03",
            },
            self.conexion,
        )
        self.assertEqual(nuevo["descripcion"], "Libro de Python")
        self.assertEqual(nuevo["monto"], 25990.0)
        self.assertEqual(nuevo["categoria"], "estudio")
        self.assertEqual(services.obtener(nuevo["id"], self.conexion), nuevo)

    def test_validaciones_de_campos(self):
        base = {
            "descripcion": "Café",
            "monto": 5000,
            "categoria": "comida",
            "fecha": "2026-02-03",
        }
        casos = [
            ("descripcion", "", "La descripción"),
            ("monto", 0, "El monto"),
            ("monto", -1, "El monto"),
            ("monto", "abc", "El monto"),
            ("categoria", "viajes", "La categoría"),
            ("fecha", "2026-02-30", "La fecha"),
            ("fecha", "03-02-2026", "La fecha"),
        ]
        for campo, valor, fragmento in casos:
            with self.subTest(campo=campo, valor=valor):
                datos = dict(base)
                datos[campo] = valor
                with self.assertRaises(ValueError) as contexto:
                    services.crear(datos, self.conexion)
                self.assertIn(fragmento, str(contexto.exception))

    def test_falta_campo_obligatorio(self):
        with self.assertRaises(ValueError) as contexto:
            services.crear({"descripcion": "Pan"}, self.conexion)
        self.assertIn("monto", str(contexto.exception))

    def test_listar_con_filtro(self):
        self.vaciar()
        services.crear(
            {"descripcion": "Almuerzo", "monto": 100, "categoria": "comida", "fecha": "2026-02-01"},
            self.conexion,
        )
        resultados = services.listar("almuer", self.conexion)
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["descripcion"], "Almuerzo")
        self.assertEqual(services.listar("no existe", self.conexion), [])

    def test_actualizar_parcial(self):
        gasto = services.crear(
            {"descripcion": "Taxi", "monto": 8000, "categoria": "transporte", "fecha": "2026-02-02"},
            self.conexion,
        )
        actualizado = services.actualizar(gasto["id"], {"monto": 9500}, self.conexion)
        self.assertEqual(actualizado["monto"], 9500.0)
        self.assertEqual(actualizado["descripcion"], "Taxi")
        self.assertEqual(actualizado["categoria"], "transporte")

    def test_obtener_y_eliminar_inexistentes(self):
        with self.assertRaises(LookupError) as contexto:
            services.obtener(9999, self.conexion)
        self.assertIn("No existe un gasto", str(contexto.exception))
        with self.assertRaises(LookupError):
            services.eliminar(9999, self.conexion)
        with self.assertRaises(ValueError):
            services.obtener("abc", self.conexion)

    def test_eliminar(self):
        gasto = services.crear(
            {"descripcion": "Cine", "monto": 12000, "categoria": "ocio", "fecha": "2026-02-04"},
            self.conexion,
        )
        eliminado = services.eliminar(gasto["id"], self.conexion)
        self.assertEqual(eliminado["id"], gasto["id"])
        with self.assertRaises(LookupError):
            services.obtener(gasto["id"], self.conexion)

    def test_resumen(self):
        self.vaciar()
        self.assertEqual(services.resumen(self.conexion)["total"], 0.0)
        services.crear(
            {"descripcion": "Comida", "monto": 100, "categoria": "comida", "fecha": "2026-02-01"},
            self.conexion,
        )
        services.crear(
            {"descripcion": "Transporte", "monto": 50, "categoria": "transporte", "fecha": "2026-02-02"},
            self.conexion,
        )
        services.crear(
            {"descripcion": "Más comida", "monto": 25.5, "categoria": "comida", "fecha": "2026-02-03"},
            self.conexion,
        )
        resumen = services.resumen(self.conexion)
        self.assertEqual(resumen["total"], 175.5)
        self.assertEqual(resumen["cantidad"], 3)
        self.assertEqual(resumen["por_categoria"]["comida"], 125.5)
        self.assertEqual(resumen["por_categoria"]["transporte"], 50.0)
        self.assertEqual(resumen["por_categoria"]["estudio"], 0.0)

    def test_usuario_demo_e_inicio_de_sesion(self):
        usuario = services.iniciar_sesion(
            {"usuario": "demo", "contrasena": "1234"}, self.conexion
        )
        self.assertEqual(set(usuario.keys()), {"id", "usuario"})
        self.assertEqual(usuario["usuario"], "demo")

        with self.assertRaises(ValueError) as contexto:
            services.iniciar_sesion(
                {"usuario": "demo", "contrasena": "incorrecta"}, self.conexion
            )
        self.assertIn("incorrectos", str(contexto.exception))

    def test_crear_usuario_y_duplicado(self):
        creado = services.crear_usuario(
            {"usuario": "Ana.Perez", "contrasena": "segura123"}, self.conexion
        )
        self.assertEqual(creado["usuario"], "ana.perez")
        self.assertEqual(set(creado.keys()), {"id", "usuario"})

        with self.assertRaises(ValueError):
            services.crear_usuario(
                {"usuario": "ana.perez", "contrasena": "otra1234"}, self.conexion
            )
        with self.assertRaises(ValueError):
            services.crear_usuario(
                {"usuario": "ab", "contrasena": "1234"}, self.conexion
            )

        sesion = services.iniciar_sesion(
            {"usuario": "ana.perez", "contrasena": "segura123"}, self.conexion
        )
        self.assertEqual(sesion["id"], creado["id"])


class TestAPI(unittest.TestCase):
    """Pruebas de la API levantando el servidor en un puerto libre."""

    def setUp(self):
        self.temporal = tempfile.TemporaryDirectory()
        self.ruta_db = Path(self.temporal.name) / "api.db"
        self.cookie = None
        self.servidor = app.crear_servidor("127.0.0.1", 0, self.ruta_db)
        self.servidor.silenciar_logs = True
        self.puerto = self.servidor.server_address[1]
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()
        self.hilo.join(timeout=5)
        self.temporal.cleanup()

    def pedir(self, metodo, ruta, datos=None):
        """Hace una petición y devuelve (código, cuerpo JSON)."""
        cuerpo = json.dumps(datos).encode("utf-8") if datos is not None else None
        cabeceras = {}
        if cuerpo:
            cabeceras["Content-Type"] = "application/json"
        if self.cookie:
            cabeceras["Cookie"] = self.cookie
        peticion = Request(
            f"http://127.0.0.1:{self.puerto}{ruta}",
            data=cuerpo,
            headers=cabeceras,
            method=metodo,
        )
        try:
            with urlopen(peticion, timeout=5) as respuesta:
                nueva_cookie = respuesta.headers.get("Set-Cookie")
                if nueva_cookie:
                    self.cookie = nueva_cookie.split(";")[0]
                return respuesta.status, json.loads(respuesta.read().decode("utf-8"))
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read().decode("utf-8"))

    def test_login_y_sesion(self):
        estado, error = self.pedir("GET", "/api/usuario")
        self.assertEqual(estado, 401)
        self.assertIn("sesión", error["error"])

        estado, datos = self.pedir(
            "POST", "/api/login", {"usuario": "demo", "contrasena": "1234"}
        )
        self.assertEqual(estado, 200)
        self.assertEqual(datos["usuario"], "demo")
        self.assertIsNotNone(self.cookie)

        estado, datos = self.pedir("GET", "/api/usuario")
        self.assertEqual(estado, 200)
        self.assertEqual(datos["usuario"], "demo")

        estado, datos = self.pedir("POST", "/api/logout")
        self.assertEqual(estado, 200)
        self.assertTrue(datos["sesion_cerrada"])

        estado, error = self.pedir("GET", "/api/usuario")
        self.assertEqual(estado, 401)

    def test_login_invalido(self):
        estado, error = self.pedir(
            "POST", "/api/login", {"usuario": "demo", "contrasena": "incorrecta"}
        )
        self.assertEqual(estado, 400)
        self.assertIn("incorrectos", error["error"])

    def test_salud(self):
        estado, datos = self.pedir("GET", "/api/salud")
        self.assertEqual(estado, 200)
        self.assertEqual(datos["estado"], "ok")

    def test_listar_y_crear(self):
        estado, lista = self.pedir("GET", "/api/gastos")
        self.assertEqual(estado, 200)
        self.assertEqual(len(lista), 3)

        estado, nuevo = self.pedir(
            "POST",
            "/api/gastos",
            {
                "descripcion": "Panadería",
                "monto": 8900,
                "categoria": "comida",
                "fecha": "2026-03-01",
            },
        )
        self.assertEqual(estado, 201)
        self.assertEqual(nuevo["descripcion"], "Panadería")

        estado, filtrados = self.pedir("GET", "/api/gastos?buscar=panader")
        self.assertEqual(estado, 200)
        self.assertEqual(len(filtrados), 1)

    def test_obtener_actualizar_y_eliminar(self):
        _, creado = self.pedir(
            "POST",
            "/api/gastos",
            {
                "descripcion": "Cuaderno",
                "monto": 12000,
                "categoria": "estudio",
                "fecha": "2026-03-02",
            },
        )
        identificador = creado["id"]

        estado, obtenido = self.pedir("GET", f"/api/gastos/{identificador}")
        self.assertEqual(estado, 200)
        self.assertEqual(obtenido["monto"], 12000.0)

        estado, actualizado = self.pedir(
            "PUT", f"/api/gastos/{identificador}", {"descripcion": "Cuaderno grande", "monto": 15000}
        )
        self.assertEqual(estado, 200)
        self.assertEqual(actualizado["descripcion"], "Cuaderno grande")

        estado, respuesta = self.pedir("DELETE", f"/api/gastos/{identificador}")
        self.assertEqual(estado, 200)
        self.assertTrue(respuesta["eliminado"])

        estado, error = self.pedir("GET", f"/api/gastos/{identificador}")
        self.assertEqual(estado, 404)
        self.assertIn("No existe", error["error"])

    def test_errores_400_y_404(self):
        estado, error = self.pedir(
            "POST",
            "/api/gastos",
            {"descripcion": "Inválido", "monto": 0, "categoria": "comida", "fecha": "2026-03-02"},
        )
        self.assertEqual(estado, 400)
        self.assertIn("monto", error["error"])

        estado, error = self.pedir("GET", "/api/gastos/no-es-numero")
        self.assertEqual(estado, 400)

        estado, error = self.pedir("GET", "/api/ruta-inexistente")
        self.assertEqual(estado, 404)

    def test_resumen_y_pagina(self):
        estado, datos = self.pedir("GET", "/api/resumen")
        self.assertEqual(estado, 200)
        self.assertIn("por_categoria", datos)
        self.assertIn("total", datos)

        with urlopen(f"http://127.0.0.1:{self.puerto}/", timeout=5) as respuesta:
            html = respuesta.read().decode("utf-8")
        self.assertEqual(respuesta.status, 200)
        self.assertIn("Mis Gastos", html)


if __name__ == "__main__":
    unittest.main()
