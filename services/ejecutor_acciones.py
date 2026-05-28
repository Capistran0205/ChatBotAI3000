# services/ejecutor_acciones.py
# ============================================================
# EJECUTOR DE ACCIONES
# ============================================================
# Recibe una Acción ya resuelta por el MotorInferencia y la
# despacha al subsistema correspondiente:
#
#   • TipoAccion.ACCION_SISTEMA_OPERATIVO
#       - SistemaObjetivo.MULTIPLATAFORMA → webbrowser.open()
#       - SistemaObjetivo.WINDOWS / LINUX → subprocess.Popen()
#   • TipoAccion.ADIVINA_NUMERO
#       - Extrae la palabra numérica en español del mensaje
#         del usuario y responde con el dígito.
#         (Stateless — no hay partida ni intentos.)
#
# Contrato: ejecutar(accion, texto_usuario) → (exito, mensaje)
# ============================================================

import platform
import re
import shlex
import subprocess
import unicodedata
import webbrowser

from models.acciones import Acciones, SistemaObjetivo, TipoAccion


# ─────────────────────────────────────────────────────────────
# Tabla de números en español (forma normalizada — sin acentos)
# ─────────────────────────────────────────────────────────────
_NUMEROS_UNICOS: dict[str, int] = {
    "cero": 0, "uno": 1, "una": 1, "un": 1,
    "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
    "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
    "diez": 10, "once": 11, "doce": 12, "trece": 13,
    "catorce": 14, "quince": 15,
    "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19,
    "veinte": 20,
    "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23,
    "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26,
    "veintisiete": 27, "veintiocho": 28, "veintinueve": 29,
    "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
    "cien": 100, "ciento": 100,
}

_DECENAS_COMPUESTAS: dict[str, int] = {
    "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90,
}

_UNIDADES_COMPUESTAS: dict[str, int] = {
    "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4,
    "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
}


def _normalizar(texto: str) -> str:
    """minúsculas + sin acentos + espacios colapsados."""
    if not texto:
        return ""
    t = texto.lower().strip()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\s+", " ", t)
    return t


def _texto_a_numero(texto: str) -> int | None:
    """Busca la primera palabra numérica en español dentro del texto.

    Reconoce 0–100 incluyendo compuestos del tipo «treinta y dos».
    Retorna None si no encuentra ningún número.
    """
    norm = _normalizar(texto)
    if not norm:
        return None
    tokens = norm.split()

    # 1) Compuesto «<decena> y <unidad>» — gana sobre la palabra suelta.
    for i in range(len(tokens) - 2):
        if (tokens[i] in _DECENAS_COMPUESTAS
                and tokens[i + 1] == "y"
                and tokens[i + 2] in _UNIDADES_COMPUESTAS):
            return _DECENAS_COMPUESTAS[tokens[i]] + _UNIDADES_COMPUESTAS[tokens[i + 2]]

    # 2) Cualquier palabra suelta que sea un número.
    for tok in tokens:
        if tok in _NUMEROS_UNICOS:
            return _NUMEROS_UNICOS[tok]

    return None


# ─────────────────────────────────────────────────────────────
# Ejecutor
# ─────────────────────────────────────────────────────────────
class EjecutorAcciones:
    def __init__(self):
        # Plataforma detectada una sola vez.
        self._so_actual = platform.system()  # "Windows" | "Linux" | "Multiplataforma"

    def ejecutar(self, accion: Acciones, texto_usuario: str = "") -> tuple[bool, str]:
        """Despacha la acción a su subsistema. Retorna (exito, mensaje).

        `texto_usuario` solo se usa para ADIVINA_NUMERO, que extrae la
        palabra numérica del mensaje original del usuario.
        """
        if accion.tipo == TipoAccion.ADIVINA_NUMERO:
            return self._responder_numero(texto_usuario)
        if accion.tipo == TipoAccion.ACCION_SISTEMA_OPERATIVO:
            return self._lanzar_proceso(accion)
        return (False, f"Tipo de acción no soportado: {accion.tipo}.")

    # ─────────────────────────────────────────────────────────────
    # Internos
    # ─────────────────────────────────────────────────────────────
    def _responder_numero(self, texto_usuario: str) -> tuple[bool, str]:
        n = _texto_a_numero(texto_usuario)
        if n is None:
            return (
                False,
                "No encontré un número en tu mensaje. "
                "Prueba con algo como «¿cuál es el doce?» o «dime el treinta y dos».",
            )
        return (True, f"El número que mencionas es el '{n}'.")

    def _lanzar_proceso(self, accion: Acciones) -> tuple[bool, str]:
        sistema = accion.sistema_objetivo
        ruta = (accion.ruta_proceso or "").strip()
        if not ruta or ruta.upper() == "N/A":
            return (False, "La acción no tiene una ruta de proceso válida.")

        # Multiplataforma → siempre con webbrowser (URLs).
        if sistema == SistemaObjetivo.MULTIPLATAFORMA:
            try:
                ok = webbrowser.open(ruta)
                if ok:
                    return (True, f"Ejecutando '{accion.descripcion}'.")
                return (False, f"No se pudo abrir '{accion.descripcion}'.")
            except Exception as e:
                return (False, f"Error al abrir el navegador: {e}")

        # SO específico → validar coincidencia con la plataforma actual.
        if sistema == SistemaObjetivo.WINDOWS and self._so_actual != "Windows":
            return (False, f"Esta acción es para Windows pero estás en {self._so_actual}.")
        if sistema == SistemaObjetivo.LINUX and self._so_actual != "Linux":
            return (False, f"Esta acción es para Linux pero estás en {self._so_actual}.")

        # Lanzamiento real con subprocess (shell=False por seguridad).
        try:
            if self._so_actual == "Windows":
                # En Windows, Popen acepta string y respeta comillas para
                # rutas absolutas con espacios. shell=False evita inyección.
                subprocess.Popen(ruta, shell=False)
            else:
                # En POSIX, shlex.split respeta comillas y separa args.
                subprocess.Popen(shlex.split(ruta), shell=False)
            return (True, f"Abriendo '{accion.descripcion}'.")
        except FileNotFoundError:
            return (False, f"No se encontró el ejecutable: {ruta}")
        except PermissionError:
            return (False, f"Permisos insuficientes para ejecutar: {ruta}")
        except Exception as e:
            return (False, f"Error al ejecutar la acción: {e}")