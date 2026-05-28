# services/motor_inferencia.py
# ============================================================
# MOTOR DE INFERENCIA — Adaptador Python ↔ SWI-Prolog (pyswip)
# ============================================================
# Carga los comandos del usuario logueado como hechos Prolog y
# expone interpretar(texto) para mapear lenguaje natural al par
# (id_comando, id_accion) que el ejecutor podrá disparar.
# ============================================================

import re
import unicodedata
from pathlib import Path

from pyswip import Prolog

from repositories.comandos_repository import ComandosRepository


# Ruta absoluta al archivo .pl con las reglas estáticas.
# Convertimos a "/" porque consult de Prolog espera forward slashes
# incluso en Windows.
_REGLAS_PL = (Path(__file__).resolve().parent.parent / "prolog" / "reglas.pl")
_REGLAS_PL_STR = str(_REGLAS_PL).replace("\\", "/")


def _normalizar(texto: str) -> str:
    """Minúsculas, sin acentos/diacríticos, espacios colapsados.

    Se aplica TANTO al nombre del comando antes de insertarlo como hecho,
    COMO al texto del usuario antes de la consulta — así el matching es
    insensible a mayúsculas, tildes y dobles espacios.
    """
    if not texto:
        return ""
    t = texto.lower().strip()
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"\s+", " ", t)
    return t


def _escapar_atom(s: str) -> str:
    """Escapa comillas simples para que no rompan un atom Prolog 'entre comillas'."""
    return s.replace("\\", "\\\\").replace("'", "\\'")


class MotorInferencia:
    def __init__(self, comandos_repository: ComandosRepository):
        self.repo = comandos_repository
        self.prolog = Prolog()
        # Cargar las reglas estáticas una sola vez.
        self.prolog.consult(_REGLAS_PL_STR)
        # Última cantidad de comandos cargados (útil para diagnóstico/UI).
        self.hechos_cargados = 0

    # ─────────────────────────────────────────────────────────────
    def cargar_hechos(self) -> int:
        """Limpia los hechos previos y carga TODOS los comandos activos.

        La base de hechos Prolog es compartida entre todos los usuarios:
        cualquier Cliente puede invocar un comando registrado por otro
        Cliente o por el Admin. La pantalla "Gestión de Comandos" sigue
        filtrando por id_usuario — eso es CRUD personal, esto es runtime.

        Retorna el número de comandos cargados como hechos. Llamar al
        login y tras cada CRUD de comandos para refrescar la base.
        """
        # 1. Limpiar hechos previos (retractall siempre tiene éxito)
        list(self.prolog.query("retractall(comando(_, _, _))"))

        # 2. Traer todos los comandos activos (sin filtro por usuario)
        filas = self.repo.consultar_comandos_para_motor()

        # 3. Insertar como hechos
        cargados = 0
        for id_comando, id_accion, nombre_raw in filas:
            nombre = _normalizar(nombre_raw)
            if not nombre:
                continue
            self.prolog.assertz(
                f"comando({id_comando}, {id_accion}, '{_escapar_atom(nombre)}')"
            )
            cargados += 1

        self.hechos_cargados = cargados
        return cargados

    # ─────────────────────────────────────────────────────────────
    def interpretar(self, texto: str):
        """Busca el mejor match para `texto` en los hechos cargados.

        Retorna:
            (id_comando, id_accion)  si hay match
            None                     si no hay coincidencia
        """
        texto_norm = _normalizar(texto)
        if not texto_norm:
            return None
        try:
            resultados = list(self.prolog.query(
                f"mejor_match('{_escapar_atom(texto_norm)}', IdComando, IdAccion)"
            ))
        except Exception as e:
            print(f"[MotorInferencia] Error en query Prolog: {e}")
            return None
        if not resultados:
            return None
        primero = resultados[0]
        return (int(primero["IdComando"]), int(primero["IdAccion"]))
