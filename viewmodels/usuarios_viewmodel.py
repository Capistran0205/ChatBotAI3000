from models.usuarios import Usuarios, TipoUsuario, ClienteValidationError
from repositories.usuarios_repository import UsuariosRepository
import bcrypt  # Para manejo de contraseñas (si decides implementarlo)

class UsuariosViewModel:
    def __init__(self, repository: UsuariosRepository):
        self.repository = repository
        
        # Propiedades para que la Vista observe el estado
        self.mensaje_estado = ""
        self.usuario_actual = None # Para operaciones de edición o sesión activa
        self.es_exitoso = False
        self.usuarios_listado = []

    def registrar_nuevo_usuario(self, datos: dict):
        """
        Recibe un diccionario con los datos de la vista (inputs del formulario).
        """
        try:
            contrasena_plana = datos.get('contrasena')
            
            # 1. Generar el HASH de bcrypt
            sal = bcrypt.gensalt()
            password_hash = bcrypt.hashpw(contrasena_plana.encode('utf-8'), sal).decode('utf-8')
            
            # 2. Construir el objeto con el HASH
            nuevo_usuario = Usuarios(
                nombre=datos.get('nombre'),
                primer_apellido=datos.get('primer_apellido'),
                segundo_apellido=datos.get('segundo_apellido'),
                nombre_usuario=datos.get('nombre_usuario'),
                contrasena=password_hash, # <-- ¡Guardamos el HASH en el objeto!
                tipo_usuario=TipoUsuario(datos.get('tipo', 'Cliente'))
            )
            
            # 3. Enviar al repositorio (le pasamos el objeto y aparte la plana para MySQL)
            resultado = self.repository.registrar_usuario(nuevo_usuario, contrasena_plana)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()
            
        except Exception as e:
            self.mensaje_estado = f"Error al registrar el usuario: {str(e)}"
            self.es_exitoso = False

    def actualizar_usuario(self, id_usuario: int, datos: dict):
        """
        Maneja la lógica de modificación llamando a sp_modificacion_usuarios.
        """
        contrasena_plana = datos.get('contrasena')
        # 1. Generar el HASH de bcrypt
        sal = bcrypt.gensalt()
        password_hash = bcrypt.hashpw(contrasena_plana.encode('utf-8'), sal).decode('utf-8')
        try:
            # Creamos el objeto con el ID proporcionado
            usuario_editado = Usuarios(
                id=id_usuario,
                nombre=datos.get('nombre'),
                primer_apellido=datos.get('primer_apellido'),
                segundo_apellido=datos.get('segundo_apellido'),
                nombre_usuario=datos.get('nombre_usuario'),
                contrasena=password_hash,  # Guardamos el HASH en el objeto          
                tipo_usuario=TipoUsuario(datos.get('tipo'))
            )
            
            resultado = self.repository.modificar_usuario(usuario_editado, contrasena_plana)
            self.mensaje_estado = resultado
            self.es_exitoso = "ERROR" not in resultado.upper()

        except ClienteValidationError as ve:
            self.mensaje_estado = f"Validación: {str(ve)}"
            self.es_exitoso = False
        except Exception as e:
            self.mensaje_estado = f"Error al actualizar el usuario: {str(e)}"

    def eliminar_usuario(self, id_usuario: int):
        """
        Llama al borrado lógico mediante sp_baja_usuario.
        """
        resultado = self.repository.baja_usuario(id_usuario)
        self.mensaje_estado = resultado
        self.es_exitoso = "ERROR" not in resultado.upper()

    def iniciar_sesion(self, usuario: str, contrasena: str):
        """
        Valida las credenciales mediante sp_login_usuario.
        """
        if not usuario or not contrasena:
            self.mensaje_estado = "Por favor ingrese usuario y contraseña."
            self.es_exitoso = False
            return

        resultado_login = self.repository.login_usuario(usuario, contrasena)
        
        self.mensaje_estado = resultado_login['mensaje']
        self.es_exitoso = resultado_login['exito']
        
        if self.es_exitoso:
            # Guardamos también el nombre_usuario tecleado en login para
            # mostrarlo como dueño implícito en formularios (ej. Comandos).
            self.usuario_actual = {
                "id": resultado_login['id_usuario'],
                "tipo": resultado_login['tipo'],
                "nombre_usuario": usuario,
            }
    
        
    def consultar_usuarios(self, id_usuario: int = None):
        """
        Llama a sp_consultar_usuarios y actualiza el listado observable.
        """
        try:
            usuarios = self.repository.consultar_usuarios(id_usuario)
            self.usuarios_listado = usuarios
            if not usuarios:
                self.mensaje_estado = "No hay usuarios registrados o activos."
                self.es_exitoso = False
            else:
                self.mensaje_estado = f"Se encontraron {len(usuarios)} usuario(s)."
                self.es_exitoso = True
        except Exception as e:
            self.mensaje_estado = f"Error al consultar usuarios: {str(e)}"
            self.es_exitoso = False