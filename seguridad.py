"""Utilidades de contraseñas usando solo la biblioteca estándar.

Guardamos una sal (salt) y un hash PBKDF2 en hexadecimal; nunca la contraseña
en texto plano. La comparación es de tiempo constante para evitar filtraciones
por diferencias de tiempo.
"""

import hashlib
import hmac
import secrets

ITERACIONES = 60_000


def generar_hash(contrasena, sal_hex=None):
    """Devuelve (sal, hash) en hexadecimal para la contraseña indicada."""
    if not isinstance(contrasena, str):
        raise ValueError("La contraseña debe ser texto.")
    sal = secrets.token_bytes(16) if sal_hex is None else bytes.fromhex(sal_hex)
    digest = hashlib.pbkdf2_hmac(
        "sha256", contrasena.encode("utf-8"), sal, ITERACIONES
    )
    return sal.hex(), digest.hex()


def verificar_contrasena(contrasena, sal_hex, hash_hex):
    """Comprueba una contraseña contra la sal y el hash guardados."""
    if not isinstance(contrasena, str) or not sal_hex or not hash_hex:
        return False
    try:
        sal = bytes.fromhex(sal_hex)
        calculado = hashlib.pbkdf2_hmac(
            "sha256", contrasena.encode("utf-8"), sal, ITERACIONES
        ).hex()
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(calculado, hash_hex)
