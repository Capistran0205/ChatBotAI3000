# config/conectorDataBase.py

# ===================================
# Capa de configuración de la base de datos (conector)
# ===================================
#
# Las credenciales se leen desde un archivo `.env` en la raíz del proyecto
# (cargado vía python-dotenv). El archivo `.env` NO se versiona en Git
# — ver `.env.example` para la plantilla. Si falta una variable crítica,
# fallamos al arrancar en lugar de conectar a algo incorrecto.

import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from mysql.connector.connection import MySQLConnection

# Carga .env desde la raíz del proyecto (un nivel arriba de /config).
_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ENV_PATH)


def _requerir(nombre: str) -> str:
    """Lee una variable de entorno obligatoria o falla con mensaje claro."""
    valor = os.getenv(nombre)
    if not valor:
        raise RuntimeError(
            f"Falta la variable de entorno '{nombre}'. "
            f"Crea un archivo .env en la raíz del proyecto "
            f"(usa .env.example como plantilla)."
        )
    return valor


# ── Configuración central ───────────────────────────────────
# Solo defaults para lo NO sensible (host/puerto/nombre de BD).
# Usuario y contraseña son obligatorios — sin ellos, fail-fast.
DB_CONFIG: dict[str, object] = {
    "host":     os.getenv("DB_HOST", "localhost"),
    "port":     int(os.getenv("DB_PORT", "3306")),
    "user":     _requerir("DB_USER"),
    "password": _requerir("DB_PASSWORD"),
    "database": os.getenv("DB_NAME", "chatbot_db"),
    "charset":  "utf8mb4",
    # autocommit=False → el Repository controla las transacciones
    "autocommit": False,
}


# Función para obtener la conexión
def get_connection(usuario_app=None, password_app=None) -> MySQLConnection:
    configuracion_actual = DB_CONFIG.copy()

    # Si recibimos un usuario validado, sobreescribimos la configuración base
    if usuario_app and password_app:
        configuracion_actual["user"] = usuario_app
        configuracion_actual["password"] = password_app

    try:
        connection = mysql.connector.connect(**configuracion_actual)
        cursor = connection.cursor()
        cursor.execute("SET ROLE ALL")  # Activar los permisos del usuario autenticado en MySQL
        cursor.close()
        return connection
    except mysql.connector.Error as err:
        raise ConnectionError(
            f"No se logró conectar a la base de datos: {err}"
        ) from err
