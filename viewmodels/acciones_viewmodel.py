from models.acciones import Acciones, AccionesValidationError, TipoAccion, SistemaObjetivo
from repositories.acciones_repository import AccionesRepository

class AccionesViewModel:
    def __init__(self, repository: AccionesRepository):
        self.repository = repository

        # Propiedades para que la Vista observe el estado
        self.mensaje_estado = ""
        self.accion_actual = None # Para operaciones de edición
        self.es_exitoso = False
        self.acciones_listado = []

    def registrar_nueva_accion(self, datos: dict):
        """
        Recibe un diccionario con los datos de la vista (inputs del formulario).
        """
        try:
            # Construir el objeto Acciones a partir de los datos recibidos
            nueva_accion = Acciones(
                descripcion = datos.get('descripcion'),
                tipo = TipoAccion(datos.get('tipo')),
                proceso = datos.get('proceso'),
                ruta_proceso = datos.get('ruta_proceso'),
                sistema_objetivo = SistemaObjetivo(datos.get('sistema_objetivo'))
            )
            # Enviar al repositorio para registrar la nueva acción
            resultado = self.repository.registrar_accion(nueva_accion)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()
        except AccionesValidationError as ve:
            self.mensaje_estado = f"Validación: {str(ve)}"
            self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error: {str(e)}"
            self.es_exitoso = False


    def actualizar_accion(self, id_accion: int, datos: dict):
        """
        Maneja la lógica de modificación llamando a sp_modificacion_acciones.
        """
        try:
            # Creamos el objeto Acciones con el ID proporcionado
            accion_editada = Acciones(
                id = id_accion,
                descripcion = datos.get('descripcion'),
                tipo = TipoAccion(datos.get('tipo')),
                proceso = datos.get('proceso'),
                ruta_proceso = datos.get('ruta_proceso'),
                sistema_objetivo = SistemaObjetivo(datos.get('sistema_objetivo'))
            )
            # Enviar al repositorio para actualizar la acción
            resultado = self.repository.modificar_accion(accion_editada)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()
        except AccionesValidationError as ve:
            self.mensaje_estado = f"Validación: {str(ve)}"
            self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error al actualizar la acción: {str(e)}"
            self.es_exitoso = False

    
    def eliminar_accion(self, id_accion: int):
        """
        Llama al borrado lógico mediante sp_baja_acciones.
        """
        resultado = self.repository.baja_accion(id_accion)
        self.mensaje_estado = resultado
        self.es_exitoso = "ERROR" not in resultado.upper()

    
    def consultar_acciones(self, id_accion: int = None):
        """
        Llama a sp_consultar_acciones y actualiza el listado observable.
        """
        try:
            self.acciones_listado = self.repository.consultar_acciones(id_accion)
            self.mensaje_estado = "Consulta exitosa."
            self.es_exitoso = True
        except Exception as e:
            self.mensaje_estado = f"Error al consultar las acciones: {str(e)}"
            self.es_exitoso = False