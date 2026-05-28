from viewmodels.acciones_viewmodel import AccionesViewModel

class AccionesConsoleView:
    def __init__(self, viewmodel: AccionesViewModel):
        self.viewmodel = viewmodel

    def mostrar_menu(self):
        while True:
            print("\n" + "="*35)
            print("   GESTIÓN DE COMANDOS (MVVM)   ")
            print("="*35)
            print("1. Registrar nueva acción")
            print("2. Modificar acción existente")
            print("3. Dar de baja acción")
            print("4. Listar acciones")
            print("5. Salir")
            print("="*35)

            opcion = input("Selecciona una opción: ")

            if opcion == '1':
                self._menu_registrar()
            elif opcion == '2':
                self._menu_modificar()
            elif opcion == '3':
                self._menu_baja()
            elif opcion == '4':
                self._menu_listar()
            elif opcion == '5':
                print("Saliendo del sistema...")
                break
            else:
                print("Opción no válida. Intenta de nuevo.")

    def _capturar_datos(self) -> dict:
        """Captura los campos comunes para registrar/modificar una acción."""
        return {
            'descripcion': input("Descripción: "),
            'tipo': input("Tipo (Adivina el número / Acción de sistema operativo): "),
            'proceso': input("Proceso (N/A si es 'Adivina el número'): "),
            'ruta_proceso': input("Ruta del proceso (N/A si es 'Adivina el número'): "),
            'sistema_objetivo': input("Sistema Objetivo (Windows / Linux / Multiplataforma): "),
        }

    def _menu_registrar(self):
        print("\n--- REGISTRO DE ACCIÓN ---")
        datos = self._capturar_datos()
        self.viewmodel.registrar_nueva_accion(datos)
        self._mostrar_resultado()

    def _menu_modificar(self):
        print("\n--- MODIFICAR ACCIÓN ---")
        try:
            id_accion = int(input("ID de la acción a modificar: "))
            datos = self._capturar_datos()
            self.viewmodel.actualizar_accion(id_accion, datos)
            self._mostrar_resultado()
        except ValueError:
            print("Error: El ID debe ser un número entero.")

    def _menu_baja(self):
        print("\n--- DAR DE BAJA ACCIÓN ---")
        try:
            id_accion = int(input("ID de la acción a dar de baja: "))
            self.viewmodel.eliminar_accion(id_accion)
            self._mostrar_resultado()
        except ValueError:
            print("Error: El ID debe ser un número entero.")

    def _menu_listar(self):
        print("\n--- LISTADO DE ACCIONES ACTIVAS ---")
        self.viewmodel.consultar_acciones()  # None → trae todas

        if not self.viewmodel.acciones_listado:
            print("No hay acciones registradas o activas.")
            return

        print(f"{'ID':<5} | {'Tipo':<28} | {'Sistema':<16} | {'Descripción':<40}")
        print("-" * 100)
        for a in self.viewmodel.acciones_listado:
            desc = (a.descripcion[:37] + "...") if len(a.descripcion) > 40 else a.descripcion
            print(f"{a.id:<5} | {a.tipo.value:<28} | {a.sistema_objetivo.value:<16} | {desc:<40}")

    def _mostrar_resultado(self):
        # Muestra el estado que generó el ViewModel
        if self.viewmodel.es_exitoso:
            print(f"\n[ÉXITO] {self.viewmodel.mensaje_estado}")
        else:
            print(f"\n[ERROR] {self.viewmodel.mensaje_estado}")
