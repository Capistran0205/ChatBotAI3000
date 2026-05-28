# services/voice_recognizer.py
# ============================================================
# RECONOCIMIENTO DE VOZ — Wrapper sobre `speech_recognition`
# ============================================================
# Una sola llamada bloqueante (`escuchar`) que:
#   1. Calibra ruido ambiente brevemente (0.4s).
#   2. Escucha hasta detectar ~0.8s de silencio (default de la lib),
#      con tope duro `phrase_time_limit` para que nunca se cuelgue.
#   3. Transcribe con Google Web Speech (gratis, requiere internet)
#      forzando `language="es-ES"`.
#
# La vista debe invocarlo desde un thread background — `escuchar`
# se bloquea mientras dura la captura y la transcripción.
# ============================================================

import speech_recognition as sr


class VoiceRecognizer:
    def __init__(self, language: str = "es-MX",
                 phrase_time_limit: float = 8.0,
                 listen_timeout: float = 5.0):
        self._recognizer = sr.Recognizer()
        self._language = language
        self._phrase_time_limit = phrase_time_limit
        # `timeout` es cuánto esperamos a que EMPIECE a hablar antes de abortar.
        self._listen_timeout = listen_timeout

    def escuchar(self) -> tuple[bool, str]:
        """Captura audio y devuelve (exito, texto_o_error).

        Comportamiento de corte: VAD (corta solo cuando detecta silencio
        sostenido). El `phrase_time_limit` evita que se cuelgue si el
        usuario nunca para de hablar; el `listen_timeout` evita que se
        cuelgue si el usuario nunca empieza.
        """
        try:
            with sr.Microphone() as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                try:
                    audio = self._recognizer.listen(
                        source,
                        timeout=self._listen_timeout,
                        phrase_time_limit=self._phrase_time_limit,
                    )
                except sr.WaitTimeoutError:
                    return (False, "No detecté tu voz. Intenta de nuevo.")
        except OSError as e:
            return (False, f"No se pudo abrir el micrófono: {e}")
        except Exception as e:
            return (False, f"Error al capturar audio: {e}")

        try:
            texto = self._recognizer.recognize_google(
                audio, language=self._language
            )
            return (True, texto)
        except sr.UnknownValueError:
            return (False, "No entendí lo que dijiste. Intenta de nuevo.")
        except sr.RequestError as e:
            return (False, f"Sin conexión al servicio de voz: {e}")
        except Exception as e:
            return (False, f"Error al transcribir: {e}")