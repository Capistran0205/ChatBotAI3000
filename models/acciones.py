# models/acciones.py
# ===================================
# Modelo para la entidad "Acciones"
# ===================================

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

# Excepciones espcíficas del modelo
class AccionesValidationError(ValueError):
    # Se puede lanzar esta excepción
    pass

class SistemaObjetivo(Enum):
    MULTIPLATAFORMA = "Multiplataforma"
    WINDOWS = "Windows"
    LINUX = "Linux"

class TipoAccion(Enum):
    ADIVINA_NUMERO = "Adivina el número"
    ACCION_SISTEMA_OPERATIVO = "Acción de sistema operativo"

# Entidad Acciones
@dataclass
class Acciones:
    # Atributos obligatorios (sin default) — primero
    descripcion: str
    tipo: TipoAccion
    proceso: str
    ruta_proceso: str
    # Atributos con default — después
    id: int | None = None
    sistema_objetivo: SistemaObjetivo = SistemaObjetivo.WINDOWS
    registro: datetime = field(default_factory=datetime.now)
    actualizacion: datetime = field(default_factory=datetime.now)
    estado: bool = True

    # Métodos de validación
    def __post_init__(self):
        self._validacion()

    def _validacion(self) -> None:
        # Validación de campos obligatorios
        if not self.descripcion:
            raise AccionesValidationError("La descripción no puede estar vacia")
        if not self.tipo:
            raise AccionesValidationError("La acción debe tener un tipo definido")
        if not self.proceso:
            raise AccionesValidationError("El proceso no puede estar vacio")
        if not self.ruta_proceso:
            raise AccionesValidationError("La ruta del proceso no puede estar vacia")
        if not self.sistema_objetivo:
            raise AccionesValidationError("El sistema objetivo no puede estar vacio")
