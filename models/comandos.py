# models/comandos.py
# ===================================
# Modelo para la entidad "Comandos"
# ===================================
from dataclasses import dataclass, field
from datetime import datetime


# Excepciones específicas del modelo
class ComandosValidationError(ValueError):
    # Se puede lanzar esta excepción
    pass


# Entidad Comandos
@dataclass
class Comandos:
    # Atributos obligatorios (sin default) — primero
    nombre: str
    id_usuario: int
    id_accion: int

    # Atributos con default — después
    id: int | None = None
    # Strings denormalizados que llegan del JOIN en sp_consultar_comandos.
    # En registro/modificación quedan vacíos porque la UI solo conoce los IDs.
    usuario_display: str = ""
    accion_descripcion: str = ""
    estado: bool = True
    registro: datetime = field(default_factory=datetime.now)
    actualizacion: datetime = field(default_factory=datetime.now)

    # Métodos de validación
    def __post_init__(self):
        self._validacion()

    def _validacion(self) -> None:
        if not self.nombre:
            raise ComandosValidationError("El nombre del comando no puede estar vacío.")
        if not self.id_usuario:
            raise ComandosValidationError("El comando debe estar asociado a un usuario.")
        if not self.id_accion:
            raise ComandosValidationError("El comando debe estar asociado a una acción.")
