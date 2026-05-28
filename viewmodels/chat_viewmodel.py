# viewmodels/chat_viewmodel.py
# ============================================================
# CHAT VIEWMODEL — Orquesta el ciclo completo de una petición:
#
#     usuario escribe texto
#         │
#         ▼
#   enviar_mensaje(texto) ──► arma "pendiente" + Timer(5s)
#                                 │
#                  cancelar_pendiente()        timer dispara
#                                 │                 │
#                                 ▼                 ▼
#                     registra CANCELADA   _ejecutar_pendiente()
#                                                   │
#                                                   ▼
#                                       motor.interpretar(texto)
#                                                   │
#                                            ¿match? ── no ──► FALLIDA
#                                                   │ sí
#                                                   ▼
#                                       ejecutor.ejecutar(accion, texto)
#                                                   │
#                                          (exito, mensaje)
#                                                   │
#                                                   ▼
#                                       registra EXITOSA / FALLIDA
#
# La vista interactúa vía dos callbacks (porque el timer
# dispara en otro hilo y necesitamos notificación push):
#
#   on_bot_response(mensaje: str, estado: EstadoPeticion)
#   on_pending_cleared()    # esconde el botón cancelar
# ============================================================

import threading
from typing import Callable, Optional

from models.peticiones import EstadoPeticion, Peticiones
from repositories.acciones_repository import AccionesRepository
from repositories.peticiones_repository import PeticionesRepository
from services.ejecutor_acciones import EjecutorAcciones
from services.motor_inferencia import MotorInferencia


# Ventana por defecto para cancelar — se puede sobrescribir por llamada.
SEGUNDOS_CANCELACION = 5.0


