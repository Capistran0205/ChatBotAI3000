# test_motor.py (raíz del proyecto, BORRAR después)
# ============================================================
# 1) probar_adivina_numero()  → ejecutor stateless (NO requiere BD)
# 2) probar_motor()           → motor Prolog + comandos en BD
# 3) probar_chat()            → flujo completo: motor + ejecutor +
#                               registro en peticiones + cancelación
# ============================================================

from models.acciones import Acciones, SistemaObjetivo, TipoAccion
from services.ejecutor_acciones import EjecutorAcciones


# ─────────────────────────────────────────────────────────────
# Credenciales para las pruebas que tocan BD
# ─────────────────────────────────────────────────────────────
DB_USER = "root"
DB_PASS = "237O00526"
ID_USUARIO = 1  # ajusta al usuario que tenga comandos registrados


# ─────────────────────────────────────────────────────────────
# 1) Ejecutor — Adivina Número (sin BD)
# ─────────────────────────────────────────────────────────────
def probar_adivina_numero():
    print("=" * 60)
    print("PRUEBA: ADIVINA NÚMERO (ejecutor stateless)")
    print("=" * 60)

    accion = Acciones(
        descripcion="Convertir número en español a dígito",
        tipo=TipoAccion.ADIVINA_NUMERO,
        proceso="N/A",
        ruta_proceso="N/A",
        sistema_objetivo=SistemaObjetivo.MULTIPLATAFORMA,
    )

    ej = EjecutorAcciones()

    casos = [
        ("Dime qué número es el doce",        True,  12),
        ("Qué número es en dígito el once",   True,  11),
        ("Cuál es el treinta",                True,  30),
        ("dime el cero",                      True,  0),
        ("¿cuál es el quince?",               True,  15),
        ("DIME EL DIECISÉIS",                 True,  16),
        ("y el diecisiete?",                  True,  17),
        ("cuál es el veintidós",              True,  22),
        ("cuanto es treinta y dos",           True,  32),
        ("dame el cuarenta y cinco",          True,  45),
        ("noventa y nueve por favor",         True,  99),
        ("cien",                              True,  100),
        ("ciento",                            True,  100),
        ("dame un número",                    False, None),
        ("no tengo idea",                     False, None),
        ("",                                  False, None),
    ]

    aciertos = 0
    for texto, esp_exito, esp_n in casos:
        exito, mensaje = ej.ejecutar(accion, texto_usuario=texto)
        ok = (exito == esp_exito)
        if esp_exito and ok:
            ok = f"'{esp_n}'" in mensaje
        marca = "✓" if ok else "✗"
        if ok:
            aciertos += 1
        print(f"  {marca} {texto!r:45s} → {mensaje}")

    print(f"\nResultado: {aciertos}/{len(casos)} casos correctos.")
    print("Nota: «dame un número» SÍ matchea (un=1) — si no quieres ese comportamiento,")
    print("      quitamos 'un' del diccionario _NUMEROS_UNICOS en ejecutor_acciones.py.\n")


# ─────────────────────────────────────────────────────────────
# 2) Motor de Inferencia (Prolog + BD)
# ─────────────────────────────────────────────────────────────
def probar_motor():
    print("=" * 60)
    print("PRUEBA: MOTOR DE INFERENCIA (Prolog + BD)")
    print("=" * 60)
    from repositories.comandos_repository import ComandosRepository
    from services.motor_inferencia import MotorInferencia

    repo = ComandosRepository()
    repo.usuario_db = DB_USER
    repo.password_db = DB_PASS

    motor = MotorInferencia(repo)
    n = motor.cargar_hechos()
    print(f"Hechos cargados: {n}\n")

    for frase in [
        "abre la calculadora",
        "PORFAVOR abre la Calculadora",
        "quiero hacer cuentas",
        "dime cuál es el doce",
        "algo random sin sentido",
    ]:
        print(f"  '{frase}' →", motor.interpretar(frase))
    print()


# ─────────────────────────────────────────────────────────────
# 3) Chat completo (motor + ejecutor + registro + cancelación)
# ─────────────────────────────────────────────────────────────
# REQUISITOS antes de correr esta prueba:
#   • Tabla `peticiones` creada y SPs sp_registro_peticiones / sp_consultar_peticiones aplicados.
#   • El usuario ID_USUARIO tiene al menos:
#       - un comando que matchee "abre la calculadora" (asociado a una Acción ACCION_SISTEMA_OPERATIVO)
#       - un comando que matchee "dime cual es el" (asociado a una Acción ADIVINA_NUMERO)
# ─────────────────────────────────────────────────────────────
def probar_chat():
    print("=" * 60)
    print("PRUEBA: CHAT COMPLETO (motor + ejecutor + BD + timer)")
    print("=" * 60)
    import time
    from repositories.acciones_repository import AccionesRepository
    from repositories.comandos_repository import ComandosRepository
    from repositories.peticiones_repository import PeticionesRepository
    from services.motor_inferencia import MotorInferencia
    from viewmodels.chat_viewmodel import ChatViewModel

    # Repos con credenciales (lo que normalmente hace LoginView)
    acc_repo = AccionesRepository()
    com_repo = ComandosRepository()
    pet_repo = PeticionesRepository()
    for r in (acc_repo, com_repo, pet_repo):
        r.usuario_db = DB_USER
        r.password_db = DB_PASS

    chat = ChatViewModel(
        motor=MotorInferencia(com_repo),
        ejecutor=EjecutorAcciones(),
        peticiones_repository=pet_repo,
        acciones_repository=acc_repo,
    )
    chat.on_bot_response = lambda m, e: print(f"  [BOT/{e.value}] {m}")
    chat.on_pending_cleared = lambda: print("  [UI] (pendiente limpiado)\n")

    cargados = chat.iniciar_sesion(id_usuario=ID_USUARIO)
    print(f"Sesión iniciada. Comandos en motor: {cargados}\n")

    # Caso 1 — comando OS (timer corto para acelerar la prueba)
    print("→ Enviando: 'abre la calculadora' (espera 1s)")
    chat.enviar_mensaje("abre la calculadora", segundos=1.0)
    time.sleep(2)

    # Caso 2 — Adivina número
    print("→ Enviando: 'dime cuál es el doce' (espera 1s)")
    chat.enviar_mensaje("dime cuál es el doce", segundos=1.0)
    time.sleep(2)

    # Caso 3 — Sin match (FALLIDA)
    print("→ Enviando: 'lalala texto random' (espera 1s)")
    chat.enviar_mensaje("lalala texto random", segundos=1.0)
    time.sleep(2)

    # Caso 4 — Cancelación dentro de la ventana
    print("→ Enviando con ventana 3s y cancelando a los 0.5s")
    chat.enviar_mensaje("abre la calculadora", segundos=3.0)
    time.sleep(0.5)
    chat.cancelar_pendiente()
    time.sleep(0.5)

    chat.cerrar_sesion()
    print("Fin de la prueba. Revisa la tabla `peticiones` en MySQL.")


# ─────────────────────────────────────────────────────────────
# Punto de entrada — habilita/deshabilita pruebas comentando las líneas
# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    probar_adivina_numero()
    # probar_motor()
    probar_chat()
