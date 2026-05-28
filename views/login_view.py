# views/login_view.py
# ===================================
# Vista gráfica de Login y Registro (Flet)
# Consume el UsuariosViewModel existente.
# ===================================

from datetime import datetime
from pathlib import Path

import flet as ft

# Ruta absoluta al ícono — `page.window.icon` lo lee el SO directamente, no
# pasa por el pipeline de assets de Flet, así que una ruta relativa falla
# si el cwd no es la raíz del proyecto.
_ICON_PATH = str(Path(__file__).resolve().parent.parent / "assets" / "Logotipo-ChatBot.ico")

from viewmodels.acciones_viewmodel import AccionesViewModel
from viewmodels.chat_viewmodel import ChatViewModel
from viewmodels.comandos_viewmodel import ComandosViewModel
from viewmodels.peticiones_viewmodel import PeticionesViewModel
from viewmodels.usuarios_viewmodel import UsuariosViewModel
from views.main_menu_view import MainMenuView


_DIAS_SEMANA = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
_MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


def _fecha_es() -> str:
    """Fecha actual en formato 'Jueves, 28 de Abril de 2026'."""
    now = datetime.now()
    return f"{_DIAS_SEMANA[now.weekday()]}, {now.day} de {_MESES[now.month - 1]} de {now.year}"

# Formato de texto. Flet aplica el regex al string COMPLETO del campo, no
# carácter por carácter — por eso necesitamos anclas (^...$) y un cuantificador
# (*) que admita cualquier longitud, incluido vacío (para que el backspace
# funcione). `unicode=True` es necesario para que las vocales acentuadas y la
# ñ sean reconocidas por el matcher de Dart/Flutter detrás de Flet.
# El guion va al final de la clase para que sea literal, no operador de rango.
ALFABETIC_NUMERIC_FILTER = ft.InputFilter(
    regex_string=r"^[A-Za-zÁÉÍÓÚáéíóúÑñ0-9]*$",
    unicode=True,
)
PASSWORD_FILTER = ft.InputFilter(
    regex_string=r"^[A-Za-zÁÉÍÓÚáéíóúÑñ0-9_*-]*$",
    unicode=True,
)


