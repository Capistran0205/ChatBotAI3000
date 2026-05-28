# models/clientes.py
# ===================================
# Modelo para la entidad "Cliente"
# ===================================
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
# Excepciones específicas del modelo
class ClienteValidationError(ValueError):
    # Se puede lanzar esta excepción
    pass

class TipoUsuario(Enum):
    ADMINISTRADOR = "Administrador"
    CLIENTE = "Cliente"
# Entidad Cliente
@dataclass
class Usuarios:
# 1. PRIMERO: Atributos obligatorios (SIN valor por defecto)
    nombre: str 
    primer_apellido: str
    segundo_apellido: str
    nombre_usuario: str
    contrasena: str

    # 2. DESPUÉS: Atributos opcionales (CON valor por defecto)
    id: int | None = None
    tipo_usuario: TipoUsuario = TipoUsuario.CLIENTE
    registro: datetime = field(default_factory=datetime.now)
    actualizacion: datetime = field(default_factory=datetime.now)
    estado: bool = True

    # Métodos de validación
    def __post_init__(self):
        self._validacion()

    def _validacion(self) -> None:
        # Validación de campos obligatorios
        if not self.nombre:
            raise ClienteValidationError("El nombre es obligatorio.")
        if not self.primer_apellido:
            raise ClienteValidationError("El primer apellido es obligatorio.")
        if not self.segundo_apellido:
            raise ClienteValidationError("El segundo apellido es obligatorio.")
        if not self.nombre_usuario:
            raise ClienteValidationError("El nombre de usuario es obligatorio.")
        if not self.contrasena:
            raise ClienteValidationError("La contraseña es obligatoria.")
        
        # Validación de longitud
        if len(self.nombre) > 50:
            raise ClienteValidationError("El nombre no puede exceder 50 caracteres.")
        if len(self.primer_apellido) > 50:
            raise ClienteValidationError("El primer apellido no puede exceder 50 caracteres.")
        if len(self.segundo_apellido) > 50:
            raise ClienteValidationError("El segundo apellido no puede exceder 50 caracteres.")
        if len(self.nombre_usuario) > 20:
            raise ClienteValidationError("El nombre de usuario no puede exceder 20 caracteres.")
        if len(self.contrasena) < 8:
            raise ClienteValidationError("La contraseña debe tener al menos 8 caracteres.")
        
    # Representación de la entidad
    def __str__(self) -> str:
        status = "Activo" if self.estado else "Inactivo"
        return f"""Usuario(nombre = {self.nombre}, 
                           primer apellido  = {self.primer_apellido}, 
                           segundo apellido = {self.segundo_apellido}, 
                           nombre de usuario = {self.nombre_usuario}, 
                           estado = {status})"""