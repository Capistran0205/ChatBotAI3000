# views/main_menu_view.py
# ===================================
# Menú principal del ChatBot — diseño base
# ===================================

import threading
from pathlib import Path
from typing import Callable

import flet as ft

# Ruta absoluta al ícono (el SO la lee directo, no pasa por assets de Flet).
_ICON_PATH = str(Path(__file__).resolve().parent.parent / "assets" / "Logotipo-ChatBot.ico")

from models.acciones import SistemaObjetivo, TipoAccion
from models.peticiones import EstadoPeticion
from models.usuarios import TipoUsuario
from viewmodels.acciones_viewmodel import AccionesViewModel
from viewmodels.chat_viewmodel import ChatViewModel
from viewmodels.comandos_viewmodel import ComandosViewModel
from services.voice_recognizer import VoiceRecognizer
from viewmodels.peticiones_viewmodel import PeticionesViewModel
from viewmodels.usuarios_viewmodel import UsuariosViewModel


# ───────────────────── Paleta de Colores ─────────────────────
SIDEBAR_BG = "#F4F4F5"
MAIN_BG = "#FAFAFA"
CARD_BORDER = "#3f3f3f"
CODE_BG = "#FFFBEB"
CODE_TEXT = "#D97706"
SUBTLE_TEXT = "#007fd7"

# ───────────────────── Filtro para Inputs de Texto ─────────────────────
# Flet aplica el regex al string COMPLETO del campo, no carácter por carácter
# — necesitamos anclas (^...$) y cuantificador (*) que acepte cualquier
# longitud, incluido vacío (para que el backspace funcione). `unicode=True`
# habilita el matcher Unicode para acentos y ñ. `A-Za-z` sin guion en medio
# para evitar un rango espurio.
NAMES_FILTER = ft.InputFilter(
    regex_string=r"^[A-Za-zÁÉÍÓÚáéíóúÑñ ]*$",
    unicode=True,
)
ALFABETIC_NUMERIC_FILTER = ft.InputFilter(
    regex_string=r"^[A-Za-zÁÉÍÓÚáéíóúÑñ0-9_ ]*$",
    unicode=True,
)