class LoginView:
    def __init__(
        self,
        viewmodel: UsuariosViewModel,
        acciones_viewmodel: AccionesViewModel,
        comandos_viewmodel: ComandosViewModel,
        chat_viewmodel: ChatViewModel,
        peticiones_viewmodel: PeticionesViewModel,
    ):
        self.viewmodel = viewmodel
        self.acciones_viewmodel = acciones_viewmodel
        self.comandos_viewmodel = comandos_viewmodel
        self.chat_viewmodel = chat_viewmodel
        self.peticiones_viewmodel = peticiones_viewmodel
        self.page: ft.Page | None = None

    def run(self) -> None:
        ft.app(target=self._main)

    def _main(self, page: ft.Page) -> None:
        self.page = page
        self._configure_page()
        self._show_login()

    def _configure_page(self) -> None:
        self.page.title = "ChatBotAI3000"
        self.page.window.icon = _ICON_PATH
        self.page.theme_mode = ft.ThemeMode.LIGHT
        self.page.bgcolor = ft.Colors.WHITE
        self.page.padding = 0
        self.page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        self.page.vertical_alignment = ft.MainAxisAlignment.CENTER
        self.page.update()

    _MAX_DIM = 10000  # Sentinela para "sin constraint" (Flet 0.85 ignora None).

    def _resize_window(self, width: int, height: int, locked: bool) -> None:
        """Resize del window robusto para Flet 0.85.

        Tres fases con flushes intermedios: cuando venimos de un window grande
        con resizable=False, un solo page.update() no purga las constraints y
        el OS ignora el nuevo width/height. Clamp con min/max fuerza el resize;
        luego liberamos max para que la siguiente vista pueda crecer.
        """
        # Fase 1: liberar constraints heredadas (maximizado, mins, maxes, locks).
        self.page.window.maximized = False
        self.page.window.full_screen = False
        self.page.window.min_width = 0
        self.page.window.min_height = 0
        self.page.window.max_width = self._MAX_DIM
        self.page.window.max_height = self._MAX_DIM
        self.page.window.resizable = True
        self.page.window.maximizable = True
        self.page.update()

        # Fase 2: clamp al tamaño objetivo para forzar al OS a respetarlo.
        self.page.window.width = width
        self.page.window.height = height
        self.page.window.min_width = width
        self.page.window.min_height = height
        self.page.window.max_width = width
        self.page.window.max_height = height
        self.page.update()

        # Fase 3: liberar el clamp y aplicar el lock final.
        # max queda alto para que la próxima vista pueda crecer; resizable=False
        # impide que el usuario lo cambie en la vista actual.
        self.page.window.max_width = self._MAX_DIM
        self.page.window.max_height = self._MAX_DIM
        if locked:
            self.page.window.resizable = False
            self.page.window.maximizable = False
        else:
            self.page.window.min_width = 0
            self.page.window.min_height = 0
        self.page.update()

    # ──────────────────────────── LOGIN ────────────────────────────
    def _show_login(self) -> None:
        self._resize_window(420, 560, locked=True)

        self.txt_login_usuario = self._field(hint="Ingrese su usuario...",
                                              input_filter=ALFABETIC_NUMERIC_FILTER)
        self.txt_login_password = self._field(hint="Ingrese su contraseña...",
                                               password=True, input_filter=PASSWORD_FILTER)

        card = ft.Container(
            content=ft.Column(
                controls=[
                    self._labeled("Nombre de Usuario", self.txt_login_usuario),
                    self._labeled("Contraseña", self.txt_login_password),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Registrarse", self._show_register),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Iniciar Sesión", self._on_login_click),
                                expand=True,
                            ),
                        ],
                        spacing=12,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            padding=24,
            border_radius=14,
            border=ft.Border(
                top=ft.BorderSide(1, ft.Colors.GREY_300),
                right=ft.BorderSide(1, ft.Colors.GREY_300),
                bottom=ft.BorderSide(1, ft.Colors.GREY_300),
                left=ft.BorderSide(1, ft.Colors.GREY_300),
            ),
            width=340,
            bgcolor=ft.Colors.WHITE,
        )

        self._render(card)

    # ─────────────────────────── REGISTRO ──────────────────────────
    def _show_register(self, _: ft.ControlEvent | None = None) -> None:
        self._resize_window(620, 540, locked=True)

        self.txt_reg_nombre = self._field(hint = "Ingrese su nombre...")
        self.txt_reg_paterno = self._field(hint = "Ingrese su apellido paterno...")
        self.txt_reg_materno = self._field(hint = "Ingrese su apellido materno...")
        self.txt_reg_usuario = self._field(hint = "Ingrese un nombre de usuario...")
        self.txt_reg_password = self._field(hint = "Ingrese una contraseña...", password=True)
        self.txt_reg_confirmar = self._field(hint = "Confirme su contraseña...", password=True)

        card = ft.Container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self.txt_reg_nombre), expand=True),
                            ft.Container(self._labeled("Apellido Paterno", self.txt_reg_paterno), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Apellido Materno", self.txt_reg_materno), expand=True),
                            ft.Container(self._labeled("Nombre de Usuario", self.txt_reg_usuario), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Contraseña", self.txt_reg_password), expand=True),
                            ft.Container(self._labeled("Confirmar Contraseña", self.txt_reg_confirmar), expand=True),
                        ],
                        spacing=18,
                    ),
                    # self._labeled("Contraseña", self.txt_reg_password, password=True),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar Registro", lambda _: self._show_login()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Registrar Usuario", self._on_register_click),
                                expand=True,
                            ),
                        ],
                        spacing=18,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            padding=28,
            border_radius=14,
            border=ft.Border(
                top=ft.BorderSide(1, ft.Colors.GREY_300),
                right=ft.BorderSide(1, ft.Colors.GREY_300),
                bottom=ft.BorderSide(1, ft.Colors.GREY_300),
                left=ft.BorderSide(1, ft.Colors.GREY_300),
            ),
            width=540,
            bgcolor=ft.Colors.WHITE,
        )

        self._render(card)

    

    # ─────────────────────────── HANDLERS ──────────────────────────
    def _on_login_click(self, _: ft.ControlEvent) -> None:
        usuario = self.txt_login_usuario.value or ""
        self.viewmodel.iniciar_sesion(
            usuario,
            self.txt_login_password.value or "",
        )
        if self.viewmodel.es_exitoso:
            # Propagar credenciales DB a los demás repositorios.
            usuario_db = self.viewmodel.repository.usuario_db
            password_db = self.viewmodel.repository.password_db
            self.acciones_viewmodel.repository.usuario_db = usuario_db
            self.acciones_viewmodel.repository.password_db = password_db
            self.comandos_viewmodel.repository.usuario_db = usuario_db
            self.comandos_viewmodel.repository.password_db = password_db
            # Peticiones también necesita credenciales para registrar/consultar.
            self.chat_viewmodel.peticiones_repository.usuario_db = usuario_db
            self.chat_viewmodel.peticiones_repository.password_db = password_db

            # Arrancar el motor (carga hechos Prolog del usuario + caché de acciones).
            id_usuario_actual = (self.viewmodel.usuario_actual or {}).get("id")
            if id_usuario_actual is not None:
                self.chat_viewmodel.iniciar_sesion(id_usuario_actual)

            self._toast(f"Bienvenido '{usuario}' — {_fecha_es()}", True)
            MainMenuView(
                self.page,
                self.viewmodel,
                self.acciones_viewmodel,
                self.comandos_viewmodel,
                self.chat_viewmodel,
                self.peticiones_viewmodel,
                on_logout=self.logout,
            ).render()
        else:
            self._toast(f"{self.viewmodel.mensaje_estado} — {_fecha_es()}", False)

    def logout(self) -> None:
        """Cierra la sesión actual y vuelve al formulario de login."""
        # Cancelar cualquier petición pendiente y limpiar caché del chat.
        self.chat_viewmodel.cerrar_sesion()

        self.viewmodel.usuario_actual = None
        self.viewmodel.repository.usuario_db = None
        self.viewmodel.repository.password_db = None
        # Limpiar credenciales propagadas a otros repositorios.
        self.acciones_viewmodel.repository.usuario_db = None
        self.acciones_viewmodel.repository.password_db = None
        self.comandos_viewmodel.repository.usuario_db = None
        self.comandos_viewmodel.repository.password_db = None
        self.chat_viewmodel.peticiones_repository.usuario_db = None
        self.chat_viewmodel.peticiones_repository.password_db = None

        self.page.overlay.clear()
        self._configure_page()
        self._show_login()

    def _on_register_click(self, _: ft.ControlEvent) -> None:
        if self.txt_reg_password.value != self.txt_reg_confirmar.value:
            self.txt_reg_confirmar.error_text = "Las contraseñas no coinciden."
            self.page.update()
            self._toast("Las contraseñas no coinciden", False)
            return

        # Limpiar error previo si lo hubiera
        self.txt_reg_confirmar.error_text = None
        datos = {
            "nombre": self.txt_reg_nombre.value or "",
            "primer_apellido": self.txt_reg_paterno.value or "",
            "segundo_apellido": self.txt_reg_materno.value or "",
            "nombre_usuario": self.txt_reg_usuario.value or "",
            "contrasena": self.txt_reg_password.value or "",
            "tipo": "Cliente",
            "mensaje": "",
        }
        self.viewmodel.registrar_nuevo_usuario(datos)
        self._toast(self.viewmodel.mensaje_estado, self.viewmodel.es_exitoso)
        if self.viewmodel.es_exitoso:
            self._show_login()

    # ─────────────────────────── HELPERS ───────────────────────────
    def _render(self, card: ft.Control) -> None:
        self.page.controls.clear()
        self.page.add(
            ft.Column(
                [card],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            )
        )
        self.page.update()

    def _field(self, hint: str = "", password: bool = False,
               input_filter: ft.InputFilter | None = None,
               max_length: int | None = None) -> ft.TextField:
        return ft.TextField(
            hint_text=hint,
            password=password,
            can_reveal_password=password,
            border_color=ft.Colors.GREY_400,
            focused_border_color=ft.Colors.GREY_900,
            border_radius=8,
            height=44,
            text_size=14,
            content_padding=ft.Padding(left=12, right=12, top=10, bottom=10),
            cursor_color=ft.Colors.GREY_900,
            input_filter=input_filter,
            max_length=max_length,
        )

    def _labeled(self, label: str, control: ft.Control) -> ft.Column:
        return ft.Column(
            [
                ft.Text(label, size=13, weight=ft.FontWeight.W_500, color=ft.Colors.GREY_900),
                control,
            ],
            spacing=6,
            tight=True,
        )

    def _dark_button(self, text: str, on_click) -> ft.ElevatedButton:
        return ft.ElevatedButton(
            content=ft.Text(text, color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_500),
            on_click=on_click,
            bgcolor=ft.Colors.GREY_900,
            color=ft.Colors.WHITE,
            height=44,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding(left=20, right=20, top=0, bottom=0),
            ),
            expand=True,
        )

    def _toast(self, message: str, success: bool) -> None:
        snack = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.WHITE),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        )
        self.page.overlay.append(snack)
        snack.open = True
        self.page.update()
