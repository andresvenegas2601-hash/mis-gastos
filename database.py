"""Capa de datos de Mis Gastos.

Se encarga únicamente de crear el archivo SQLite, las tablas ``gastos`` y
``usuarios``, y de devolver conexiones configuradas. Las reglas de negocio
viven en ``services.py``.
"""

from contextlib import closing
from pathlib import Path
import sqlite3

import seguridad

# Ruta por defecto: datos.db junto a este archivo.
RUTA_DB = Path(__file__).with_name("datos.db")

# Categorías permitidas por la aplicación.
CATEGORIAS = ("comida", "transporte", "estudio", "ocio", "otros")

# Registros de ejemplo que se cargan solo cuando la tabla está vacía.
GASTOS_EJEMPLO = (
    ("Almuerzo en la cafetería", 12500.0, "comida", "2026-01-15"),
    ("Boleto de bus", 3200.0, "transporte", "2026-01-16"),
    ("Curso de Python", 45000.0, "estudio", "2026-01-18"),
)

# Usuario de demostración que se crea solo si la tabla está vacía.
USUARIO_DEMO = "demo"
CONTRASENA_DEMO = "1234"


def conectar(ruta=None):
    """Devuelve una conexión a SQLite con filas tipo diccionario.

    Parámetros:
        ruta: ruta alternativa al archivo de base de datos (útil en pruebas).
              Si no se indica, se usa ``RUTA_DB``.
    """
    ruta = Path(ruta) if ruta is not None else RUTA_DB
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conexion = sqlite3.connect(ruta)
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def iniciar_db(ruta=None):
    """Crea el archivo y la tabla ``gastos`` si no existen.

    Además, inserta tres gastos de ejemplo cuando la tabla está vacía.
    Esta función se puede llamar muchas veces sin duplicar los ejemplos.
    """
    ruta = Path(ruta) if ruta is not None else RUTA_DB

    with closing(conectar(ruta)) as conexion:
        conexion.execute(
            """
            CREATE TABLE IF NOT EXISTS gastos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                descripcion TEXT NOT NULL,
                monto REAL NOT NULL CHECK (monto > 0),
                categoria TEXT NOT NULL,
                fecha TEXT NOT NULL
            )
            """
        )
        cantidad = conexion.execute("SELECT COUNT(*) FROM gastos").fetchone()[0]
        if cantidad == 0:
            conexion.executemany(
                """
                INSERT INTO gastos (descripcion, monto, categoria, fecha)
                VALUES (?, ?, ?, ?)
                """,
                GASTOS_EJEMPLO,
            )

        conexion.execute(
            """
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT NOT NULL UNIQUE,
                contrasena_hash TEXT NOT NULL,
                sal TEXT NOT NULL
            )
            """
        )
        cantidad_usuarios = conexion.execute(
            "SELECT COUNT(*) FROM usuarios"
        ).fetchone()[0]
        if cantidad_usuarios == 0:
            sal, hash_contrasena = seguridad.generar_hash(CONTRASENA_DEMO)
            conexion.execute(
                """
                INSERT INTO usuarios (usuario, contrasena_hash, sal)
                VALUES (?, ?, ?)
                """,
                (USUARIO_DEMO, hash_contrasena, sal),
            )
        conexion.commit()
