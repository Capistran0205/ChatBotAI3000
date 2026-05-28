from repositories.acciones_repository import AccionesRepository
from repositories.comandos_repository import ComandosRepository
from repositories.peticiones_repository import PeticionesRepository
from repositories.usuarios_repository import UsuariosRepository
from services.ejecutor_acciones import EjecutorAcciones
from services.motor_inferencia import MotorInferencia
from viewmodels.acciones_viewmodel import AccionesViewModel
from viewmodels.chat_viewmodel import ChatViewModel
from viewmodels.comandos_viewmodel import ComandosViewModel
from viewmodels.peticiones_viewmodel import PeticionesViewModel
from viewmodels.usuarios_viewmodel import UsuariosViewModel
from views.login_view import LoginView


def main():
    print("Inicializando sistema...")

    # 1. Repositorios (gestionan credenciales de MySQL tras login)
    repository_usuario = UsuariosRepository()
    repository_accion = AccionesRepository()
    repository_comando = ComandosRepository()
    repository_peticion = PeticionesRepository()

    # 2. ViewModels CRUD
    viewmodel_usuario = UsuariosViewModel(repository_usuario)
    viewmodel_accion = AccionesViewModel(repository_accion)
    viewmodel_comando = ComandosViewModel(repository_comando)
    viewmodel_peticion = PeticionesViewModel(repository_peticion)

    # 3. Servicios del chatbot — instanciar una sola vez:
    #    el motor consulta hechos Prolog desde el repo de comandos;
    #    el ejecutor es stateless y lanza acciones del SO o convierte números.
    motor = MotorInferencia(repository_comando)
    ejecutor = EjecutorAcciones()

    # 4. ChatViewModel — orquesta motor → ejecutor → registro en peticiones.
    chat_viewmodel = ChatViewModel(
        motor=motor,
        ejecutor=ejecutor,
        peticiones_repository=repository_peticion,
        acciones_repository=repository_accion,
    )

    # 5. Vista gráfica (Flet) — el login propaga credenciales DB a todos los repos.
    vista = LoginView(
        viewmodel_usuario,
        viewmodel_accion,
        viewmodel_comando,
        chat_viewmodel,
        viewmodel_peticion,
    )
    vista.run()


if __name__ == "__main__":
    main()
