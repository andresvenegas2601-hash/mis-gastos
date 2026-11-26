"""Servidor web de Mis Gastos.

Solo se encarga de HTTP: rutas, códigos de estado, JSON y HTML. Las validaciones
y las operaciones con datos están en ``services.py``.
"""

from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import database
import services

HOST = "127.0.0.1"
PUERTO = 8000
RUTA_INDEX = Path(__file__).with_name("static").joinpath("index.html")
LIMITE_CUERPO = 1_000_000


class ManejadorGastos(BaseHTTPRequestHandler):
    """Maneja las peticiones HTTP de la página y de la API REST."""

    server_version = "MisGastos/1.0"

    def log_message(self, formato, *argumentos):
        """Muestra cada petición, salvo en pruebas para no ensuciar la salida."""
        if getattr(self.server, "silenciar_logs", False):
            return
        print(f"[Mis Gastos] {self.address_string()} - {formato % argumentos}")

    def _enviar_json(self, estado, datos):
        """Envía una respuesta JSON con codificación UTF-8."""
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_html(self, contenido):
        """Envía la página principal."""
        cuerpo = contenido.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _leer_json(self):
        """Lee y decodifica el cuerpo JSON de la petición."""
        cabecera = self.headers.get("Content-Length")
        if not cabecera:
            raise ValueError("Debes enviar un cuerpo JSON con los datos del gasto.")
        try:
            longitud = int(cabecera)
        except ValueError:
            raise ValueError("La cabecera Content-Length no es válida.") from None
        if longitud <= 0 or longitud > LIMITE_CUERPO:
            raise ValueError("El cuerpo JSON debe tener un tamaño válido.")

        try:
            datos = json.loads(self.rfile.read(longitud).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("El cuerpo debe ser un JSON válido.") from None
        if not isinstance(datos, dict):
            raise ValueError("El cuerpo debe ser un objeto JSON.")
        return datos

    def _api(self, metodo, ruta, consulta):
        """Enruta las peticiones de la API y devuelve (estado, datos)."""
        with closing(database.conectar(self.server.ruta_db)) as conexion:
            if ruta == "/api/salud":
                if metodo == "GET":
                    return 200, {"estado": "ok", "app": "Mis Gastos"}
                return 405, {"error": "Método no permitido para /api/salud."}

            if ruta == "/api/gastos":
                if metodo == "GET":
                    parametros = consulta.get("buscar") or consulta.get("filtro") or [""]
                    return 200, services.listar(parametros[0], conexion)
                if metodo == "POST":
                    return 201, services.crear(self._leer_json(), conexion)
                return 405, {"error": "Método no permitido para /api/gastos."}

            if ruta.startswith("/api/gastos/"):
                identificador = ruta[len("/api/gastos/") :]
                if not identificador or "/" in identificador:
                    return 404, {"error": "Ruta no encontrada."}
                if metodo == "GET":
                    return 200, services.obtener(identificador, conexion)
                if metodo == "PUT":
                    return 200, services.actualizar(
                        identificador, self._leer_json(), conexion
                    )
                if metodo == "DELETE":
                    eliminado = services.eliminar(identificador, conexion)
                    return 200, {"eliminado": True, "gasto": eliminado}
                return 405, {"error": "Método no permitido para /api/gastos/{id}."}

            if ruta == "/api/resumen":
                if metodo == "GET":
                    return 200, services.resumen(conexion)
                return 405, {"error": "Método no permitido para /api/resumen."}

        return 404, {"error": "Ruta no encontrada."}

    def _procesar(self, metodo):
        """Procesa una petición, convirtiendo errores en respuestas HTTP."""
        partes = urlsplit(self.path)
        ruta = "/" + partes.path.strip("/")
        consulta = parse_qs(partes.query, keep_blank_values=True)

        if ruta in ("/", "/index.html"):
            if metodo != "GET":
                self._enviar_json(405, {"error": "Método no permitido para esta página."})
                return
            try:
                html = RUTA_INDEX.read_text(encoding="utf-8")
            except OSError:
                self._enviar_json(500, {"error": "No se pudo leer static/index.html."})
                return
            self._enviar_html(html)
            return

        try:
            estado, datos = self._api(metodo, ruta, consulta)
        except ValueError as error:
            estado, datos = 400, {"error": str(error)}
        except LookupError as error:
            estado, datos = 404, {"error": str(error)}
        self._enviar_json(estado, datos)

    def do_GET(self):
        """Atiende peticiones GET."""
        self._procesar("GET")

    def do_POST(self):
        """Atiende peticiones POST."""
        self._procesar("POST")

    def do_PUT(self):
        """Atiende peticiones PUT."""
        self._procesar("PUT")

    def do_DELETE(self):
        """Atiende peticiones DELETE."""
        self._procesar("DELETE")


class ServidorGastos(ThreadingHTTPServer):
    """Servidor que recuerda qué archivo de base de datos debe usar."""

    def __init__(self, direccion, manejador, ruta_db=None):
        self.ruta_db = Path(ruta_db) if ruta_db is not None else database.RUTA_DB
        super().__init__(direccion, manejador)


def crear_servidor(host=HOST, port=PUERTO, ruta_db=None):
    """Crea el servidor, inicializa la base de datos y lo devuelve sin iniciarlo."""
    servidor = ServidorGastos((host, port), ManejadorGastos, ruta_db)
    database.iniciar_db(servidor.ruta_db)
    return servidor


def main():
    """Inicia el servidor en http://127.0.0.1:8000."""
    servidor = crear_servidor()
    print(f"Mis Gastos disponible en http://127.0.0.1:{servidor.server_address[1]}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
