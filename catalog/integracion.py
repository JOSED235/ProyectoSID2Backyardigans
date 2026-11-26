"""Lecturas de PostgreSQL que necesita la búsqueda (RF-BUS01, RF-BUS04, RNF03).

Reutiliza, solo para leer, las funciones de Samuel en viewing/services.py, así la regla de
perfil y suscripción es la misma para buscar y para reproducir. No modifica ese módulo.
"""
from django.db import DatabaseError

from catalog.errors import AccesoDenegado, BaseNoDisponible


def perfil_para_busqueda(profile_id, account_id):
    """maxAgeRating del perfil si pertenece a la cuenta, está activo y la cuenta tiene suscripción vigente."""
    from viewing.services import (PerfilNoAutorizado, ReferenciaInvalida, obtener_suscripcion_vigente,
                                  verificar_perfil)
    try:
        perfil_id = int(profile_id)
    except (TypeError, ValueError):
        raise AccesoDenegado("Selecciona un perfil válido.")
    try:
        perfil = verificar_perfil(perfil_id, account_id)
        if not perfil["is_active"]:
            raise AccesoDenegado("El perfil está inactivo.")
        if obtener_suscripcion_vigente(account_id) is None:
            raise AccesoDenegado("La cuenta no tiene una suscripción vigente.")
    except (PerfilNoAutorizado, ReferenciaInvalida):
        # RNF03: la misma respuesta si no existe o es de otra cuenta, sin datos.
        raise AccesoDenegado("El perfil no pertenece a la cuenta.")
    except DatabaseError as e:
        raise BaseNoDisponible("PostgreSQL no responde. Intente de nuevo más tarde.") from e
    return perfil["max_age_rating"]


def perfiles_activos(account_id):
    from viewing.services import listar_perfiles_activos
    try:
        return listar_perfiles_activos(account_id)
    except DatabaseError:
        return []
