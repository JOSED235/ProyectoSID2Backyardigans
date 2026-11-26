"""Errores del catálogo. Cada uno lleva el código HTTP que debe devolver la vista."""


class CatalogoError(Exception):
    """Error base del catálogo."""

    status_http = 400

    def __init__(self, mensaje=""):
        self.mensaje = mensaje
        super().__init__(mensaje)

    def a_dict(self):
        return {"error": self.__class__.__name__, "message": self.mensaje}


class ErrorValidacion(CatalogoError):
    """RF-CAT05, RF-CAT07: documento inválido. Lleva la lista [{field, reason}]."""

    status_http = 400

    def __init__(self, errores):
        self.errores = list(errores)
        resumen = "; ".join(f"{e['field']}: {e['reason']}" for e in self.errores)
        super().__init__(resumen or "Documento inválido.")

    def a_dict(self):
        return {"error": "ErrorValidacion", "message": self.mensaje, "errors": self.errores}


class ParametroInvalido(CatalogoError):
    """Parámetro de búsqueda o paginación fuera de rango (RF-BUS01, RF-BUS03)."""

    status_http = 400


class AccesoDenegado(CatalogoError):
    """Perfil inactivo, sin suscripción vigente o sin rol ADMIN (RF-BUS01, RNF02)."""

    status_http = 403


class NoEncontrado(CatalogoError):
    """El contenido no existe o no está disponible para el perfil (RF-BUS05)."""

    status_http = 404


class Conflicto(CatalogoError):
    """Operación incompatible con el estado actual del documento."""

    status_http = 409


class IdReutilizado(Conflicto):
    """RF-CAT09: se intentó reutilizar un contentId o un episodeId."""


class EstadoInvalido(Conflicto):
    """Transición de estado no permitida (por ejemplo, actualizar un contenido retirado)."""


class ConflictoConcurrencia(Conflicto):
    """Otro administrador modificó el documento entre la lectura y la escritura."""


class BaseNoDisponible(CatalogoError):
    """MongoDB no responde (RNF08). La operación se rechaza sin dejar cambios."""

    status_http = 503
