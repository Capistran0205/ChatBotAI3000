from mysql.connector import Error

from config.conectorDataBase import get_connection
from models.comandos import Comandos


class ComandosRepository:
    def __init__(self):
        # Credenciales de acceso para la base de datos (se actualizan al hacer login)
        self.usuario_db = None
        self.password_db = None

    def _obtener_conexion_activa(self):
        return get_connection(self.usuario_db, self.password_db)

    def registrar_comando(self, comando: Comandos) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            # sp_registro_comandos: (pa_id_accion, pa_id_usuario, pa_nombre, pa_mensaje OUT)
            args = (
                comando.id_accion,
                comando.id_usuario,
                comando.nombre,
                "",  # pa_mensaje (OUT)
            )
            result_args = cursor.callproc('sp_registro_comandos', args)
            conexion.commit()
            return result_args[3]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def modificar_comando(self, comando: Comandos) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            # sp_modificacion_comandos: (pa_id_comando, pa_id_accion, pa_id_usuario, pa_nombre, pa_mensaje OUT)
            args = (
                comando.id,
                comando.id_accion,
                comando.id_usuario,
                comando.nombre,
                "",  # pa_mensaje (OUT)
            )
            result_args = cursor.callproc('sp_modificacion_comandos', args)
            conexion.commit()
            return result_args[4]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def baja_comando(self, id_comando: int) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            args = (id_comando, "")  # (pa_id_comando, pa_mensaje OUT)
            result_args = cursor.callproc('sp_baja_comandos', args)
            conexion.commit()
            return result_args[1]
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def consultar_comandos_para_motor(self) -> list[tuple[int, int, str]]:
        """Trae todos los comandos ACTIVOS para que el motor Prolog los cargue.

        A diferencia de `consultar_comandos`, este SP no hace JOIN — solo
        regresa el mínimo que el motor necesita (id_comando, id_accion, nombre)
        y, crucialmente, NO filtra por usuario: la base de hechos es
        compartida entre todos los usuarios del sistema.
        """
        conexion = None
        cursor = None
        filas: list[tuple[int, int, str]] = []
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor(dictionary=True)
            # El SP acepta un id_comando opcional; pasamos None para traer todos.
            cursor.callproc('sp_consultar_comandos_peticiones', (None,))
            for result in cursor.stored_results():
                for row in result.fetchall():
                    filas.append((row['id_comando'], row['id_accion'], row['nombre']))
            return filas
        except Error as e:
            print(f"Error al consultar comandos para motor: {e}")
            return []
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def consultar_comandos(self, id_comando: int = None) -> list:
        conexion = None
        cursor = None
        lista_comandos = []
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor(dictionary=True)
            cursor.callproc('sp_consultar_comandos', (id_comando,))

            # sp_consultar_comandos hace JOIN con usuarios/acciones y devuelve:
            # id_comando, id_accion, descripcion (de acciones), id_usuario,
            # usuario (CONCAT), nombre, estado, fecha_registro, fecha_actualizacion
            for result in cursor.stored_results():
                for row in result.fetchall():
                    c = Comandos(
                        nombre=row['nombre'],
                        id_usuario=row['id_usuario'],
                        id_accion=row['id_accion'],
                        id=row['id_comando'],
                        usuario_display=row['usuario'],          # CONCAT del SP
                        accion_descripcion=row['descripcion'],   # JOIN con acciones
                        estado=row['estado'],
                        registro=row['fecha_registro'],
                        actualizacion=row['fecha_actualizacion'],
                    )
                    lista_comandos.append(c)
            return lista_comandos
        except Error as e:
            print(f"Error al consultar comandos: {e}")
            return []
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()
