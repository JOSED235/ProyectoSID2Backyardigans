"""Reglas de los perfiles (RF-PER01 a 07, RNF15).

Todas las consultas filtran por accountId, que siempre viene de la sesión.
Así una cuenta nunca puede ver ni cambiar perfiles de otra (RF-CUE06).
"""
from django.db import IntegrityError, connection, transaction

CLASIFICACIONES = [0, 7, 12, 16, 18]


class PerfilRechazado(Exception):
    def __init__(self, mensaje, status):
        super().__init__(mensaje)
        self.status = status


def validar(name, max_age):
    name = (name or '').strip()
    if not 1 <= len(name) <= 60:
        raise PerfilRechazado('El nombre debe tener entre 1 y 60 caracteres.', 400)
    try:
        max_age = int(max_age)
    except (TypeError, ValueError):
        max_age = None
    if max_age not in CLASIFICACIONES:
        raise PerfilRechazado('Clasificación no permitida.', 400)
    return name, max_age


def perfiles_activos(account_id):
    """RF-PER06: solo los perfiles activos de la cuenta."""
    with connection.cursor() as cur:
        cur.execute(
            "SELECT profileId, name, maxAgeRating FROM profiles"
            " WHERE accountId = %s AND isActive = '1' ORDER BY profileId",
            [account_id],
        )
        return [{'id': f[0], 'name': f[1], 'max_age': f[2]} for f in cur.fetchall()]


def obtener_perfil(account_id, profile_id):
    """Devuelve el perfil activo solo si es de la cuenta; si no, None (sin decir si existe)."""
    with connection.cursor() as cur:
        cur.execute(
            "SELECT profileId, name, maxAgeRating FROM profiles"
            " WHERE profileId = %s AND accountId = %s AND isActive = '1'",
            [profile_id, account_id],
        )
        f = cur.fetchone()
    return {'id': f[0], 'name': f[1], 'max_age': f[2]} if f else None


def crear_perfil(account_id, name, max_age):
    """RF-PER01 a 04 y RNF15."""
    name, max_age = validar(name, max_age)

    with transaction.atomic(), connection.cursor() as cur:
        # Bloquea la fila de la cuenta hasta el commit. Si llegan dos creaciones
        # a la vez, la segunda espera aquí y luego cuenta los perfiles ya con
        # el de la primera, así nunca se pasa del máximo del plan (RNF15).
        cur.execute('SELECT 1 FROM accounts WHERE accountId = %s FOR UPDATE', [account_id])

        cur.execute(
            'SELECT p.maxProfiles FROM subscriptions s JOIN plans p ON p.planId = s.planId'
            ' WHERE s.accountId = %s AND s.startsAt <= LOCALTIMESTAMP AND LOCALTIMESTAMP < s.endsAt',
            [account_id],
        )
        plan = cur.fetchone()
        if not plan:
            raise PerfilRechazado('Se requiere una suscripción vigente.', 403)
        max_perfiles = plan[0]

        cur.execute(
            "SELECT COUNT(*) FROM profiles WHERE accountId = %s AND isActive = '1'",
            [account_id],
        )
        activos = cur.fetchone()[0]
        if activos >= max_perfiles:
            raise PerfilRechazado(
                f'Su plan permite {max_perfiles} perfiles activos y ya tiene {activos}.', 409)

        try:
            with transaction.atomic():
                cur.execute(
                    'INSERT INTO profiles (accountId, name, maxAgeRating) VALUES (%s, %s, %s)'
                    ' RETURNING profileId',
                    [account_id, name, max_age],
                )
        except IntegrityError:
            # ux_profiles_name_ci: nombre repetido en la cuenta, sin importar mayúsculas.
            raise PerfilRechazado('Ya existe un perfil con ese nombre en la cuenta.', 409)
        return cur.fetchone()[0]


def editar_perfil(account_id, profile_id, name, max_age):
    """RF-PER07."""
    name, max_age = validar(name, max_age)
    try:
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute(
                "UPDATE profiles SET name = %s, maxAgeRating = %s"
                " WHERE profileId = %s AND accountId = %s AND isActive = '1'",
                [name, max_age, profile_id, account_id],
            )
            if cur.rowcount == 0:
                raise PerfilRechazado('Perfil no encontrado.', 404)
    except IntegrityError:
        raise PerfilRechazado('Ya existe un perfil con ese nombre en la cuenta.', 409)


def desactivar_perfil(account_id, profile_id):
    """RF-PER05: no se borra nada; su actividad en MongoDB queda intacta."""
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE profiles SET isActive = '0'"
            " WHERE profileId = %s AND accountId = %s AND isActive = '1'",
            [profile_id, account_id],
        )
        if cur.rowcount == 0:
            raise PerfilRechazado('Perfil no encontrado.', 404)
