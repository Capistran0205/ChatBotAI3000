from mysql.connector import Error
from models.acciones import Acciones, TipoAccion, SistemaObjetivo
from config.conectorDataBase import get_connection  # Importamos el conector

class AccionesRepository:
    def __init__(self):
        # Credenciales de acceso para la base de datos (se actualizarán al hacer login)
        self.usuario_db = None
        self.password_db = None
    # Método para obtener una conexión activa a la base de datos
    def _obtener_conexion_activa(self):
        return get_connection(self.usuario_db, self.password_db)
    
    def registrar_accion(self, accion: Acciones) -> str:
        conexion = None
        cursor = None
        try:
            # Inicializamos la conexión y el cursor
            conexion = self._obtener_conexion_activa()  # Cambio de línea para usar el método de conexión
            cursor = conexion.cursor()
            # Preparar los argumentos en el orden que espera sp_registro_acciones:
            # (pa_descripcion, pa_proceso, pa_ruta_proceso, pa_tipo, pa_sistema_objetivo, pa_mensaje OUT)
            args = (
                accion.descripcion,
                accion.proceso,
                accion.ruta_proceso,
                accion.tipo.value,
                accion.sistema_objetivo.value,
                "" # pa_mensaje (OUT)
            )
            # Llamar al procedimiento almacenado
            result_args = cursor.callproc('sp_registro_acciones', args)
            conexion.commit()  # Confirmar la transacción
            # Retornar el mensaje de salida del procedimiento almacenado
            return result_args[5]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()
    
    def modificar_accion(self, accion: Acciones) -> str:
        conexion = None
        cursor = None
        try:
            # Inicializamos la conexión y el cursor
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            # Preparar argumentos en el orden de sp_modificacion_acciones:
            # (pa_id_accion, pa_descripcion, pa_proceso, pa_ruta_proceso, pa_tipo, pa_sistema_objetivo, pa_mensaje OUT)
            args = (
                accion.id,
                accion.descripcion,
                accion.proceso,
                accion.ruta_proceso,
                accion.tipo.value,
                accion.sistema_objetivo.value,
                "" # pa_mensaje (OUT)
            )
            # Llamar al procedimiento almacenado
            result_args = cursor.callproc('sp_modificacion_acciones', args)
            conexion.commit()  # Confirmar la transacción

            # Retornar el mensaje de salida del procedimiento almacenado
            return result_args[6]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion and conexion.is_connected():
                conexion.close()

    def baja_accion(self, id_accion: int) -> str:
        conexion = None
        cursor = None
        try:
            # Inicializamos la conexión y el cursor
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()

            # Preparar los argumentos para el procedimiento almacenado (se manda el id para la baja)
            args = (id_accion, "")

            # Llamar al procedimiento almacenado
            result_args = cursor.callproc('sp_baja_acciones', args)
            conexion.commit()  # Confirmar la transacción

            # Retornar el mensaje de salida del procedimiento almacenado
            return result_args[1]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()
    
    def consultar_acciones(self, id_accion : int = None) -> list:
        conexion = None
        cursor = None
        lista_acciones = []

        try:
            conexion = self._obtener_conexion_activa()
            # Se usa el cursor específicamente para consultas (usando dictionary=True para obtener resultados como diccionarios)
            cursor = conexion.cursor(dictionary=True)
            # Llamar al procedimiento almacenado para consultar acciones
            cursor.callproc('sp_consultar_acciones', (id_accion,))

            # El resultado del procedimiento almacenado se obtiene del cursor después de la llamada
            # Se recorre un stored_results para obtener el resultado de la consulta
            for result in cursor.stored_results():
                for row in result.fetchall():
                    # Mapear cada fila a un objeto de la clase Acciones
                    u = Acciones(
                        id=row['id_accion'],
                        descripcion=row['descripcion'],
                        tipo=TipoAccion(row['tipo']),
                        proceso=row['proceso'],
                        ruta_proceso=row['ruta_proceso'],
                        sistema_objetivo=SistemaObjetivo(row['sistema_objetivo']),
                        registro=row['fecha_registro'],
                        actualizacion=row['fecha_actualizacion'],
                        estado=row['estado']
                    )
                    lista_acciones.append(u)
            
            return lista_acciones
        
        except Error as e:
            print(f"Error al consultar acciones: {e}")
            return []
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()