class ChatViewModel:
    def __init__(
        self,
        motor: MotorInferencia,
        ejecutor: EjecutorAcciones,
        peticiones_repository: PeticionesRepository,
        acciones_repository: AccionesRepository,
    ):
        self.motor = motor
        self.ejecutor = ejecutor
        self.peticiones_repository = peticiones_repository
        self.acciones_repository = acciones_repository

        # Sesión activa
        self.id_usuario_actual: Optional[int] = None
        # Caché id_accion → Acciones (se llena en iniciar_sesion).
        self._acciones_cache: dict = {}

        # Estado del pendiente (durante la ventana de cancelación)
        self._lock = threading.Lock()
        self._timer: Optional[threading.Timer] = None
        self._pendiente: Optional[dict] = None  # {"texto": str}

        # Callbacks que la Vista registra
        self.on_bot_response: Optional[Callable[[str, EstadoPeticion], None]] = None
        self.on_pending_cleared: Optional[Callable[[], None]] = None

        # Para diagnóstico
        self.mensaje_estado: str = ""

    # ─────────────────────────────────────────────────────────────
    # Ciclo de vida de sesión
    # ─────────────────────────────────────────────────────────────
    def iniciar_sesion(self, id_usuario: int) -> int:
        """Llamar tras login. Carga hechos Prolog + caché de acciones.

        Retorna la cantidad de comandos cargados en el motor.
        """
        self.id_usuario_actual = id_usuario
        cargados = self.motor.cargar_hechos()
        self._cargar_acciones()
        self.mensaje_estado = f"Chat listo: {cargados} comando(s) activos."
        return cargados

    def cerrar_sesion(self) -> None:
        """Llamar al logout. Cancela cualquier pendiente y limpia caché.

        También suelta los callbacks: la vista que los registró se va a
        desmontar y cualquier notificación en vuelo (un tick que justo iba a
        dispararse) intentaría tocar controles que ya no están vivos.
        """
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()
            self._timer = None
            self._pendiente = None
        self.id_usuario_actual = None
        self._acciones_cache = {}
        self.on_bot_response = None
        self.on_pending_cleared = None

    def _cargar_acciones(self) -> None:
        """Refresca el diccionario id_accion → Acciones (solo activas)."""
        try:
            todas = self.acciones_repository.consultar_acciones()
            self._acciones_cache = {a.id: a for a in todas if a.estado}
        except Exception as e:
            print(f"[ChatViewModel] Error al cargar acciones: {e}")
            self._acciones_cache = {}

    def recargar_conocimiento(self) -> int:
        """Llamar después de un CRUD de comandos/acciones para refrescar.

        Reaplica cargar_hechos del motor y recarga el caché de acciones.
        """
        if self.id_usuario_actual is None:
            return 0
        cargados = self.motor.cargar_hechos()
        self._cargar_acciones()
        return cargados

    # ─────────────────────────────────────────────────────────────
    # API que la Vista usa
    # ─────────────────────────────────────────────────────────────
    def hay_pendiente(self) -> bool:
        return self._pendiente is not None

    def enviar_mensaje(self, texto: str,
                       segundos: float = SEGUNDOS_CANCELACION) -> bool:
        """Inicia el procesamiento de un mensaje con ventana de cancelación.

        Retorna True si se aceptó, False si hay otro pendiente en curso.
        """
        if self.id_usuario_actual is None:
            self._notificar_bot("Sesión no iniciada.", EstadoPeticion.FALLIDA)
            return False
        if not texto or not texto.strip():
            return False

        with self._lock:
            if self._timer is not None:
                # Ya hay uno corriendo — ignorar para no apilar.
                return False
            self._pendiente = {"texto": texto.strip()}
            self._timer = threading.Timer(segundos, self._ejecutar_pendiente)
            self._timer.daemon = True
            self._timer.start()
        return True

    def cancelar_pendiente(self) -> bool:
        """Cancela el pendiente y lo registra como CANCELADA en BD."""
        with self._lock:
            if self._timer is None or self._pendiente is None:
                return False
            self._timer.cancel()
            texto = self._pendiente["texto"]
            self._timer = None
            self._pendiente = None

        # Fuera del lock — BD puede tardar.
        self._registrar_peticion(
            texto_usuario=texto,
            id_comando=None,
            respuesta_bot="(Petición cancelada por el usuario)",
            estado=EstadoPeticion.CANCELADA,
        )
        self._notificar_bot("Petición cancelada.", EstadoPeticion.CANCELADA)
        self._notificar_pendiente_limpio()
        return True

    # ─────────────────────────────────────────────────────────────
    # Trabajo asíncrono (se ejecuta en el hilo del Timer)
    # ─────────────────────────────────────────────────────────────
    def _ejecutar_pendiente(self) -> None:
        # Tomar el texto bajo lock y soltar el pendiente.
        with self._lock:
            if self._pendiente is None:
                return  # ya fue cancelado
            texto = self._pendiente["texto"]
            self._timer = None
            self._pendiente = None

        # Interpretar con el motor (Prolog).
        try:
            match = self.motor.interpretar(texto)
        except Exception as e:
            print(f"[ChatViewModel] Excepción en motor.interpretar: {e}")
            match = None

        if match is None:
            mensaje = ("No entendí tu mensaje. "
                       "Intenta con otras palabras o revisa tus comandos guardados.")
            estado = EstadoPeticion.FALLIDA
            id_comando = None
        else:
            id_comando, id_accion = match
            accion = self._acciones_cache.get(id_accion)
            if accion is None:
                mensaje = ("El comando está enlazado a una acción que no está "
                           "disponible o fue dada de baja.")
                estado = EstadoPeticion.FALLIDA
            else:
                try:
                    exito, mensaje = self.ejecutor.ejecutar(
                        accion, texto_usuario=texto
                    )
                    estado = EstadoPeticion.EXITOSA if exito else EstadoPeticion.FALLIDA
                except Exception as e:
                    print(f"[ChatViewModel] Excepción en ejecutor.ejecutar: {e}")
                    mensaje = f"Error al ejecutar la acción: {e}"
                    estado = EstadoPeticion.FALLIDA

        # Registrar en BD.
        self._registrar_peticion(
            texto_usuario=texto,
            id_comando=id_comando,
            respuesta_bot=mensaje,
            estado=estado,
        )

        # Notificar a la vista.
        self._notificar_bot(mensaje, estado)
        self._notificar_pendiente_limpio()

    # ─────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────
    def _registrar_peticion(self, texto_usuario: str, id_comando, respuesta_bot: str,
                             estado: EstadoPeticion) -> None:
        try:
            peticion = Peticiones(
                id_usuario=self.id_usuario_actual,
                texto_usuario=texto_usuario,
                id_comando=id_comando,
                respuesta_bot=respuesta_bot,
                estado=estado,
            )
            resultado = self.peticiones_repository.registrar_peticion(peticion)
            self.mensaje_estado = resultado
        except Exception as e:
            self.mensaje_estado = f"Error al registrar la petición: {e}"
            print(f"[ChatViewModel] {self.mensaje_estado}")

    def _notificar_bot(self, mensaje: str, estado: EstadoPeticion) -> None:
        cb = self.on_bot_response
        if cb is None:
            return
        try:
            cb(mensaje, estado)
        except Exception as e:
            print(f"[ChatViewModel] Error en on_bot_response: {e}")

    def _notificar_pendiente_limpio(self) -> None:
        cb = self.on_pending_cleared
        if cb is None:
            return
        try:
            cb()
        except Exception as e:
            print(f"[ChatViewModel] Error en on_pending_cleared: {e}")
