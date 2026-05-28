# viewmodels/peticiones_viewmodel.py
# ============================================================
# PETICIONES VIEWMODEL — Lectura del histórico para la pantalla
# "Consulta de Peticiones".
#
# Mantiene un listado observable (`peticiones_listado`) que la vista
# repinta cada vez que cambia el filtro (estado / texto / usuario).
# El filtrado por estado se delega al SP (sp_consultar_peticiones);
# el filtrado por texto se hace en memoria, porque la BD ya devolvió
# un set chico y la búsqueda es client-side (sin paginación).
# ============================================================

from models.peticiones import EstadoPeticion, Peticiones
from repositories.peticiones_repository import PeticionesRepository


class PeticionesViewModel:
    def __init__(self, repository: PeticionesRepository):
        self.repository = repository

        # Estado observable
        self.peticiones_listado: list[Peticiones] = []
        self.mensaje_estado: str = ""
        self.es_exitoso: bool = False

    def consultar(self,
                  id_usuario: int | None = None,
                  estado: EstadoPeticion | None = None,
                  texto_filtro: str = "") -> None:
        """Recarga `peticiones_listado`.

        - id_usuario=None significa "ver todas" (Admin). La vista decide
          según el rol antes de invocar este método.
        - estado=None significa "General" (cualquier estado).
        - texto_filtro se aplica en memoria sobre texto_usuario / respuesta_bot
          / usuario_display (case-insensitive).
        """
        try:
            base = self.repository.consultar_peticiones(
                id_usuario=id_usuario,
                estado=estado,
            )
            self.peticiones_listado = self._filtrar_por_texto(base, texto_filtro)
            self.mensaje_estado = f"{len(self.peticiones_listado)} petición(es)."
            self.es_exitoso = True
        except Exception as e:
            self.peticiones_listado = []
            self.mensaje_estado = f"Error al consultar peticiones: {e}"
            self.es_exitoso = False

    def obtener_por_id(self, id_peticion: int) -> Peticiones | None:
        """Trae una petición específica (para el modal de detalles)."""
        try:
            resultado = self.repository.consultar_peticiones(id_peticion=id_peticion)
            return resultado[0] if resultado else None
        except Exception as e:
            self.mensaje_estado = f"Error al obtener la petición: {e}"
            return None

    # ─────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────
    @staticmethod
    def _filtrar_por_texto(peticiones: list[Peticiones],
                           texto_filtro: str) -> list[Peticiones]:
        q = (texto_filtro or "").strip().lower()
        if not q:
            return peticiones
        out = []
        for p in peticiones:
            campos = " ".join([
                p.texto_usuario or "",
                p.respuesta_bot or "",
                p.usuario_display or "",
            ]).lower()
            if q in campos:
                out.append(p)
        return out
