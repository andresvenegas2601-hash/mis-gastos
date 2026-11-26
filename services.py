"""Reglas de negocio y validaciones de Mis Gastos.

Todas las funciones usan consultas SQL con parámetros ``?``. Los errores de
datos se informan con ``ValueError`` y los registros ausentes con ``LookupError``.
"""

from datetime import datetime
import math
import re

import database
import seguridad

# Campos obligatorios de la entidad Gasto.
CAMPOS = ("descripcion", "monto", "categoria", "fecha")

# Formato estricto AAAA-MM-DD.
PATRON_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")

# Usuarios permitidos: letras, números, punto, guion y guion bajo.
PATRON_USUARIO = re.compile(r"^[A-Za-z0-9._-]{3,30}$")


def _formatear(fila):
    """Convierte una fila de SQLite en un diccionario público."""
    return {
        "id": fila["id"],
        "descripcion": fila["descripcion"],
        "monto": fila["monto"],
        "categoria": fila["categoria"],
        "fecha": fila["fecha"],
    }


def validar_descripcion(valor):
    """Valida la descripción y la devuelve sin espacios sobrantes."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError("La descripción es obligatoria y no puede estar vacía.")
    descripcion = valor.strip()
    if len(descripcion) > 100:
        raise ValueError("La descripción no puede superar los 100 caracteres.")
    return descripcion


def validar_monto(valor):
    """Valida que el monto sea un número finito mayor que cero."""
    if isinstance(valor, bool):
        raise ValueError("El monto debe ser un número mayor que 0.")
    try:
        monto = float(valor)
    except (TypeError, ValueError):
        raise ValueError("El monto debe ser un número mayor que 0.") from None
    if not math.isfinite(monto) or monto <= 0:
        raise ValueError("El monto debe ser un número mayor que 0.")
    return round(monto, 2)


def validar_categoria(valor):
    """Valida la categoría y la normaliza a minúsculas."""
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError("La categoría es obligatoria.")
    categoria = valor.strip().lower()
    if categoria not in database.CATEGORIAS:
        opciones = ", ".join(database.CATEGORIAS)
        raise ValueError(f"La categoría debe ser una de: {opciones}.")
    return categoria


def validar_fecha(valor):
    """Valida una fecha real en formato AAAA-MM-DD."""
    if not isinstance(valor, str) or not PATRON_FECHA.fullmatch(valor.strip()):
        raise ValueError("La fecha debe tener el formato AAAA-MM-DD y ser válida.")
    fecha = valor.strip()
    try:
        datetime.strptime(fecha, "%Y-%m-%d")
    except ValueError:
        raise ValueError("La fecha debe tener el formato AAAA-MM-DD y ser válida.") from None
    return fecha


def validar_id(valor):
    """Valida un identificador positivo, aceptando también texto numérico."""
    if isinstance(valor, bool):
        raise ValueError("El id debe ser un número entero positivo.")
    if isinstance(valor, int):
        identificador = valor
    elif isinstance(valor, str) and valor.strip().isdigit():
        identificador = int(valor.strip())
    else:
        raise ValueError("El id debe ser un número entero positivo.")
    if identificador <= 0:
        raise ValueError("El id debe ser un número entero positivo.")
    return identificador


def _normalizar(datos, base=None):
    """Valida los cuatro campos y devuelve un diccionario limpio.

    Si se entrega ``base`` (un gasto existente), los campos ausentes se toman
    de ahí, lo que permite actualizaciones parciales.
    """
    if not isinstance(datos, dict):
        raise ValueError("Los datos del gasto deben ser un objeto JSON.")

    validadores = {
        "descripcion": validar_descripcion,
        "monto": validar_monto,
        "categoria": validar_categoria,
        "fecha": validar_fecha,
    }
    resultado = dict(base) if base else {}

    for campo in CAMPOS:
        if campo in datos:
            resultado[campo] = validadores[campo](datos[campo])
        elif campo not in resultado:
            raise ValueError(f"Falta el campo obligatorio: {campo}.")
    return {campo: resultado[campo] for campo in CAMPOS}


def crear(datos, conexion=None):
    """Crea un gasto y lo devuelve con su id asignado."""
    valores = _normalizar(datos)
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        cursor = conexion.execute(
            """
            INSERT INTO gastos (descripcion, monto, categoria, fecha)
            VALUES (?, ?, ?, ?)
            """,
            tuple(valores[campo] for campo in CAMPOS),
        )
        conexion.commit()
        return obtener(cursor.lastrowid, conexion)
    finally:
        if propia:
            conexion.close()


def listar(filtro=None, conexion=None):
    """Devuelve todos los gastos, o solo los que coinciden con un texto.

    El filtro se aplica sobre la descripción y trata ``%`` y ``_`` como texto
    normal, no como comodines de SQL.
    """
    if filtro is not None and not isinstance(filtro, str):
        raise ValueError("El filtro de búsqueda debe ser texto.")

    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        texto = (filtro or "").strip()
        if texto:
            texto = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            filtro_sql = f"%{texto}%"
            cursor = conexion.execute(
                """
                SELECT id, descripcion, monto, categoria, fecha
                FROM gastos
                WHERE descripcion LIKE ? ESCAPE '\\'
                ORDER BY fecha DESC, id DESC
                """,
                (filtro_sql,),
            )
        else:
            cursor = conexion.execute(
                """
                SELECT id, descripcion, monto, categoria, fecha
                FROM gastos
                ORDER BY fecha DESC, id DESC
                """
            )
        return [_formatear(fila) for fila in cursor.fetchall()]
    finally:
        if propia:
            conexion.close()


def obtener(identificador, conexion=None):
    """Devuelve un gasto por id o lanza ``LookupError`` si no existe."""
    id_valido = validar_id(identificador)
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        fila = conexion.execute(
            """
            SELECT id, descripcion, monto, categoria, fecha
            FROM gastos
            WHERE id = ?
            """,
            (id_valido,),
        ).fetchone()
        if fila is None:
            raise LookupError(f"No existe un gasto con id {id_valido}.")
        return _formatear(fila)
    finally:
        if propia:
            conexion.close()


def actualizar(identificador, datos, conexion=None):
    """Actualiza un gasto existente y devuelve la versión actualizada."""
    id_valido = validar_id(identificador)
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        actual = obtener(id_valido, conexion)
        valores = _normalizar(datos, base=actual)
        conexion.execute(
            """
            UPDATE gastos
            SET descripcion = ?, monto = ?, categoria = ?, fecha = ?
            WHERE id = ?
            """,
            (*(valores[campo] for campo in CAMPOS), id_valido),
        )
        conexion.commit()
        return obtener(id_valido, conexion)
    finally:
        if propia:
            conexion.close()


def eliminar(identificador, conexion=None):
    """Elimina un gasto existente y devuelve el registro eliminado."""
    id_valido = validar_id(identificador)
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        actual = obtener(id_valido, conexion)
        conexion.execute("DELETE FROM gastos WHERE id = ?", (id_valido,))
        conexion.commit()
        return actual
    finally:
        if propia:
            conexion.close()


def resumen(conexion=None):
    """Devuelve el total gastado, la cantidad y el total por categoría."""
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        total, cantidad = conexion.execute(
            "SELECT COALESCE(SUM(monto), 0), COUNT(*) FROM gastos"
        ).fetchone()

        por_categoria = {categoria: 0.0 for categoria in database.CATEGORIAS}
        for fila in conexion.execute(
            "SELECT categoria, SUM(monto) FROM gastos GROUP BY categoria"
        ):
            categoria, subtotal = fila
            if categoria in por_categoria:
                por_categoria[categoria] = round(subtotal or 0.0, 2)

        return {
            "total": round(total or 0.0, 2),
            "cantidad": cantidad,
            "por_categoria": por_categoria,
        }
    finally:
        if propia:
            conexion.close()


def validar_usuario(valor):
    """Valida el nombre de usuario y lo normaliza a minúsculas."""
    if not isinstance(valor, str) or not PATRON_USUARIO.fullmatch(valor.strip()):
        raise ValueError(
            "El usuario debe tener entre 3 y 30 caracteres "
            "(letras, números, punto, guion o guion bajo)."
        )
    return valor.strip().lower()


def validar_contrasena(valor):
    """Valida que la contraseña tenga al menos 4 caracteres."""
    if not isinstance(valor, str) or len(valor.strip()) < 4:
        raise ValueError("La contraseña debe tener al menos 4 caracteres.")
    return valor.strip()


def _formatear_usuario(fila):
    """Devuelve los datos públicos del usuario, sin hash ni sal."""
    return {"id": fila["id"], "usuario": fila["usuario"]}


def crear_usuario(datos, conexion=None):
    """Registra un usuario guardando solo su sal y hash de contraseña."""
    if not isinstance(datos, dict):
        raise ValueError("Los datos del usuario deben ser un objeto JSON.")
    usuario = validar_usuario(datos.get("usuario"))
    contrasena = validar_contrasena(datos.get("contrasena"))

    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        existe = conexion.execute(
            "SELECT id FROM usuarios WHERE usuario = ?", (usuario,)
        ).fetchone()
        if existe is not None:
            raise ValueError("Ya existe un usuario con ese nombre.")

        sal, hash_contrasena = seguridad.generar_hash(contrasena)
        cursor = conexion.execute(
            """
            INSERT INTO usuarios (usuario, contrasena_hash, sal)
            VALUES (?, ?, ?)
            """,
            (usuario, hash_contrasena, sal),
        )
        conexion.commit()
        return obtener_usuario(cursor.lastrowid, conexion)
    finally:
        if propia:
            conexion.close()


def obtener_usuario(identificador, conexion=None):
    """Devuelve un usuario por id o lanza ``LookupError`` si no existe."""
    id_valido = validar_id(identificador)
    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        fila = conexion.execute(
            "SELECT id, usuario FROM usuarios WHERE id = ?", (id_valido,)
        ).fetchone()
        if fila is None:
            raise LookupError(f"No existe un usuario con id {id_valido}.")
        return _formatear_usuario(fila)
    finally:
        if propia:
            conexion.close()


def iniciar_sesion(datos, conexion=None):
    """Verifica usuario y contraseña; devuelve los datos públicos del usuario."""
    if not isinstance(datos, dict):
        raise ValueError("Los datos de acceso deben ser un objeto JSON.")
    usuario = validar_usuario(datos.get("usuario"))
    contrasena = validar_contrasena(datos.get("contrasena"))

    propia = conexion is None
    conexion = conexion if conexion is not None else database.conectar()
    try:
        fila = conexion.execute(
            """
            SELECT id, usuario, contrasena_hash, sal
            FROM usuarios
            WHERE usuario = ?
            """,
            (usuario,),
        ).fetchone()
        if fila is None or not seguridad.verificar_contrasena(
            contrasena, fila["sal"], fila["contrasena_hash"]
        ):
            raise ValueError("Usuario o contraseña incorrectos.")
        return _formatear_usuario(fila)
    finally:
        if propia:
            conexion.close()
