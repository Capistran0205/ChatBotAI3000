from mysql.connector import Error
from models.usuarios import Usuarios, TipoUsuario
from config.conectorDataBase import get_connection  # Importamos el conector
import bcrypt  # Para manejo de contraseñas (si decides implementarlo)

class UsuariosRepository:
    def __init__(self):
        # Credenciales de acceso para la base de datos (se actualizarán al hacer login)
        self.usuario_db = None
        self.password_db = None

    def _obtener_conexion_activa(self):
        return get_connection(self.usuario_db, self.password_db)

    def registrar_usuario(self, usuario: Usuarios, contraseña_plana: str) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()  # Cambio de línea para usar el método de conexión
            cursor = conexion.cursor()            

            args = (
                usuario.nombre,
                usuario.primer_apellido,
                usuario.segundo_apellido,
                usuario.nombre_usuario,
                usuario.contrasena,
                contraseña_plana, # <-- Contraseña en texto plano para MySQL
                usuario.tipo_usuario.value,
                "" # pa_mensaje (OUT)
            )
            
            result_args = cursor.callproc('sp_registro_usuarios', args)
            conexion.commit()

            return result_args[7]

        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor:
                cursor.close()
            if conexion and conexion.is_connected():
                conexion.close()

    def modificar_usuario(self, usuario: Usuarios, contraseña_plana: str) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            
            args = (
                usuario.id,
                usuario.nombre,
                usuario.primer_apellido,
                usuario.segundo_apellido,
                usuario.nombre_usuario,
                usuario.contrasena,
                contraseña_plana, # <-- Contraseña en texto plano para MySQL
                usuario.tipo_usuario.value,
                "" # pa_mensaje (OUT)
            )
            
            result_args = cursor.callproc('sp_modificacion_usuarios', args)
            conexion.commit()

            return result_args[8]
            
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def baja_usuario(self, id_usuario: int) -> str:
        conexion = None
        cursor = None
        try:
            conexion = self._obtener_conexion_activa()
            cursor = conexion.cursor()
            
            args = (id_usuario, "")
            result_args = cursor.callproc('sp_baja_usuario', args)
            conexion.commit()
            
            return result_args[1]
            
        except Error as e:
            return f"Error de Base de Datos: {e}"
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()

    def login_usuario(self, nombre_usuario: str, contrasena_plana: str) -> dict:
        conexion = None
        cursor = None
        try:
            # 1. Para el login, SIEMPRE usamos la conexión base (root/genérica)
            # porque en este momento aún no sabemos si el usuario es válido
            conexion = get_connection() 
            cursor = conexion.cursor()
            
            # 2. Llamamos al SP modificado (que devuelve el hash, no compara contraseñas)
            args = (nombre_usuario, 0, "", "", "")
            result_args = cursor.callproc('sp_login_usuario', args)
            
            id_usuario = result_args[1]
            tipo = result_args[2]
            hash_bd = result_args[3]
            mensaje = result_args[4]
            
            # 3. Validaciones de la base de datos (usuario existe y está activo)
            if id_usuario is None or not hash_bd:
                return {"exito": False, "mensaje": mensaje}

            # 4. Verificación BCRYPT en Python
            password_bytes = contrasena_plana.encode('utf-8')
            hash_bytes = hash_bd.encode('utf-8')
            
            if bcrypt.checkpw(password_bytes, hash_bytes):
                # ==========================================
                # ¡AQUÍ OCURRE EL CAMBIO DE CONTEXTO!
                # ==========================================
                # Guardamos las credenciales planas en memoria.
                # (Tranquilo, se quedan en la RAM de Python, no se guardan en texto)
                self.usuario_db = nombre_usuario
                self.password_db = contrasena_plana

                # Opcional pero recomendado: Probar si MySQL realmente acepta a este usuario
                try:
                    prueba_conexion = self._obtener_conexion_activa()
                    prueba_conexion.close()
                except Exception as err:
                    # Limpiamos si MySQL rechaza el login a nivel servidor
                    self.usuario_db = None
                    self.password_db = None
                    return {"exito": False, "mensaje": f"Sincronización fallida con MySQL: {err}"}

                return {
                    "exito": True, 
                    "id_usuario": id_usuario, 
                    "tipo": tipo, 
                    "mensaje": "Login exitoso. Sesión iniciada correctamente."
                }
            else:
                return {"exito": False, "mensaje": "ERROR: Contraseña incorrecta."}
                
        except Exception as e:
            return {"exito": False, "mensaje": f"Error del sistema: {e}"}
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()
        
    def consultar_usuarios(self, id_usuario: int = None) -> list[Usuarios]:
        """
        Llama a sp_consultar_usuarios. 
        Si id_usuario es None, trae todos. Si no, trae el específico.
        """
        conexion = None
        cursor = None
        lista_usuarios = []
        try:
            conexion = self._obtener_conexion_activa()
            # Usamos dictionary=True para que sea más fácil mapear los nombres de columnas
            cursor = conexion.cursor(dictionary=True)
            
            # Pasamos el ID o None
            cursor.callproc('sp_consultar_usuarios', (id_usuario,))
            
            # Para obtener los resultados de un SELECT dentro de un SP usamos stored_results()
            for result in cursor.stored_results():
                for row in result.fetchall():
                    # Mapeamos cada fila a un objeto de la clase Usuarios
                    u = Usuarios(
                        id=row['id_usuario'],
                        nombre=row['nombre'],
                        primer_apellido=row['primer_apellido'],
                        segundo_apellido=row['segundo_apellido'],
                        nombre_usuario=row['nombre_usuario'],
                        contrasena="contrasena", # No recuperamos la contraseña por seguridad
                        tipo_usuario=TipoUsuario(row['tipo']),
                        registro=row['fecha_registro'],
                        actualizacion=row['fecha_actualizacion'],
                        estado=bool(row['estado'])
                    )
                    lista_usuarios.append(u)
            
            return lista_usuarios

        except Error as e:
            print(f"Error al consultar usuarios: {e}")
            return []
        finally:
            if cursor: cursor.close()
            if conexion and conexion.is_connected(): conexion.close()