# ChatBotAI3000

Chatbot de escritorio que interpreta lenguaje natural en español y ejecuta acciones del sistema operativo o abre recursos web. La interpretación se hace con un **motor de inferencia basado en Prolog**, los datos se persisten en **MySQL** y la interfaz gráfica está construida con **Flet**.

Cualquier usuario registrado puede asociar **frases naturales** ("abre la calculadora", "muestra el bloc de notas") a **acciones** del sistema (lanzar un proceso, abrir una URL, o reconocer un número dicho), y luego invocarlas tecleando o por **voz**.

---

## Tabla de contenidos

1. [Características](#características)
2. [Arquitectura](#arquitectura)
3. [Stack tecnológico](#stack-tecnológico)
4. [Requisitos previos](#requisitos-previos)
5. [Instalación](#instalación)
6. [Configuración](#configuración)
7. [Ejecución](#ejecución)
8. [Estructura del proyecto](#estructura-del-proyecto)
9. [Capas del proyecto](#capas-del-proyecto)
10. [Uso de la aplicación](#uso-de-la-aplicación)
11. [Datos de prueba](#datos-de-prueba)
12. [Limitaciones conocidas](#limitaciones-conocidas)

---

## Características

- **Autenticación segura** con hashing bcrypt y roles de MySQL reales (`Administrador` / `Cliente`).
- **CRUD completo** de usuarios, acciones y comandos desde una interfaz gráfica.
- **Motor de inferencia Prolog** que mapea lenguaje natural a comandos registrados, tolerando saludos, muletillas y variaciones (mayúsculas, acentos, espacios).
- **Ejecutor multiplataforma** de acciones del sistema operativo y URLs.
- **Reconocimiento de voz** en español (Google Web Speech) para dictar comandos.
- **Ventana de cancelación de 5 segundos** antes de ejecutar una petición.
- **Historial completo de peticiones** con filtros y vista de detalle.

---

## Arquitectura

El proyecto sigue **MVVM** (Model-View-ViewModel) con capas auxiliares de Repository, Services y Config.

```
                       ┌─────────────┐
                       │   USUARIO   │
                       └──────┬──────┘
                              │
                              ▼
        ┌────────────────────────────────────────┐
        │  VIEW       (login + main_menu)        │  Flet
        └────────────────────┬───────────────────┘
                             │
                             ▼
        ┌────────────────────────────────────────┐
        │  VIEWMODEL  (orquesta · estado)        │
        │   - usuarios / acciones / comandos     │
        │   - peticiones                         │
        │   - chat  (Timer 5s · callbacks)       │
        └────────┬──────────────────────┬────────┘
                 │                      │
                 ▼                      ▼
        ┌─────────────────┐    ┌────────────────────────┐
        │  REPOSITORY     │    │  SERVICES              │
        │  (Stored Procs) │    │  - motor_inferencia    │
        │                 │    │  - ejecutor_acciones   │
        └────────┬────────┘    │  - voice_recognizer    │
                 │             └──────────┬─────────────┘
                 ▼                        │
        ┌─────────────────┐               ▼
        │  CONFIG (.env)  │      ┌──────────────────┐
        └────────┬────────┘      │ prolog/reglas.pl │
                 │               └──────────────────┘
                 ▼
        ┌─────────────────┐
        │      MySQL      │
        └─────────────────┘
                 ▲
                 │
        ┌─────────────────┐
        │  MODEL  (DTOs)  │
        └─────────────────┘
```

**Reglas de la arquitectura**:
- Cada capa solo conoce las que están debajo.
- `Model` no depende de nada del proyecto.
- `Config` es la única capa que toca `mysql.connector` directamente.
- `prolog/reglas.pl` es la única "capa" no-Python, accedida solo a través del motor.

---

## Stack tecnológico

| Componente              | Tecnología                          |
|-------------------------|-------------------------------------|
| Lenguaje                | Python 3.10+                        |
| Interfaz gráfica        | Flet 0.85.0                         |
| Base de datos           | MySQL 8.x (Stored Procedures)       |
| Conector BD             | mysql-connector-python 8.3.0        |
| Hashing de contraseñas  | bcrypt 4.1.2                        |
| Motor de inferencia     | SWI-Prolog + pyswip                 |
| Reconocimiento de voz   | speech_recognition (Google Speech)  |
| Variables de entorno    | python-dotenv 1.0.1                 |

---

## Requisitos previos

Antes de instalar las dependencias de Python, necesitas tener instalado:

1. **Python 3.10 o superior**
2. **MySQL Server 8.x** (con tu usuario `root` y la BD `chatbot_db` creada — ver `Setup.sql`)
3. **SWI-Prolog** — requerido por `pyswip` (descargar de https://www.swi-prolog.org/Download.html)
4. **Conexión a internet** — necesaria para el reconocimiento de voz (Google Web Speech)
5. **Micrófono** (opcional) — solo si se quiere usar dictado de voz

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/<tu-usuario>/ChatBotAI3000.git
cd ChatBotAI3000
```

### 2. Crear y activar un entorno virtual

**Windows (PowerShell)**:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS**:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r views/requirements.txt
pip install pyswip speech_recognition pyaudio
```

> Nota: `pyaudio` puede requerir paquetes del sistema (por ejemplo `portaudio` en Linux). En Windows suele instalarse sin problema.

### 4. Crear la base de datos

Ejecuta el script `Setup.sql` con tu cliente MySQL (Workbench, CLI, DBeaver, etc.) para crear:
- Base de datos `chatbot_db`
- Tablas (`usuarios`, `acciones`, `comandos`, `peticiones`)
- Stored procedures (`sp_registro_*`, `sp_consultar_*`, `sp_login_usuario`, etc.)
- Roles MySQL (`Administrador`, `Cliente`) con sus GRANTs

---

## Configuración

Las credenciales de MySQL **no están en el código** — se leen desde un archivo `.env` en la raíz del proyecto.

### 1. Copia la plantilla

```bash
cp .env.example .env
```

### 2. Edita `.env` con tus valores

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=tu_contraseña_mysql
DB_NAME=chatbot_db
```

`DB_USER` y `DB_PASSWORD` son **obligatorios**. Si faltan, la app falla al arrancar con un mensaje claro. El resto tiene defaults razonables.

> El archivo `.env` está en `.gitignore` — nunca se sube al repositorio.

---

## Ejecución

Con el entorno virtual activado y `.env` configurado:

```bash
python main.py
```

Se abrirá la ventana de login. Para crear el primer usuario administrador, hazlo directamente en MySQL (el formulario de registro solo crea usuarios con rol `Cliente`).

---

## Estructura del proyecto

```
ChatBotAI3000/
├── assets/                      Recursos (íconos)
├── config/
│   └── conectorDataBase.py      Configuración y conexión MySQL
├── models/                      Entidades (dataclasses)
│   ├── usuarios.py
│   ├── acciones.py
│   ├── comandos.py
│   └── peticiones.py
├── repositories/                Acceso a MySQL (Stored Procedures)
│   ├── usuarios_repository.py
│   ├── acciones_repository.py
│   ├── comandos_repository.py
│   └── peticiones_repository.py
├── viewmodels/                  Lógica de presentación y orquestación
│   ├── usuarios_viewmodel.py
│   ├── acciones_viewmodel.py
│   ├── comandos_viewmodel.py
│   ├── peticiones_viewmodel.py
│   └── chat_viewmodel.py
├── views/                       Interfaz gráfica (Flet)
│   ├── login_view.py
│   ├── main_menu_view.py
│   └── requirements.txt
├── services/                    Lógica de dominio especial
│   ├── motor_inferencia.py      Adaptador Python ↔ Prolog
│   ├── ejecutor_acciones.py     Lanzamiento de procesos / URLs
│   └── voice_recognizer.py      Captura y transcripción de voz
├── prolog/
│   └── reglas.pl                Reglas Prolog de matching
├── .env                         Credenciales (NO subir a Git)
├── .env.example                 Plantilla de variables de entorno
├── .gitignore
├── main.py                      Punto de entrada
├── Setup.sql                    Script de creación de BD
└── README.md
```

---

## Capas del proyecto

### `config/`
Única capa que toca `mysql.connector`. Carga `.env`, expone `DB_CONFIG` y `get_connection(usuario, password)`. Las credenciales del usuario logueado **sobreescriben** las base para que MySQL aplique los permisos del rol.

### `models/`
Dataclasses con autovalidación en `__post_init__`. Cada entidad tiene su excepción tipada (`UsuariosValidationError`, etc.). Los enums (`TipoUsuario`, `TipoAccion`, `SistemaObjetivo`, `EstadoPeticion`) son espejos de los ENUMs en MySQL.

### `repositories/`
Toda operación pasa por **stored procedures** (`callproc`), nunca SQL crudo. Cada repo guarda las credenciales del usuario activo (`usuario_db` / `password_db`) y abre conexiones autenticadas. Devuelven modelos hidratados o strings con el mensaje OUT del SP.

### `viewmodels/`
Puente entre View y Repository. Exponen estado observable (`mensaje_estado`, `es_exitoso`, listados). El `chat_viewmodel` es el más complejo: orquesta el ciclo motor → ejecutor → registro con un `threading.Timer(5s)` para la cancelación.

### `views/`
Solo dos vistas: `login_view` (login + registro) y `main_menu_view` (sidebar + chat + 4 CRUDs + consulta de peticiones). Nunca importan Repositories. Los callbacks del chat se dispatchan a Flet vía `page.run_task()` porque se ejecutan en el hilo del Timer.

### `services/`
- **`motor_inferencia.py`**: carga los comandos como hechos Prolog, expone `interpretar(texto)` que devuelve `(id_comando, id_accion)` o `None`.
- **`ejecutor_acciones.py`**: ramifica por tipo de acción y sistema objetivo. Usa `subprocess.Popen(shell=False)` por seguridad y `webbrowser.open` para URLs.
- **`voice_recognizer.py`**: wrapper sobre `speech_recognition`. Bloqueante — siempre invocar desde un hilo background.

### `prolog/reglas.pl`
Dos reglas declarativas:
- `match_comando/3` — un comando matchea si su nombre normalizado es **substring** del texto.
- `mejor_match/3` — cuando hay varios candidatos, gana el más largo (más específico).

Los hechos `comando/3` son dinámicos: Python los inserta con `assertz` al login y los limpia con `retractall` antes de recargar.

---

## Uso de la aplicación

### 1. Login
Ingresa con tu usuario y contraseña. El sistema valida contra MySQL (bcrypt + roles).

### 2. Menú principal
Sidebar con opciones:
- **Gestión de Acciones** — registra qué procesos o URLs se pueden invocar.
- **Gestión de Comandos** — asocia frases naturales a las acciones.
- **Gestión de Usuarios** — solo administradores.
- **Consulta de Peticiones** — historial completo con filtros (Exitosa / Fallida / Cancelada).
- **Cierre de Sesión**.

### 3. Chat
- Escribe una frase natural o presiona el micrófono y dícta la.
- Tienes **5 segundos para cancelar** la ejecución (barra de progreso animada).
- Si el motor encuentra match, ejecuta la acción y registra el resultado.

### 4. Conexión Voz ↔ Chat
El reconocedor transcribe en español (`es-ES`). El texto se envía automáticamente al chat tras la transcripción.

---

## Datos de prueba

Ejemplos de acciones que puedes registrar para probar:

### Windows
| Descripción          | Ruta proceso         | Comandos sugeridos                       |
|----------------------|----------------------|------------------------------------------|
| Abrir Calculadora    | `calc.exe`           | `abre la calculadora`, `quiero calcular` |
| Abrir Bloc de Notas  | `notepad.exe`        | `abre el bloc de notas`, `quiero escribir` |
| Abrir Explorador     | `explorer.exe`       | `muestra mis archivos`                   |
| Abrir Paint          | `mspaint.exe`        | `quiero dibujar`                         |

### Linux
| Descripción         | Ruta proceso         | Comandos sugeridos                       |
|---------------------|----------------------|------------------------------------------|
| Abrir Calculadora   | `gnome-calculator`   | `abre la calculadora`                    |
| Abrir Terminal      | `gnome-terminal`     | `abre la terminal`                       |
| Abrir Gedit         | `gedit`              | `quiero escribir`                        |

### Multiplataforma (URLs)
| Descripción      | Ruta proceso                  | Comandos sugeridos               |
|------------------|-------------------------------|----------------------------------|
| Buscar en Google | `https://www.google.com`      | `abre google`, `quiero buscar`   |
| Abrir YouTube    | `https://www.youtube.com`     | `abre youtube`, `quiero videos`  |
| Abrir GitHub     | `https://github.com`          | `abre github`                    |

### Adivina Número (lógica Python pura)
| Descripción            | Ruta proceso | Comandos sugeridos       |
|------------------------|--------------|--------------------------|
| Reconocer número dicho | `N/A`        | `dime el número`, `cuál es el número` |

Luego en el chat prueba: `dime el número treinta y dos` → responde `El número que mencionas es el '32'.`

---

## Limitaciones conocidas

- **Matching por substring**: no hay fuzzy ni stemming. El usuario debe usar frases registradas (o muy parecidas).
- **Base de hechos Prolog compartida globalmente**: cualquier usuario puede invocar cualquier comando activo. El CRUD personal solo afecta la gestión, no el runtime.
- **Rutas absolutas dependen del equipo**: una acción registrada en una PC puede no funcionar en otra (por ejemplo, Discord se instala en `%LOCALAPPDATA%\<usuario>`).
- **Reconocimiento de voz devuelve dígitos**: si dices "treinta y dos", Google transcribe "32" — el ejecutor de Adivina Número actualmente solo entiende palabras.
- **Sin pool de conexiones**: cada operación abre y cierra. Suficiente para uso personal; revisar si crece la concurrencia.
- **Errores como strings**: la convención `"ERROR" not in resultado.upper()` es frágil ante mensajes de SP no estandarizados.
