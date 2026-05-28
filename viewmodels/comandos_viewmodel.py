from models.comandos import Comandos, ComandosValidationError
from repositories.comandos_repository import ComandosRepository


class ComandosViewModel:
    def __init__(self, repository: ComandosRepository):
        self.repository = repository

        # Propiedades para que la Vista observe el estado
        self.mensaje_estado = ""
        self.comando_actual = None  # Para operaciones de edición
        self.es_exitoso = False
        self.comandos_listado = []

    def registrar_nuevo_comando(self, datos: dict):
        """
        Recibe un diccionario con los datos de la vista (inputs del formulario).
        Espera: nombre, id_usuario, id_accion.
        """
        try:
            nuevo_comando = Comandos(
                nombre=datos.get('nombre'),
                id_usuario=int(datos.get('id_usuario')),
                id_accion=int(datos.get('id_accion')),
            )
            resultado = self.repository.registrar_comando(nuevo_comando)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()
        except ComandosValidationError as ve:
            self.mensaje_estado = f"Validación: {str(ve)}"
            self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error al registrar el comando: {str(e)}"
            self.es_exitoso = False

    def actualizar_comando(self, id_comando: int, datos: dict):
        """
        Maneja la modificación llamando a sp_modificacion_comandos.
        """
        try:
            comando_editado = Comandos(
                id=id_comando,
                nombre=datos.get('nombre'),
                id_usuario=int(datos.get('id_usuario')),
                id_accion=int(datos.get('id_accion')),
            )
            resultado = self.repository.modificar_comando(comando_editado)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()
        except ComandosValidationError as ve:
            self.mensaje_estado = f"Validación: {str(ve)}"
            self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error al actualizar el comando: {str(e)}"
            self.es_exitoso = False

    def eliminar_comando(self, id_comando: int):
        """
        Llama al borrado lógico mediante sp_baja_comandos.
        """
        resultado = self.repository.baja_comando(id_comando)
        self.mensaje_estado = resultado
        self.es_exitoso = "ERROR" not in resultado.upper()

    def consultar_comandos(self, id_comando: int = None):
        """
        Llama a sp_consultar_comandos y actualiza el listado observable.
        """
        try:
            self.comandos_listado = self.repository.consultar_comandos(id_comando)
            if self.comandos_listado:
                self.mensaje_estado = f"Se encontraron {len(self.comandos_listado)} comando(s)."
                self.es_exitoso = True
            else:
                self.mensaje_estado = "No hay comandos registrados o activos."
                self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error al consultar los comandos: {str(e)}"
            self.es_exitoso = False
