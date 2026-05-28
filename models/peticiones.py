# models/peticiones.py
# ===================================
# Modelo para la entidad "Peticiones"
# ===================================
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


# Excepciones específicas del modelo
class PeticionesValidationError(ValueError):
    pass


# Estado de la petición — espejo del ENUM en MySQL.
class EstadoPeticion(Enum):
    EXITOSA = "Exitosa"
    FALLIDA = "Fallida"
    CANCELADA = "Cancelada"


# Entidad Peticiones
@dataclass
class Peticiones:
    # Atributos obligatorios (sin default) — primero
    id_usuario: int
    texto_usuario: str

    # Atributos con default — después
    id: int | None = None
    # id_comando es NULL cuando el chat no encontró match (estado='Fallida'/'Cancelada').
    id_comando: int | None = None
    respuesta_bot: str = ""
    estado: EstadoPeticion = EstadoPeticion.FALLIDA
    fecha_peticion: datetime = field(default_factory=datetime.now)

    # Strings denormalizados que llegan del JOIN en sp_consultar_peticiones.
    # En registro quedan vacíos porque el ChatViewModel solo conoce los IDs.
    usuario_display: str = ""
    comando_display: str = ""

    def __post_init__(self):
        self._validacion()

    def _validacion(self) -> None:
        if not self.id_usuario:
            raise PeticionesValidationError("La petición debe estar asociada a un usuario.")
        if not self.texto_usuario or not self.texto_usuario.strip():
            raise PeticionesValidationError("El texto del usuario no puede estar vacío.")
        if not isinstance(self.estado, EstadoPeticion):
            raise PeticionesValidationError("El estado debe ser un EstadoPeticion válido.")
