from viewmodels.usuarios_viewmodel import UsuariosViewModel

class UsuariosConsoleView:
    def __init__(self, viewmodel: UsuariosViewModel):
        self.viewmodel = viewmodel

    def mostrar_menu(self):
        while True:
            print("\n" + "="*35)
            print("   GESTIÓN DE USUARIOS (MVVM)   ")
            print("="*35)
            print("1. Registrar nuevo usuario")
            print("2. Iniciar Sesión (Login)")
            print("3. Modificar usuario existente")
            print("4. Dar de baja usuario")
            print("5. Listar usuarios")
            print("6. Salir")
            print("="*35)
            
            opcion = input("Selecciona una opción: ")

            if opcion == '1':
                self._menu_registrar()
            elif opcion == '2':
                self._menu_login()
            elif opcion == '3':
                self._menu_modificar()
            elif opcion == '4':
                self._menu_baja()
            elif opcion == '5':
                self._menu_listar()
            elif opcion == '6':
                print("Saliendo del sistema...")
                break
            else:
                print("Opción no válida. Intenta de nuevo.")

    def _menu_registrar(self):
        print("\n--- REGISTRO DE USUARIO ---")
        datos = {
            'nombre': input("Nombre: "),
            'primer_apellido': input("Primer Apellido: "),
            'segundo_apellido': input("Segundo Apellido: "),
            'nombre_usuario': input("Nombre de usuario (Login): "),
            'contrasena': input("Contraseña: "),
            'tipo': input("Tipo (Administrador / Cliente): ")
        }
        
        self.viewmodel.registrar_nuevo_usuario(datos)
        self._mostrar_resultado()

    def _menu_login(self):
        print("\n--- INICIO DE SESIÓN ---")
        usuario = input("Nombre de usuario: ")
        contrasena = input("Contraseña: ")
        
        self.viewmodel.iniciar_sesion(usuario, contrasena)
        self._mostrar_resultado()
        
        if self.viewmodel.es_exitoso:
            print(f"Bienvenido. Tu rol es: {self.viewmodel.usuario_actual['tipo']}")

    def _menu_modificar(self):
        print("\n--- MODIFICAR USUARIO ---")
        try:
            id_usuario = int(input("ID del usuario a modificar: "))
            datos = {
                'nombre': input("Nuevo Nombre: "),
                'primer_apellido': input("Nuevo Primer Apellido: "),
                'segundo_apellido': input("Nuevo Segundo Apellido: "),
                'nombre_usuario': input("Nuevo Nombre de usuario: "),
                'contrasena': input("Nueva Contraseña: "),
                'tipo': input("Nuevo Tipo (Administrador / Cliente): ")
            }
            self.viewmodel.actualizar_usuario(id_usuario, datos)
            self._mostrar_resultado()
        except ValueError:
            print("Error: El ID debe ser un número entero.")

    def _menu_baja(self):
        print("\n--- DAR DE BAJA ---")
        try:
            id_usuario = int(input("ID del usuario a dar de baja: "))
            self.viewmodel.eliminar_usuario(id_usuario)
            self._mostrar_resultado()
        except ValueError:
            print("Error: El ID debe ser un número entero.")

    def _menu_listar(self):
        print("\n--- LISTADO DE USUARIOS ACTIVOS ---")
        self.viewmodel.consultar_usuarios() # Cargamos todos (pasa None por defecto)
        
        if not self.viewmodel.usuarios_listado:
            print("No hay usuarios registrados o activos.")
        else:
            # Encabezados de tabla sencillos
            print(f"{'ID':<5} | {'Usuario':<15} | {'Nombre Completo':<30} | {'Tipo':<15}")
            print("-" * 70)
            for u in self.viewmodel.usuarios_listado:
                nombre_completo = f"{u.nombre} {u.primer_apellido}"
                print(f"{u.id:<5} | {u.nombre_usuario:<15} | {nombre_completo:<30} | {u.tipo_usuario.value:<15}")

    def _mostrar_resultado(self):
        # Muestra el estado que generó el ViewModel
        if self.viewmodel.es_exitoso:
            print(f"\n[ÉXITO] {self.viewmodel.mensaje_estado}")
        else:
            print(f"\n[ERROR] {self.viewmodel.mensaje_estado}")