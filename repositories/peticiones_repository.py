from mysql.connector import Error

from config.conectorDataBase import get_connection
from models.peticiones import Peticiones, EstadoPeticion


class PeticionesRepository:
    def __init__(self):
        # Credenciales de acceso a la base de datos (se actualizan al hacer login)
        self.usuario_db = None
        self.password_db = None

    def _obtener_conexion_activa(self):
        return get_connection(self.usuario_db, self.password_db)

    def registrar_peticion(self, peticion: Peticiones) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            # sp_registro_peticiones:
            # (pa_id_usuario, pa_id_comando, pa_texto_usuario, pa_respuesta_bot, pa_estado, pa_mensaje OUT)
            args = (
                peticion.id_usuario,
                peticion.id_comando,        # puede ser None → NULL en MySQL
                peticion.texto_usuario,
                peticion.respuesta_bot,
                peticion.estado.value,
                "",                          # pa_mensaje (OUT)
            )
            result_args = cursor.callproc('sp_registro_peticiones', args)
            conexion.commit()
            return result_args[5]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def consultar_peticiones(self, id_peticion: int = None,
                             id_usuario: int = None,
                             estado=None) -> list:
        """
        Filtros opcionales (cualquiera puede ir None):
          - id_peticion: para una específica
          - id_usuario:  Cliente → su id; Admin → None (ve todo)
          - estado: str ("Exitosa"/"Fallida"/"Cancelada") o EstadoPeticion
        """
        conexion = None
        cursor = None
        lista_peticiones = []
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor(dictionary=True)

            # Normalizar estado: aceptamos EstadoPeticion o str
            estado_str = estado.value if isinstance(estado, EstadoPeticion) else estado

            cursor.callproc('sp_consultar_peticiones', (id_peticion, id_usuario, estado_str))

            for result in cursor.stored_results():
                for row in result.fetchall():
                    p = Peticiones(
                        id_usuario=row['id_usuario'],
                        texto_usuario=row['texto_usuario'],
                        id=row['id_peticion'],
                        id_comando=row['id_comando'],            # puede venir NULL
                        respuesta_bot=row['respuesta_bot'] or "",
                        estado=EstadoPeticion(row['estado']),
                        fecha_peticion=row['fecha_peticion'],
                        usuario_display=row['usuario_display'],  # CONCAT del SP
                        comando_display=row['comando_display'],  # LEFT JOIN del SP
                    )
                    lista_peticiones.append(p)
            return lista_peticiones
        except Error as e:
            print(f"Error al consultar peticiones: {e}")
            return []
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()