class MainMenuView:
    CHATS = [
        "Gestión de Acciones",
        "Gestión de Comandos",
        "Gestión de Usuarios",
        "Consulta de Peticiones",
        "Cierre de Sesión",
    ]
    GESTION_CHATS = {
        "Gestión de Acciones",
        "Gestión de Comandos",
        "Gestión de Usuarios",
    }

    def __init__(
        self,
        page: ft.Page,
        viewmodel: UsuariosViewModel,
        acciones_viewmodel: AccionesViewModel,
        comandos_viewmodel: ComandosViewModel,
        chat_viewmodel: ChatViewModel,
        peticiones_viewmodel: PeticionesViewModel,
        on_logout: Callable[[], None],
    ):
        self.page = page
        self.viewmodel = viewmodel
        self.acciones_vm = acciones_viewmodel
        self.comandos_vm = comandos_viewmodel
        self.chat_vm = chat_viewmodel
        self.peticiones_vm = peticiones_viewmodel
        self.on_logout = on_logout
        self.selected_chat = "Gestión de Usuarios"
        self._modal: ft.Container | None = None
        # Estado del modal de gestión
        self._gestion_titulo: str | None = None
        self._gestion_accion: str | None = None  # None | "registrar" | "modificar" | "baja"
        self._gestion_usuario_sel = None
        self._acn_sel = None  # Acción seleccionada (modificar/baja de acciones)
        self._cmd_sel = None  # Comando seleccionado (modificar/baja de comandos)

        # Estado de la pantalla "Consulta de Peticiones"
        #   _pet_filtro_estado: None=General, EstadoPeticion.* en otro caso.
        #   _pet_filtro_texto: aplica búsqueda contra texto_usuario/respuesta/usuario.
        self._pet_filtro_estado: EstadoPeticion | None = EstadoPeticion.EXITOSA
        self._pet_filtro_texto: str = ""
        self._pet_search_input: ft.TextField | None = None
        self._pet_grid_holder: ft.Container | None = None
        self._pet_modal: ft.Container | None = None

        # Estado del chat — persiste entre renders del menú.
        # Cada item: {"role": "user"|"bot", "text": str, "estado": EstadoPeticion|None}
        self._chat_messages: list[dict] = []
        self._chat_column: ft.Column | None = None
        self._chat_input: ft.TextField | None = None
        self._cancel_bar: ft.Container | None = None

        # Voz — servicio + estado de "escuchando" (para el ícono del mic).
        self._voice_recognizer = VoiceRecognizer()
        self._voice_listening = False
        self._mic_btn: ft.Container | None = None

        # Callbacks que el ChatViewModel invoca (algunos desde otro hilo).
        self.chat_vm.on_bot_response = self._on_bot_response
        self.chat_vm.on_pending_cleared = self._on_pending_cleared

        # Saludo personalizado de bienvenida.
        self._add_initial_greeting()

    # ───────────────────── ENTRADA ─────────────────────
    def render(self) -> None:
        self.page.title = "ChatBotAI 3000"
        self.page.window.icon = _ICON_PATH
        self.page.padding = 0
        self.page.bgcolor = MAIN_BG

        # Fase 1: liberar las constraints que dejó el login (max_width/height=420
        # mantendrían la ventana atascada). Flet 0.85 ignora None en max, así
        # que usamos un número alto como sentinela.
        self.page.window.full_screen = False
        self.page.window.min_width = 0
        self.page.window.min_height = 0
        self.page.window.max_width = 10000
        self.page.window.max_height = 10000
        self.page.update()

        # Fase 2: tamaño fijo = ventana maximizada al ancho/alto de la pantalla
        # del equipo. Bloqueamos resize y el botón de maximizar (ya lo está)
        # para que nada — ni el usuario ni los CRUDs — cambie el tamaño.
        self.page.window.maximized = True
        self.page.window.resizable = False
        self.page.window.maximizable = False
        self.page.update()

        # El área central depende del item de sidebar seleccionado.
        if self.selected_chat == "Consulta de Peticiones":
            central = self._peticiones_area()
        else:
            central = self._main_area()

        self.page.controls.clear()
        self.page.add(
            ft.Row(
                controls=[self._sidebar(), central],
                spacing=0,
                expand=True,
            )
        )
        self.page.update()

    # ───────────────────── SIDEBAR ─────────────────────
    def _sidebar(self) -> ft.Container:
        header = ft.Row(
            [
                ft.Text("Opciones del Sistema", size=17, weight=ft.FontWeight.W_700),
                ft.Container(
                    content=ft.Icon(ft.Icons.ADD, size=15, color=ft.Colors.GREY_900),
                    width=28,
                    height=28,
                    border_radius=14,
                    border=self._border_all(CARD_BORDER),
                    bgcolor=ft.Colors.WHITE,
                    alignment=ft.Alignment(0, 0),
                    on_click=lambda _: None,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        search = ft.TextField(
            hint_text="Buscar Petición...",
            hint_style=ft.TextStyle(color=ft.Colors.GREY_500, size=12),
            border_color=CARD_BORDER,
            focused_border_color=ft.Colors.GREY_400,
            border_radius=20,
            height=38,
            text_size=12,
            content_padding=ft.Padding(left=14, right=14, top=8, bottom=8),
            bgcolor=ft.Colors.WHITE,
            cursor_color=ft.Colors.GREY_900,
        )

        chats_label = ft.Text(
            "Chats",
            size=14,
            color=SUBTLE_TEXT,
            weight=ft.FontWeight.W_500,
        )

        chat_list = ft.Column(
            [self._sidebar_item(name) for name in self.CHATS],
            spacing=4,
            tight=True,
        )

        return ft.Container(
            content=ft.Column(
                [
                    header,
                    ft.Container(height=14),
                    search,
                    ft.Container(height=22),
                    chats_label,
                    ft.Container(height=6),
                    chat_list,
                ],
                spacing=0,
                tight=True,
            ),
            width=280,
            bgcolor=SIDEBAR_BG,
            padding=ft.Padding(left=18, right=18, top=22, bottom=18),
        )

    def _sidebar_item(self, name: str) -> ft.Container:
        is_selected = name == self.selected_chat
        return ft.Container(
            content=ft.Text(name, size=13, color=ft.Colors.GREY_900),
            bgcolor=ft.Colors.WHITE if is_selected else None,
            border_radius=20,
            padding=ft.Padding(left=14, right=14, top=10, bottom=10),
            on_click=lambda _, n=name: self._on_chat_click(n),
            shadow=(
                ft.BoxShadow(
                    blur_radius=6,
                    color=ft.Colors.with_opacity(0.08, ft.Colors.BLACK),
                    offset=ft.Offset(0, 1),
                )
                if is_selected
                else None
            ),
        )

    # ───────────────────── MAIN AREA (CHAT DINÁMICO) ─────────────────────
    def _main_area(self) -> ft.Container:
        # Columna de mensajes — referencia para actualizar desde callbacks.
        self._chat_column = ft.Column(
            controls=self._build_message_widgets(),
            spacing=12,
            scroll=ft.ScrollMode.AUTO,
            auto_scroll=True,
            expand=True,
        )

        chat_area = ft.Container(
            content=self._chat_column,
            expand=True,
        )

        # Input inferior
        self._chat_input = ft.TextField(
            hint_text="¿Deseas decirme un número para convertirlo en dígito o deseas abrir la calculadora....?",
            hint_style=ft.TextStyle(color=ft.Colors.GREY_500, size=13),
            border_color=ft.Colors.TRANSPARENT,
            focused_border_color=ft.Colors.TRANSPARENT,
            multiline=True,
            min_lines=1,
            max_lines=4,
            text_size=13,
            content_padding=ft.Padding(left=4, right=4, top=12, bottom=4),
            bgcolor=ft.Colors.TRANSPARENT,
            cursor_color=ft.Colors.GREY_900,
            shift_enter=True,  # Enter envía, Shift+Enter salto de línea.
            on_submit=self._on_send_click,
            expand=True,
        )

        self._mic_btn = ft.Container(
            content=ft.Icon(ft.Icons.MIC_NONE_OUTLINED, size=20, color=ft.Colors.GREY_700),
            width=32,
            height=32,
            alignment=ft.Alignment(0, 0),
            on_click=self._on_mic_click,
        )
        mic_btn = self._mic_btn

        send_btn = ft.Container(
            content=ft.Icon(ft.Icons.ARROW_UPWARD, size=16, color=ft.Colors.WHITE),
            width=32,
            height=32,
            border_radius=16,
            bgcolor=ft.Colors.GREY_900,
            alignment=ft.Alignment(0, 0),
            on_click=self._on_send_click,
        )

        input_card = ft.Container(
            content=ft.Column(
                [
                    self._chat_input,
                    ft.Row(
                        [mic_btn, send_btn],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=2,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            border_radius=22,
            padding=ft.Padding(left=14, right=10, top=4, bottom=8),
            border=self._border_all(CARD_BORDER),
        )

        # Barra de cancelación — visible solo si hay un pendiente activo.
        # Usamos un ProgressBar indeterminado (value=None) que Flet anima solo,
        # evitando el problema de batching que tenía el countdown numérico.
        self._cancel_bar = ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                "Procesando petición… puedes cancelar.",
                                size=12,
                                color=SUBTLE_TEXT,
                            ),
                            ft.TextButton(
                                content=ft.Text("Cancelar", size=12, color=ft.Colors.RED_700, weight=ft.FontWeight.W_600),
                                on_click=self._on_cancel_click,
                                style=ft.ButtonStyle(padding=ft.Padding(left=8, right=8, top=4, bottom=4)),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.ProgressBar(value=None, color=ft.Colors.AMBER_700, bgcolor=ft.Colors.AMBER_100),
                ],
                spacing=4,
                tight=True,
            ),
            visible=self.chat_vm.hay_pendiente(),
            padding=ft.Padding(left=14, right=8, top=6, bottom=8),
            border_radius=8,
            bgcolor=ft.Colors.AMBER_50,
            border=self._border_all(CARD_BORDER),
        )

        return ft.Container(
            content=ft.Column(
                [
                    chat_area,
                    ft.Container(height=8),
                    self._cancel_bar,
                    ft.Container(height=8),
                    input_card,
                ],
                spacing=0,
                expand=True,
            ),
            expand=True,
            bgcolor=MAIN_BG,
            padding=ft.Padding(left=44, right=44, top=30, bottom=24),
        )

    # ───────────────────── CHAT — HELPERS ─────────────────────
    def _add_initial_greeting(self) -> None:
        """Coloca el saludo personalizado como primer mensaje del bot."""
        if self._chat_messages:
            return
        nombre_completo = (self.viewmodel.usuario_actual or {}).get("nombre", "") or ""
        primer_nombre = nombre_completo.split()[0] if nombre_completo else "usuario"
        self._chat_messages.append({
            "role": "bot",
            "text": (
                f"¡Hola, {primer_nombre}! Soy ChatBotAI 3000. "
                "Puedes pedirme que abra alguna aplicación de tu lista de comandos "
                "o que convierta un número en español a dígito. "
                "Por ejemplo: «abre la calculadora» o «¿cuál es el doce?»."
            ),
            "estado": None,
        })

    def _build_message_widgets(self) -> list:
        return [
            (self._user_bubble(m["text"]) if m["role"] == "user"
             else self._bot_bubble(m["text"], m["estado"]))
            for m in self._chat_messages
        ]

    def _user_bubble(self, text: str) -> ft.Row:
        return ft.Row(
            [
                ft.Container(
                    content=ft.Text(text, size=13, selectable=True),
                    bgcolor=ft.Colors.WHITE,
                    padding=ft.Padding(left=16, right=16, top=10, bottom=10),
                    border_radius=10,
                    border=self._border_all(CARD_BORDER),
                ),
            ],
            alignment=ft.MainAxisAlignment.END,
        )

    def _bot_bubble(self, text: str, estado) -> ft.Column:
        # Color según estado de la petición.
        if estado == EstadoPeticion.FALLIDA:
            bg, color = "#FEF2F2", "#B91C1C"  # rojizo
        elif estado == EstadoPeticion.CANCELADA:
            bg, color = "#F4F4F5", "#71717A"  # gris
        else:
            bg, color = CODE_BG, CODE_TEXT     # ámbar (éxito / saludo)

        bot_header = ft.Row(
            [
                ft.Icon(ft.Icons.SMART_TOY_OUTLINED, size=18, color=ft.Colors.GREY_900),
                ft.Text("ChatBotAI 3000", size=13, weight=ft.FontWeight.W_500),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        bubble = ft.Container(
            content=ft.Text(text, size=13, color=color, selectable=True),
            bgcolor=bg,
            padding=ft.Padding(left=14, right=14, top=12, bottom=12),
            border_radius=10,
            border=self._border_all(CARD_BORDER),
        )

        return ft.Column(
            [bot_header, ft.Container(height=6), bubble],
            spacing=0,
            tight=True,
        )

    # ───────────────────── CHAT — HANDLERS ─────────────────────
    def _on_send_click(self, _: ft.ControlEvent) -> None:
        if self._chat_input is None:
            return
        texto = (self._chat_input.value or "").strip()
        if not texto:
            return
        if self.chat_vm.hay_pendiente():
            return  # Ya hay una petición en curso, ignorar.

        # Mutaciones desde el hilo de UI — actualizamos cada control individualmente
        # para que el push sea inmediato (el countdown que viene a continuación se
        # dispara desde un hilo background y no debe verse "esperado" por el envío).
        self._chat_messages.append({"role": "user", "text": texto, "estado": None})
        user_widget = self._user_bubble(texto)
        if self._chat_input is not None:
            self._chat_input.value = ""
            try:
                self._chat_input.update()
            except Exception as e:
                print(f"[MainMenuView] chat_input.update falló: {e}")
        if self._chat_column is not None:
            self._chat_column.controls.append(user_widget)
            try:
                self._chat_column.update()
            except Exception as e:
                print(f"[MainMenuView] chat_column.update falló: {e}")
        if self._cancel_bar is not None:
            self._cancel_bar.visible = True
            try:
                self._cancel_bar.update()
            except Exception as e:
                print(f"[MainMenuView] cancel_bar.update falló: {e}")

        # Disparar la petición (que internamente fira el primer tick).
        self.chat_vm.enviar_mensaje(texto)

    def _on_cancel_click(self, _: ft.ControlEvent) -> None:
        self.chat_vm.cancelar_pendiente()

    # ───────────────────── CHAT — VOZ ─────────────────────
    def _on_mic_click(self, _: ft.ControlEvent) -> None:
        """Botón del micrófono — inicia captura en un hilo aparte.

        El `escuchar()` es bloqueante (audio + transcripción), así que va
        en background. Se ignora el click si ya estamos escuchando o si
        hay una petición en la ventana de cancelación.
        """
        if self._voice_listening:
            return
        if self.chat_vm.hay_pendiente():
            return
        self._set_mic_listening(True)
        threading.Thread(target=self._voice_capture, daemon=True).start()

    def _voice_capture(self) -> None:
        """Worker en background — captura, transcribe, y al volver al loop
        principal de Flet inyecta el texto al input y dispara el envío
        (que usa la misma ventana de 5s del flujo de texto)."""
        exito, texto = self._voice_recognizer.escuchar()
        try:
            self.page.run_task(self._async_voice_result, exito, texto)
        except Exception as e:
            print(f"[MainMenuView] run_task voice falló: {e}")

    async def _async_voice_result(self, exito: bool, texto: str) -> None:
        self._set_mic_listening(False)
        if not exito:
            # Mensaje del sistema dentro del chat (estado FALLIDA = rojito).
            self._append_message({
                "role": "bot",
                "text": texto,
                "estado": EstadoPeticion.FALLIDA,
            })
            return
        # Pintamos el texto en el input para que el usuario lo vea, y
        # disparamos el mismo flujo del botón Enviar — así pasa por la
        # ventana de 5s y puede cancelar si el reconocedor entendió mal.
        if self._chat_input is not None:
            self._chat_input.value = texto
            try:
                self._chat_input.update()
            except Exception as e:
                print(f"[MainMenuView] chat_input.update voz falló: {e}")
        self._on_send_click(None)

    def _set_mic_listening(self, listening: bool) -> None:
        """Cambia el ícono/color del botón mic según estado."""
        self._voice_listening = listening
        btn = self._mic_btn
        if btn is None:
            return
        if listening:
            btn.content = ft.Icon(ft.Icons.MIC, size=20, color=ft.Colors.RED_600)
        else:
            btn.content = ft.Icon(ft.Icons.MIC_NONE_OUTLINED, size=20, color=ft.Colors.GREY_700)
        try:
            btn.update()
        except Exception as e:
            print(f"[MainMenuView] mic_btn.update falló: {e}")

    def _on_bot_response(self, mensaje: str, estado: EstadoPeticion) -> None:
        """Callback invocado desde el hilo del Timer del ChatViewModel.

        Comandos que no abren ventanas externas (p.ej. Adivina Número) no
        generan eventos de focus que despierten al renderer, así que un
        `page.update()` desde este hilo a veces queda en cola. Despachamos
        el trabajo al loop principal con `page.run_task` para que se aplique
        en el siguiente tick del event loop de Flet.
        """
        try:
            self.page.run_task(self._async_bot_response, mensaje, estado)
        except Exception as e:
            print(f"[MainMenuView] run_task bot_response falló: {e}")
            self._append_message({"role": "bot", "text": mensaje, "estado": estado})

    async def _async_bot_response(self, mensaje: str, estado: EstadoPeticion) -> None:
        self._append_message({"role": "bot", "text": mensaje, "estado": estado})

    def _on_pending_cleared(self) -> None:
        """Callback que oculta la barra de cancelación al terminar el pendiente."""
        try:
            self.page.run_task(self._async_pending_cleared)
        except Exception as e:
            print(f"[MainMenuView] run_task pending_cleared falló: {e}")
            self._do_pending_cleared()

    async def _async_pending_cleared(self) -> None:
        self._do_pending_cleared()

    def _do_pending_cleared(self) -> None:
        cb = self._cancel_bar
        if cb is None:
            return
        cb.visible = False
        try:
            cb.update()
        except Exception as e:
            print(f"[MainMenuView] cancel_bar.update falló: {e}")
        self._safe_page_update()

    # ───────────────────── CHAT — REFRESH HELPERS ─────────────────────
    def _append_message(self, m: dict) -> None:
        """Agrega un mensaje al historial y a la columna del chat."""
        self._chat_messages.append(m)
        col = self._chat_column
        if col is None:
            return
        widget = (self._user_bubble(m["text"]) if m["role"] == "user"
                  else self._bot_bubble(m["text"], m["estado"]))
        col.controls.append(widget)
        try:
            col.update()
        except Exception as e:
            print(f"[MainMenuView] chat_column.update falló: {e}")
        # Si el mensaje viene del bot (hilo del Timer), forzamos un page.update
        # global para asegurar que la burbuja aparezca sin esperar a otro evento.
        if m.get("role") == "bot":
            self._safe_page_update()

    def _on_loop(self, fn) -> None:
        """Aplica `fn()` (mutación de controles) y luego `page.update()`.

        En Flet 0.21+ `page.update()` es thread-safe — internamente serializa
        las mutaciones contra el loop. No necesitamos coroutines. Si la vista
        ya se desmontó (logout), `self.page` puede no tener controles
        actualizables: capturamos cualquier excepción para no propagar.
        """
        try:
            fn()
        except Exception as e:
            print(f"[MainMenuView] _on_loop fn falló: {e}")
            return
        self._safe_page_update()

    def _safe_page_update(self) -> None:
        try:
            self.page.update()
        except Exception as e:
            print(f"[MainMenuView] page.update() falló: {e}")

    # ════════════════════════════════════════════════════════════
    #                CONSULTA DE PETICIONES
    # ════════════════════════════════════════════════════════════
    # Tabs visibles: "Correctas" (Exitosa), "Fallidas", "Canceladas", "General".
    # Etiqueta interna → estado del modelo.
    _PET_TABS: list[tuple[str, EstadoPeticion | None]] = [
        ("Correctas",  EstadoPeticion.EXITOSA),
        ("Fallidas",   EstadoPeticion.FALLIDA),
        ("Canceladas", EstadoPeticion.CANCELADA),
        ("General",    None),
    ]

    # Etiquetas legibles para mostrar el estado en card y modal.
    _ESTADO_LABEL = {
        EstadoPeticion.EXITOSA:   "Completada",
        EstadoPeticion.FALLIDA:   "Fallida",
        EstadoPeticion.CANCELADA: "Cancelada",
    }

    def _peticiones_area(self) -> ft.Container:
        """Construye la pantalla 'Peticiones al ChatBot'.

        El layout sigue el mockup:
          • Título
          • Barra de búsqueda
          • Tabs de filtro (Correctas / Fallidas / Canceladas / General)
          • Grid de tarjetas (3 por fila, responsive via ResponsiveRow)
        """
        # Disparar la primera carga con el filtro inicial.
        self._cargar_peticiones()

        titulo = ft.Text(
            "Peticiones al ChatBot",
            size=17,
            weight=ft.FontWeight.W_700,
            color=ft.Colors.GREY_900,
        )

        self._pet_search_input = ft.TextField(
            hint_text="Buscar Petición...",
            hint_style=ft.TextStyle(color=ft.Colors.GREY_500, size=12),
            value=self._pet_filtro_texto,
            border_color=CARD_BORDER,
            focused_border_color=ft.Colors.GREY_400,
            border_radius=20,
            height=38,
            text_size=12,
            content_padding=ft.Padding(left=14, right=14, top=8, bottom=8),
            bgcolor=ft.Colors.WHITE,
            cursor_color=ft.Colors.GREY_900,
            on_change=self._on_pet_search_change,
        )

        tabs_row = ft.Row(
            controls=[self._pet_tab(label, estado) for label, estado in self._PET_TABS],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        # Holder con la grid — lo guardamos para repintar al cambiar filtros.
        self._pet_grid_holder = ft.Container(
            content=self._build_peticiones_grid(),
            bgcolor="#F3F4F6",
            border_radius=10,
            padding=ft.Padding(left=20, right=20, top=20, bottom=20),
            expand=True,
        )

        contenido = ft.Container(
            content=ft.Column(
                [
                    titulo,
                    ft.Container(height=12),
                    self._pet_search_input,
                    ft.Container(height=12),
                    tabs_row,
                    ft.Container(height=12),
                    self._pet_grid_holder,
                ],
                spacing=0,
                expand=True,
            ),
            bgcolor=ft.Colors.WHITE,
            border_radius=12,
            border=self._border_all(CARD_BORDER),
            padding=ft.Padding(left=22, right=22, top=20, bottom=22),
            expand=True,
        )

        return ft.Container(
            content=contenido,
            expand=True,
            bgcolor=MAIN_BG,
            padding=ft.Padding(left=44, right=44, top=30, bottom=24),
        )

    def _pet_tab(self, label: str, estado: EstadoPeticion | None) -> ft.Container:
        """Botón-tab; el activo (estado actual) se pinta oscuro."""
        is_active = estado == self._pet_filtro_estado
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(
                        ft.Icons.CHECK if is_active else None,
                        size=14,
                        color=ft.Colors.WHITE if is_active else ft.Colors.TRANSPARENT,
                    ),
                    ft.Text(
                        label,
                        size=12,
                        weight=ft.FontWeight.W_500,
                        color=ft.Colors.WHITE if is_active else ft.Colors.GREY_900,
                    ),
                ],
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
            bgcolor=ft.Colors.GREY_900 if is_active else ft.Colors.WHITE,
            border=self._border_all(CARD_BORDER) if not is_active else None,
            border_radius=20,
            padding=ft.Padding(left=12, right=14, top=6, bottom=6),
            on_click=lambda _, e=estado: self._on_pet_tab_click(e),
        )

    def _build_peticiones_grid(self) -> ft.Control:
        peticiones = self.peticiones_vm.peticiones_listado or []

        if not peticiones:
            return ft.Container(
                content=ft.Text(
                    "No hay peticiones que mostrar con este filtro.",
                    size=13,
                    color=SUBTLE_TEXT,
                ),
                alignment=ft.Alignment(0, 0),
                expand=True,
            )

        # ResponsiveRow para que la grid se acomode (3 por fila en pantallas grandes).
        items: list[ft.Control] = []
        for p in peticiones:
            items.append(
                ft.Container(
                    content=self._peticion_card(p),
                    col={"xs": 12, "sm": 6, "md": 4},
                )
            )
        return ft.Column(
            controls=[
                ft.ResponsiveRow(
                    controls=items,
                    columns=12,
                    spacing=16,
                    run_spacing=16,
                ),
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=0,
            expand=True,
        )

    def _peticion_card(self, p) -> ft.Container:
        estado_label = self._ESTADO_LABEL.get(p.estado, p.estado.value)
        texto = p.texto_usuario or ""
        if len(texto) > 80:
            texto = texto[:77] + "..."
        respuesta = p.respuesta_bot or ""
        if len(respuesta) > 80:
            respuesta = respuesta[:77] + "..."

        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        texto,
                        size=13,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(height=6),
                    ft.Text(respuesta, size=12, color=SUBTLE_TEXT),
                    ft.Container(height=4),
                    ft.Text(f"Estado: {estado_label}", size=11, color=SUBTLE_TEXT),
                ],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            border_radius=10,
            border=self._border_all(CARD_BORDER),
            padding=ft.Padding(left=16, right=16, top=14, bottom=14),
            on_click=lambda _, pet=p: self._open_peticion_detail(pet),
        )

    # ───────────────────── PETICIONES — HANDLERS ─────────────────────
    def _cargar_peticiones(self) -> None:
        """Pide al VM las peticiones según rol y filtros actuales."""
        actual = self.viewmodel.usuario_actual or {}
        tipo = actual.get("tipo")
        # Admin (str o Enum) ve todo; cualquier otro solo lo suyo.
        es_admin = (
            tipo == TipoUsuario.ADMINISTRADOR
            or (isinstance(tipo, str) and tipo == TipoUsuario.ADMINISTRADOR.value)
        )
        id_usuario = None if es_admin else actual.get("id")

        self.peticiones_vm.consultar(
            id_usuario=id_usuario,
            estado=self._pet_filtro_estado,
            texto_filtro=self._pet_filtro_texto,
        )

    def _refresh_peticiones_grid(self) -> None:
        """Repinta sólo la grid (sin reconstruir todo el área)."""
        self._cargar_peticiones()
        if self._pet_grid_holder is None:
            return
        self._pet_grid_holder.content = self._build_peticiones_grid()
        try:
            self._pet_grid_holder.update()
        except Exception as e:
            print(f"[MainMenuView] grid.update falló: {e}")

    def _on_pet_tab_click(self, estado: EstadoPeticion | None) -> None:
        if self._pet_filtro_estado == estado:
            return
        self._pet_filtro_estado = estado
        # Las tabs cambian de color, así que repintamos todo el área.
        self.render()

    def _on_pet_search_change(self, _: ft.ControlEvent) -> None:
        if self._pet_search_input is None:
            return
        self._pet_filtro_texto = self._pet_search_input.value or ""
        self._refresh_peticiones_grid()

    # ───────────────────── PETICIONES — MODAL DE DETALLES ─────────────────────
    def _open_peticion_detail(self, p) -> None:
        # Si el VM tiene un objeto más fresco (vino directo del SP por id), úsalo.
        fresco = self.peticiones_vm.obtener_por_id(p.id) if p.id is not None else None
        det = fresco or p

        estado_label = self._ESTADO_LABEL.get(det.estado, det.estado.value)
        fecha_str = self._fmt_fecha_es(det.fecha_peticion) if det.fecha_peticion else ""

        def linea(label: str, value: str) -> ft.Row:
            return ft.Row(
                [
                    ft.Text(
                        f"{label}: ",
                        size=12,
                        weight=ft.FontWeight.W_600,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(
                        content=ft.Text(value, size=12, color=ft.Colors.GREY_900, selectable=True),
                        expand=True,
                    ),
                ],
                vertical_alignment=ft.CrossAxisAlignment.START,
                spacing=0,
            )

        header = ft.Row(
            [
                ft.Text(
                    "Detalles de la Petición",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=ft.Colors.GREY_900,
                ),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    icon_size=18,
                    on_click=lambda _: self._close_peticion_detail(),
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        cuerpo = ft.Column(
            [
                linea("Usuario", det.usuario_display or ""),
                linea("Texto del usuario", det.texto_usuario or ""),
                linea("Estado de la petición", estado_label),
                linea("Respuesta del ChatBot", det.respuesta_bot or ""),
                linea("Fecha de realización", fecha_str),
            ],
            spacing=10,
            tight=True,
        )

        okey = ft.Row(
            [
                ft.ElevatedButton(
                    content=ft.Text("Okey", color=ft.Colors.WHITE, size=12, weight=ft.FontWeight.W_500),
                    bgcolor=ft.Colors.GREY_900,
                    color=ft.Colors.WHITE,
                    on_click=lambda _: self._close_peticion_detail(),
                    style=ft.ButtonStyle(
                        shape=ft.RoundedRectangleBorder(radius=8),
                        padding=ft.Padding(left=18, right=18, top=8, bottom=8),
                    ),
                ),
            ],
            alignment=ft.MainAxisAlignment.END,
        )

        card = ft.Container(
            content=ft.Column(
                [header, ft.Container(height=8), cuerpo, ft.Container(height=14), okey],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            border_radius=12,
            border=self._border_all(CARD_BORDER),
            padding=ft.Padding(left=22, right=22, top=18, bottom=18),
            width=460,
        )

        self._pet_modal = ft.Container(
            content=ft.Row(
                [card],
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            ),
            bgcolor=ft.Colors.with_opacity(0.4, ft.Colors.BLACK),
            alignment=ft.Alignment(0, 0),
            expand=True,
        )
        self.page.overlay.append(self._pet_modal)
        self.page.update()

    def _close_peticion_detail(self) -> None:
        if self._pet_modal is not None and self._pet_modal in self.page.overlay:
            self.page.overlay.remove(self._pet_modal)
        self._pet_modal = None
        self.page.update()

    @staticmethod
    def _fmt_fecha_es(dt) -> str:
        """Devuelve 'Jueves, 28 de Abril de 2026' (mismo formato que el login)."""
        dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
        meses = [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
        ]
        try:
            return f"{dias[dt.weekday()]}, {dt.day} de {meses[dt.month - 1]} de {dt.year}"
        except Exception:
            return str(dt)

    # ───────────────────── HELPERS ─────────────────────
    def _border_all(self, color: str, width: int = 1) -> ft.Border:
        return ft.Border(
            top=ft.BorderSide(width, color),
            right=ft.BorderSide(width, color),
            bottom=ft.BorderSide(width, color),
            left=ft.BorderSide(width, color),
        )

    # ───────────────────── HANDLERS (placeholders) ─────────────────────
    def _on_chat_click(self, name: str) -> None:
        if name == "Cierre de Sesión":
            self.on_logout()
            return
        self._close_modal()
        self.selected_chat = name
        self.render()
        if name in self.GESTION_CHATS:
            self._open_gestion_modal(name)

    # ───────────────────── MODAL DE GESTIÓN ─────────────────────
    def _open_gestion_modal(self, titulo: str) -> None:
        """Punto de entrada: abre el modal de gestión en estado inicial (solo barra)."""
        self._gestion_titulo = titulo
        self._gestion_accion = None
        self._gestion_usuario_sel = None
        self._acn_sel = None
        self._cmd_sel = None
        self._render_gestion_modal()

    def _entity(self) -> str:
        """Deriva la entidad del título del modal."""
        if self._gestion_titulo == "Gestión de Acciones":
            return "acciones"
        if self._gestion_titulo == "Gestión de Comandos":
            return "comandos"
        return "usuarios"

    def _render_gestion_modal(self) -> None:
        """Reconstruye el modal en base al estado (acción + selección)."""
        # Quitar el modal anterior del overlay sin limpiar estado.
        if self._modal is not None and self._modal in self.page.overlay:
            self.page.overlay.remove(self._modal)

        panels: list = [self._gestion_bar()]
        entity = self._entity()

        if self._gestion_accion == "registrar":
            if entity == "acciones":
                panels.append(self._acn_registrar_panel())
            elif entity == "comandos":
                panels.append(self._cmd_registrar_panel())
            else:
                panels.append(self._gestion_registrar_panel())
        elif self._gestion_accion == "modificar":
            if entity == "acciones":
                panels.append(self._acn_modificar_panel())
            elif entity == "comandos":
                panels.append(self._cmd_modificar_panel())
            else:
                panels.append(self._gestion_modificar_panel())
        elif self._gestion_accion == "baja":
            if entity == "acciones":
                panels.append(self._acn_baja_panel())
            elif entity == "comandos":
                panels.append(self._cmd_baja_panel())
            else:
                panels.append(self._gestion_baja_panel())

        # Contenedor con scroll por si la altura excede la ventana.
        stack = ft.Container(
            content=ft.Column(
                panels,
                spacing=18,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
                tight=True,
            ),
            height=700,
            width=600,
        )

        self._modal = ft.Container(
            content=ft.Row(
                [stack],
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            ),
            bgcolor=ft.Colors.with_opacity(0.4, ft.Colors.BLACK),
            alignment=ft.Alignment(0, 0),
            expand=True,
            on_click=lambda _: None,  # Backdrop no cierra al click-out.
        )

        self.page.overlay.append(self._modal)
        self.page.update()

    def _close_modal(self) -> None:
        """Cierra el modal por completo y limpia el estado de gestión."""
        if self._modal is not None and self._modal in self.page.overlay:
            self.page.overlay.remove(self._modal)
        self._modal = None
        self._gestion_titulo = None
        self._gestion_accion = None
        self._gestion_usuario_sel = None
        self._acn_sel = None
        self._cmd_sel = None
        self.page.update()

    def _cancel_action(self) -> None:
        """Cierra el panel de acción y vuelve a mostrar solo la barra."""
        self._gestion_accion = None
        self._gestion_usuario_sel = None
        self._acn_sel = None
        self._cmd_sel = None
        self._render_gestion_modal()

    def _on_gestion_action(self, accion: str) -> None:
        """Selecciona la acción del CRUD y recarga las listas necesarias."""
        self._gestion_accion = accion
        self._gestion_usuario_sel = None
        self._acn_sel = None
        self._cmd_sel = None
        entity = self._entity()

        if entity == "comandos":
            # Comandos necesita acciones para el dropdown FK; el usuario
            # siempre es el de la sesión activa, no requiere catálogo.
            self.acciones_vm.consultar_acciones()
            if accion in ("modificar", "baja"):
                self.comandos_vm.consultar_comandos()
        elif entity == "acciones":
            if accion in ("modificar", "baja"):
                self.acciones_vm.consultar_acciones()
        else:
            if accion in ("modificar", "baja"):
                self.viewmodel.consultar_usuarios()

        self._render_gestion_modal()

    def _on_select_usuario(self, usuario) -> None:
        """Selecciona un usuario de la lista (Modificar / Dar de Baja)."""
        self._gestion_usuario_sel = usuario
        self._render_gestion_modal()

    def _on_select_accion(self, accion) -> None:
        """Selecciona una acción de la lista (Modificar / Dar de Baja)."""
        self._acn_sel = accion
        self._render_gestion_modal()

    def _on_select_comando(self, comando) -> None:
        """Selecciona un comando de la lista (Modificar / Dar de Baja)."""
        self._cmd_sel = comando
        self._render_gestion_modal()

    # ───────────────────── BARRA SUPERIOR ─────────────────────
    def _gestion_bar(self) -> ft.Container:
        cerrar = ft.TextButton(
            content=ft.Text("Cerrar", size=13, color=ft.Colors.GREY_900),
            on_click=lambda _: self._close_modal(),
            style=ft.ButtonStyle(
                padding=ft.Padding(left=8, right=8, top=4, bottom=4),
            ),
        )

        def action_btn(label: str, accion: str) -> ft.ElevatedButton:
            return ft.ElevatedButton(
                content=ft.Text(label, color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_500),
                bgcolor=ft.Colors.GREY_900,
                color=ft.Colors.WHITE,
                on_click=lambda _, a=accion: self._on_gestion_action(a),
                style=ft.ButtonStyle(
                    shape=ft.RoundedRectangleBorder(radius=8),
                    padding=ft.Padding(left=14, right=14, top=10, bottom=10),
                ),
            )

        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        self._gestion_titulo or "",
                        size=15,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(height=12),
                    ft.Row(
                        [
                            cerrar,
                            action_btn("Registrar Nuevo", "registrar"),
                            action_btn("Modificar", "modificar"),
                            action_btn("Dar de Baja", "baja"),
                        ],
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                spacing=0,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=18, bottom=18),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    # ───────────────────── PANEL: REGISTRAR ─────────────────────
    def _gestion_registrar_panel(self) -> ft.Container:
        self._reg_nombre = self._field(hint="Ingrese el nombre...",
                                       input_filter=NAMES_FILTER)
        self._reg_paterno = self._field(hint="Ingrese el primer apellido...",
                                        input_filter=NAMES_FILTER)
        self._reg_materno = self._field(hint="Ingrese el segundo apellido...",
                                        input_filter=NAMES_FILTER)
        self._reg_usuario = self._field(hint="Ingrese el nombre de usuario...",
                                        input_filter=ALFABETIC_NUMERIC_FILTER)
        self._reg_password = self._field(hint="Ingrese la contraseña...",
                                         password=True)
        self._reg_confirmar = self._field(hint="Confirme la contraseña...",
                                          password=True)


        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._reg_nombre), expand=True),
                            ft.Container(self._labeled("Apellido Paterno", self._reg_paterno), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Apellido Materno", self._reg_materno), expand=True),
                            ft.Container(self._labeled("Nombre de Usuario", self._reg_usuario), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Contraseña", self._reg_password), expand=True),
                            ft.Container(self._labeled("Confirmar Contraseña", self._reg_confirmar), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar Registro", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Registrar Usuario", self._on_registrar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_registrar_submit(self, _: ft.ControlEvent) -> None:
        if self._reg_password.value != self._reg_confirmar.value:
            self._reg_confirmar.error_text = "Las contraseñas no coinciden."
            self.page.update()
            self._toast("Las contraseñas no coinciden", False)
            return
        self._reg_confirmar.error_text = None

        datos = {
            "nombre": self._reg_nombre.value or "",
            "primer_apellido": self._reg_paterno.value or "",
            "segundo_apellido": self._reg_materno.value or "",
            "nombre_usuario": self._reg_usuario.value or "",
            "contrasena": self._reg_password.value or "",
            "tipo": "Cliente",
        }
        self.viewmodel.registrar_nuevo_usuario(datos)
        self._toast(self.viewmodel.mensaje_estado, self.viewmodel.es_exitoso)
        if self.viewmodel.es_exitoso:
            self._cancel_action()

    # ───────────────────── PANEL: MODIFICAR ─────────────────────
    def _gestion_modificar_panel(self) -> ft.Container:
        u = self._gestion_usuario_sel
        self._mod_nombre = self._field(value=u.nombre if u else "",
                                       input_filter=NAMES_FILTER)
        self._mod_paterno = self._field(value=u.primer_apellido if u else "",
                                        input_filter=NAMES_FILTER)
        self._mod_materno = self._field(value=u.segundo_apellido if u else "",
                                        input_filter=NAMES_FILTER)
        self._mod_usuario = self._field(value=u.nombre_usuario if u else "",
                                        input_filter=ALFABETIC_NUMERIC_FILTER)
        self._mod_password = self._field(hint="Nueva contraseña",
                                         password=True)
        fecha_str = u.registro.strftime("%d/%m/%Y") if u and u.registro else ""
        self._mod_fecha = self._field(value=fecha_str, read_only=True)

        return ft.Container(
            content=ft.Column(
                [
                    self._user_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._mod_nombre), expand=True),
                            ft.Container(self._labeled("Apellido Paterno", self._mod_paterno), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Apellido Materno", self._mod_materno), expand=True),
                            ft.Container(self._labeled("Nombre de Usuario", self._mod_usuario), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Contraseña", self._mod_password), expand=True),
                            ft.Container(self._labeled("Fecha Registro", self._mod_fecha), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Actualizar Usuario", self._on_modificar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_modificar_submit(self, _: ft.ControlEvent) -> None:
        if not self._gestion_usuario_sel:
            self._toast("Selecciona un usuario de la lista para modificar.", False)
            return
        datos = {
            "nombre": self._mod_nombre.value or "",
            "primer_apellido": self._mod_paterno.value or "",
            "segundo_apellido": self._mod_materno.value or "",
            "nombre_usuario": self._mod_usuario.value or "",
            "contrasena": self._mod_password.value or "",
            "tipo": self._gestion_usuario_sel.tipo_usuario.value,
        }
        self.viewmodel.actualizar_usuario(self._gestion_usuario_sel.id, datos)
        self._toast(self.viewmodel.mensaje_estado, self.viewmodel.es_exitoso)
        if self.viewmodel.es_exitoso:
            self._cancel_action()

    # ───────────────────── PANEL: DAR DE BAJA ─────────────────────
    def _gestion_baja_panel(self) -> ft.Container:
        u = self._gestion_usuario_sel
        nombre_v = u.nombre if u else ""
        paterno_v = u.primer_apellido if u else ""
        materno_v = u.segundo_apellido if u else ""
        usuario_v = u.nombre_usuario if u else ""
        fecha_v = u.registro.strftime("%d/%m/%Y") if u and u.registro else ""

        return ft.Container(
            content=ft.Column(
                [
                    self._user_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._field(value=nombre_v, read_only=True)), expand=True),
                            ft.Container(self._labeled("Apellido Paterno", self._field(value=paterno_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Apellido Materno", self._field(value=materno_v, read_only=True)), expand=True),
                            ft.Container(self._labeled("Nombre de Usuario", self._field(value=usuario_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Contraseña", self._field(value="********", read_only=True, password=True)), expand=True),
                            ft.Container(self._labeled("Fecha Registro", self._field(value=fecha_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Dar de Baja", self._on_baja_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_baja_submit(self, _: ft.ControlEvent) -> None:
        if not self._gestion_usuario_sel:
            self._toast("Selecciona un usuario de la lista para dar de baja.", False)
            return
        self.viewmodel.eliminar_usuario(self._gestion_usuario_sel.id)
        self._toast(self.viewmodel.mensaje_estado, self.viewmodel.es_exitoso)
        if self.viewmodel.es_exitoso:
            self._cancel_action()

    # ───────────────────── LISTA DE USUARIOS (reutilizable) ─────────────────────
    def _user_list_card(self) -> ft.Container:
        usuarios = self.viewmodel.usuarios_listado or []
        items: list = []
        for u in usuarios:
            selected = (
                self._gestion_usuario_sel is not None
                and self._gestion_usuario_sel.id == u.id
            )
            items.append(self._user_list_item(u, selected))

        if not items:
            items = [
                ft.Container(
                    content=ft.Text(
                        "No hay usuarios registrados.",
                        size=12,
                        color=SUBTLE_TEXT,
                    ),
                    padding=ft.Padding(left=4, right=4, top=8, bottom=8),
                )
            ]

        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "Usuarios Registrados",
                        size=14,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(height=8),
                    ft.Container(
                        content=ft.Column(items, spacing=6, tight=True, scroll=ft.ScrollMode.AUTO),
                        height=160,
                    ),
                ],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=18, right=18, top=14, bottom=14),
            border_radius=10,
            border=self._border_all(CARD_BORDER),
        )

    def _user_list_item(self, u, selected: bool) -> ft.Container:
        nombre_completo = f"{u.nombre} {u.primer_apellido} {u.segundo_apellido}".strip()
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.STAR_BORDER, size=16, color=ft.Colors.GREY_700),
                    ft.Container(width=10),
                    ft.Column(
                        [
                            ft.Text(
                                u.nombre_usuario,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.GREY_900,
                            ),
                            ft.Text(nombre_completo, size=11, color=SUBTLE_TEXT),
                        ],
                        spacing=2,
                        tight=True,
                        expand=True,
                    ),
                    ft.Text(u.tipo_usuario.value, size=11, color=SUBTLE_TEXT),
                ],
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.GREY_100 if selected else None,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            border_radius=6,
            on_click=lambda _, usr=u: self._on_select_usuario(usr),
        )

    # ───────────────────── COMPONENTES UI ─────────────────────
    def _field(
        self,
        value: str = "",
        hint: str = "",
        password: bool = False,
        read_only: bool = False,
        input_filter: ft.InputFilter | None = None,
        max_length: int | None = None,
    ) -> ft.TextField:
        return ft.TextField(
            value=value,
            hint_text=hint,
            password=password,
            can_reveal_password=password and not read_only,
            read_only=read_only,
            border_color=ft.Colors.GREY_300 if read_only else ft.Colors.GREY_400,
            focused_border_color=ft.Colors.GREY_900,
            border_radius=8,
            height=42,
            text_size=13,
            content_padding=ft.Padding(left=12, right=12, top=10, bottom=10),
            cursor_color=ft.Colors.GREY_900,
            bgcolor=ft.Colors.GREY_50 if read_only else ft.Colors.WHITE,
            input_filter=input_filter,
            max_length=max_length,
        )

    def _labeled(self, label: str, control: ft.Control) -> ft.Column:
        return ft.Column(
            [
                ft.Text(label, size=12, weight=ft.FontWeight.W_500, color=ft.Colors.GREY_900),
                control,
            ],
            spacing=6,
            tight=True,
        )

    def _dark_button(self, text: str, on_click) -> ft.ElevatedButton:
        return ft.ElevatedButton(
            content=ft.Text(text, color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_500),
            on_click=on_click,
            bgcolor=ft.Colors.GREY_900,
            color=ft.Colors.WHITE,
            height=42,
            style=ft.ButtonStyle(
                shape=ft.RoundedRectangleBorder(radius=8),
                padding=ft.Padding(left=20, right=20, top=0, bottom=0),
            ),
            expand=True,
        )

    # ════════════════════════════════════════════════════════════
    #                    CRUD DE ACCIONES
    # ════════════════════════════════════════════════════════════

    _TIPOS_ACCION = [t.value for t in TipoAccion]
    _SISTEMAS = [s.value for s in SistemaObjetivo]

    # ───────────────────── PANEL: REGISTRAR ACCIÓN ─────────────────────
    def _acn_registrar_panel(self) -> ft.Container:
        self._acn_reg_desc = self._field(hint="Ingrese la descripción...",
                                          input_filter=ALFABETIC_NUMERIC_FILTER)
        self._acn_reg_tipo = self._dropdown(self._TIPOS_ACCION, hint="Seleccione...")
        self._acn_reg_proceso = self._field(hint="Ingrese el proceso...",
                                             input_filter=ALFABETIC_NUMERIC_FILTER)
        self._acn_reg_ruta = self._field(hint="Ingrese la ruta...")
        self._acn_reg_sistema = self._dropdown(self._SISTEMAS, hint="Seleccione...")

        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(self._labeled("Descripción", self._acn_reg_desc), expand=True),
                            ft.Container(self._labeled("Tipo", self._acn_reg_tipo), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Proceso", self._acn_reg_proceso), expand=True),
                            ft.Container(self._labeled("Ruta del Proceso", self._acn_reg_ruta), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Sistema Operativo Objetivo", self._acn_reg_sistema),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar Registro", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Registrar Acción", self._on_acn_registrar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_acn_registrar_submit(self, _: ft.ControlEvent) -> None:
        datos = {
            "descripcion": self._acn_reg_desc.value or "",
            "tipo": self._acn_reg_tipo.value or "",
            "proceso": self._acn_reg_proceso.value or "",
            "ruta_proceso": self._acn_reg_ruta.value or "",
            "sistema_objetivo": self._acn_reg_sistema.value or "",
        }
        self.acciones_vm.registrar_nueva_accion(datos)
        self._toast(self.acciones_vm.mensaje_estado, self.acciones_vm.es_exitoso)
        if self.acciones_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── PANEL: MODIFICAR ACCIÓN ─────────────────────
    def _acn_modificar_panel(self) -> ft.Container:
        a = self._acn_sel
        self._acn_mod_desc = self._field(value=a.descripcion if a else "",
                                          input_filter=ALFABETIC_NUMERIC_FILTER)
        self._acn_mod_tipo = self._dropdown(
            self._TIPOS_ACCION,
            value=a.tipo.value if a else None,
            hint="Seleccione...",
        )
        self._acn_mod_proceso = self._field(value=a.proceso if a else "",
                                             input_filter=ALFABETIC_NUMERIC_FILTER)
        self._acn_mod_ruta = self._field(value=a.ruta_proceso if a else "")
        self._acn_mod_sistema = self._dropdown(
            self._SISTEMAS,
            value=a.sistema_objetivo.value if a else None,
            hint="Seleccione...",
        )

        return ft.Container(
            content=ft.Column(
                [
                    self._action_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Descripción", self._acn_mod_desc), expand=True),
                            ft.Container(self._labeled("Tipo", self._acn_mod_tipo), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Proceso", self._acn_mod_proceso), expand=True),
                            ft.Container(self._labeled("Ruta del Proceso", self._acn_mod_ruta), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Sistema Operativo Objetivo", self._acn_mod_sistema),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Actualizar Acción", self._on_acn_modificar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_acn_modificar_submit(self, _: ft.ControlEvent) -> None:
        if not self._acn_sel:
            self._toast("Selecciona una acción de la lista para modificar.", False)
            return
        datos = {
            "descripcion": self._acn_mod_desc.value or "",
            "tipo": self._acn_mod_tipo.value or "",
            "proceso": self._acn_mod_proceso.value or "",
            "ruta_proceso": self._acn_mod_ruta.value or "",
            "sistema_objetivo": self._acn_mod_sistema.value or "",
        }
        self.acciones_vm.actualizar_accion(self._acn_sel.id, datos)
        self._toast(self.acciones_vm.mensaje_estado, self.acciones_vm.es_exitoso)
        if self.acciones_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── PANEL: DAR DE BAJA ACCIÓN ─────────────────────
    def _acn_baja_panel(self) -> ft.Container:
        a = self._acn_sel
        desc_v = a.descripcion if a else ""
        tipo_v = a.tipo.value if a else ""
        proc_v = a.proceso if a else ""
        ruta_v = a.ruta_proceso if a else ""
        sist_v = a.sistema_objetivo.value if a else ""

        return ft.Container(
            content=ft.Column(
                [
                    self._action_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Descripción", self._field(value=desc_v, read_only=True)), expand=True),
                            ft.Container(self._labeled("Tipo", self._field(value=tipo_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Proceso", self._field(value=proc_v, read_only=True)), expand=True),
                            ft.Container(self._labeled("Ruta del Proceso", self._field(value=ruta_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Sistema Operativo Objetivo", self._field(value=sist_v, read_only=True)),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Dar de Baja", self._on_acn_baja_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_acn_baja_submit(self, _: ft.ControlEvent) -> None:
        if not self._acn_sel:
            self._toast("Selecciona una acción de la lista para dar de baja.", False)
            return
        self.acciones_vm.eliminar_accion(self._acn_sel.id)
        self._toast(self.acciones_vm.mensaje_estado, self.acciones_vm.es_exitoso)
        if self.acciones_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── LISTA DE ACCIONES ─────────────────────
    def _action_list_card(self) -> ft.Container:
        acciones = self.acciones_vm.acciones_listado or []
        items: list = []
        for a in acciones:
            selected = self._acn_sel is not None and self._acn_sel.id == a.id
            items.append(self._action_list_item(a, selected))

        if not items:
            items = [
                ft.Container(
                    content=ft.Text(
                        "No hay acciones registradas.",
                        size=12,
                        color=SUBTLE_TEXT,
                    ),
                    padding=ft.Padding(left=4, right=4, top=8, bottom=8),
                )
            ]

        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "Acciones Registradas",
                        size=14,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(height=8),
                    ft.Container(
                        content=ft.Column(items, spacing=6, tight=True, scroll=ft.ScrollMode.AUTO),
                        height=160,
                    ),
                ],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=18, right=18, top=14, bottom=14),
            border_radius=10,
            border=self._border_all(CARD_BORDER),
        )

    def _action_list_item(self, a, selected: bool) -> ft.Container:
        # Trunca la descripción para no romper el layout.
        desc = a.descripcion if len(a.descripcion) <= 48 else a.descripcion[:45] + "..."
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.STAR_BORDER, size=16, color=ft.Colors.GREY_700),
                    ft.Container(width=10),
                    ft.Column(
                        [
                            ft.Text(
                                desc,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.GREY_900,
                            ),
                            ft.Text(a.tipo.value, size=11, color=SUBTLE_TEXT),
                        ],
                        spacing=2,
                        tight=True,
                        expand=True,
                    ),
                    ft.Text(a.sistema_objetivo.value, size=11, color=SUBTLE_TEXT),
                ],
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.GREY_100 if selected else None,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            border_radius=6,
            on_click=lambda _, acn=a: self._on_select_accion(acn),
        )

    # ───────────────────── DROPDOWN HELPER ─────────────────────
    def _dropdown(
        self,
        options: list,
        value: str | None = None,
        hint: str = "",
    ) -> ft.Dropdown:
        """Dropdown helper. options puede ser list[str] o list[tuple[str, str]] (key, text)."""
        flet_opts = []
        for o in options:
            if isinstance(o, tuple):
                k, t = o
                flet_opts.append(ft.dropdown.Option(key=k, text=t))
            else:
                flet_opts.append(ft.dropdown.Option(o))
        return ft.Dropdown(
            options=flet_opts,
            value=value,
            hint_text=hint,
            border_color=ft.Colors.GREY_400,
            focused_border_color=ft.Colors.GREY_900,
            border_radius=8,
            text_size=13,
            content_padding=ft.Padding(left=12, right=12, top=10, bottom=10),
        )

    # ════════════════════════════════════════════════════════════
    #                    CRUD DE COMANDOS
    # ════════════════════════════════════════════════════════════

    def _current_user_name(self) -> str:
        """nombre_usuario de la sesión activa para mostrar en formularios."""
        actual = self.viewmodel.usuario_actual or {}
        return actual.get("nombre_usuario", "")

    def _current_user_id(self) -> int | None:
        actual = self.viewmodel.usuario_actual or {}
        return actual.get("id")

    def _cmd_accion_options(self) -> list[tuple[str, str]]:
        """(id_str, display) por cada acción activa para dropdowns."""
        return [
            (str(a.id), a.descripcion if len(a.descripcion) <= 50 else a.descripcion[:47] + "...")
            for a in (self.acciones_vm.acciones_listado or [])
        ]

    # ───────────────────── PANEL: REGISTRAR COMANDO ─────────────────────
    def _cmd_registrar_panel(self) -> ft.Container:
        self._cmd_reg_nombre = self._field(hint="Ingrese el nombre del comando...",
                                            input_filter=ALFABETIC_NUMERIC_FILTER)
        self._cmd_reg_accion = self._dropdown(self._cmd_accion_options(), hint="Seleccione una acción...")
        self._cmd_reg_usuario = self._field(value=self._current_user_name(), read_only=True)

        return ft.Container(
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._cmd_reg_nombre), expand=True),
                            ft.Container(self._labeled("Acción", self._cmd_reg_accion), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Usuario", self._cmd_reg_usuario),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar Registro", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Registrar Comando", self._on_cmd_registrar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_cmd_registrar_submit(self, _: ft.ControlEvent) -> None:
        if not self._cmd_reg_accion.value:
            self._toast("Selecciona una acción.", False)
            return
        id_usuario = self._current_user_id()
        if not id_usuario:
            self._toast("No hay sesión de usuario activa.", False)
            return
        datos = {
            "nombre": self._cmd_reg_nombre.value or "",
            "id_accion": self._cmd_reg_accion.value,
            "id_usuario": id_usuario,
        }
        self.comandos_vm.registrar_nuevo_comando(datos)
        self._toast(self.comandos_vm.mensaje_estado, self.comandos_vm.es_exitoso)
        if self.comandos_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── PANEL: MODIFICAR COMANDO ─────────────────────
    def _cmd_modificar_panel(self) -> ft.Container:
        c = self._cmd_sel
        self._cmd_mod_nombre = self._field(value=c.nombre if c else "",
                                            input_filter=ALFABETIC_NUMERIC_FILTER)
        self._cmd_mod_accion = self._dropdown(
            self._cmd_accion_options(),
            value=str(c.id_accion) if c else None,
            hint="Seleccione una acción...",
        )
        self._cmd_mod_usuario = self._field(value=self._current_user_name(), read_only=True)

        return ft.Container(
            content=ft.Column(
                [
                    self._cmd_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._cmd_mod_nombre), expand=True),
                            ft.Container(self._labeled("Acción", self._cmd_mod_accion), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Usuario", self._cmd_mod_usuario),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Actualizar Comando", self._on_cmd_modificar_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_cmd_modificar_submit(self, _: ft.ControlEvent) -> None:
        if not self._cmd_sel:
            self._toast("Selecciona un comando de la lista para modificar.", False)
            return
        if not self._cmd_mod_accion.value:
            self._toast("Selecciona una acción.", False)
            return
        id_usuario = self._current_user_id()
        if not id_usuario:
            self._toast("No hay sesión de usuario activa.", False)
            return
        datos = {
            "nombre": self._cmd_mod_nombre.value or "",
            "id_accion": self._cmd_mod_accion.value,
            "id_usuario": id_usuario,
        }
        self.comandos_vm.actualizar_comando(self._cmd_sel.id, datos)
        self._toast(self.comandos_vm.mensaje_estado, self.comandos_vm.es_exitoso)
        if self.comandos_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── PANEL: DAR DE BAJA COMANDO ─────────────────────
    def _cmd_baja_panel(self) -> ft.Container:
        c = self._cmd_sel
        nombre_v = c.nombre if c else ""
        accion_v = c.accion_descripcion if c else ""
        usuario_v = self._current_user_name()

        return ft.Container(
            content=ft.Column(
                [
                    self._cmd_list_card(),
                    ft.Row(
                        [
                            ft.Container(self._labeled("Nombre", self._field(value=nombre_v, read_only=True)), expand=True),
                            ft.Container(self._labeled("Acción", self._field(value=accion_v, read_only=True)), expand=True),
                        ],
                        spacing=18,
                    ),
                    self._labeled("Usuario", self._field(value=usuario_v, read_only=True)),
                    ft.Container(height=8),
                    ft.Row(
                        [
                            ft.Container(
                                self._dark_button("Cancelar", lambda _: self._cancel_action()),
                                expand=True,
                            ),
                            ft.Container(
                                self._dark_button("Dar de Baja", self._on_cmd_baja_submit),
                                expand=True,
                            ),
                        ],
                        spacing=14,
                    ),
                ],
                spacing=14,
                tight=True,
            ),
            width=560,
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=22, right=22, top=22, bottom=22),
            border_radius=12,
            border=self._border_all(CARD_BORDER),
        )

    def _on_cmd_baja_submit(self, _: ft.ControlEvent) -> None:
        if not self._cmd_sel:
            self._toast("Selecciona un comando de la lista para dar de baja.", False)
            return
        self.comandos_vm.eliminar_comando(self._cmd_sel.id)
        self._toast(self.comandos_vm.mensaje_estado, self.comandos_vm.es_exitoso)
        if self.comandos_vm.es_exitoso:
            self.chat_vm.recargar_conocimiento()
            self._cancel_action()

    # ───────────────────── LISTA DE COMANDOS ─────────────────────
    def _cmd_list_card(self) -> ft.Container:
        comandos = self.comandos_vm.comandos_listado or []
        items: list = []
        for c in comandos:
            selected = self._cmd_sel is not None and self._cmd_sel.id == c.id
            items.append(self._cmd_list_item(c, selected))

        if not items:
            items = [
                ft.Container(
                    content=ft.Text(
                        "No hay comandos registrados.",
                        size=12,
                        color=SUBTLE_TEXT,
                    ),
                    padding=ft.Padding(left=4, right=4, top=8, bottom=8),
                )
            ]

        return ft.Container(
            content=ft.Column(
                [
                    ft.Text(
                        "Comandos Registrados",
                        size=14,
                        weight=ft.FontWeight.W_700,
                        color=ft.Colors.GREY_900,
                    ),
                    ft.Container(height=8),
                    ft.Container(
                        content=ft.Column(items, spacing=6, tight=True, scroll=ft.ScrollMode.AUTO),
                        height=160,
                    ),
                ],
                spacing=0,
                tight=True,
            ),
            bgcolor=ft.Colors.WHITE,
            padding=ft.Padding(left=18, right=18, top=14, bottom=14),
            border_radius=10,
            border=self._border_all(CARD_BORDER),
        )

    def _cmd_list_item(self, c, selected: bool) -> ft.Container:
        # Truncar la descripción de la acción para no romper layout.
        accion_desc = c.accion_descripcion or ""
        if len(accion_desc) > 40:
            accion_desc = accion_desc[:37] + "..."
        return ft.Container(
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.STAR_BORDER, size=16, color=ft.Colors.GREY_700),
                    ft.Container(width=10),
                    ft.Column(
                        [
                            ft.Text(
                                c.nombre,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=ft.Colors.GREY_900,
                            ),
                            ft.Text(accion_desc, size=11, color=SUBTLE_TEXT),
                        ],
                        spacing=2,
                        tight=True,
                        expand=True,
                    ),
                    ft.Text(c.usuario_display or "", size=11, color=SUBTLE_TEXT),
                ],
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=ft.Colors.GREY_100 if selected else None,
            padding=ft.Padding(left=10, right=10, top=8, bottom=8),
            border_radius=6,
            on_click=lambda _, cmd=c: self._on_select_comando(cmd),
        )

    def _toast(self, message: str, success: bool) -> None:
        snack = ft.SnackBar(
            content=ft.Text(message, color=ft.Colors.WHITE),
            bgcolor=ft.Colors.GREEN_700 if success else ft.Colors.RED_700,
        )
        self.page.overlay.append(snack)
        snack.open = True
        self.page.update()