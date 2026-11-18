import uuid
from datetime import datetime, time, timezone as dt_timezone

from django.db import IntegrityError, connection, transaction
from django.utils import timezone


class ContratacionRechazada(Exception):
    """La contratación no cumple una regla del negocio. No se registró nada."""


def listar_planes():
    with connection.cursor() as cur:
        cur.execute('SELECT planId, name, price, maxProfiles FROM plans ORDER BY price')
        return [
            {'id': r[0], 'nombre': r[1], 'precio': r[2], 'max_perfiles': r[3]}
            for r in cur.fetchall()
        ]


def suscripcion_vigente(account_id):
    """Suscripción con inicio <= ahora < fin (RF-SUS07), o None."""
    with connection.cursor() as cur:
        cur.execute(
            'SELECT s.subscriptionId, p.name, p.maxProfiles, s.startsAt, s.endsAt'
            ' FROM subscriptions s JOIN plans p ON p.planId = s.planId'
            ' WHERE s.accountId = %s AND s.startsAt <= LOCALTIMESTAMP AND LOCALTIMESTAMP < s.endsAt',
            [account_id],
        )
        r = cur.fetchone()
    if r is None:
        return None
    return {'id': r[0], 'plan': r[1], 'max_perfiles': r[2], 'inicio': r[3], 'fin': r[4]}


def contratar(account_id, plan_id, pago_aprobado):
    """Registra suscripción y pago en una sola transacción (RF-SUS02 a 10, RNF04, RNF05).

    Devuelve el id de la suscripción creada o lanza ContratacionRechazada.
    """
    # El pago es simulado: si se rechaza no se escribe nada (RF-SUS10).
    if not pago_aprobado:
        raise ContratacionRechazada('El pago fue rechazado. No se registró ninguna suscripción.')

    try:
        with transaction.atomic(), connection.cursor() as cur:
            # Bloquea la fila de la cuenta hasta el commit. Una segunda contratación
            # (o creación de perfil) de la misma cuenta espera aquí y después ve
            # la suscripción que esta transacción acaba de crear.
            cur.execute('SELECT 1 FROM accounts WHERE accountId = %s FOR UPDATE', [account_id])
            if cur.fetchone() is None:
                raise ContratacionRechazada('La cuenta no existe.')

            # endsAt > ahora cubre la vigente y cualquiera que empiece después,
            # así una transacción que esperó el bloqueo no crea un periodo superpuesto.
            cur.execute(
                'SELECT 1 FROM subscriptions WHERE accountId = %s AND endsAt > LOCALTIMESTAMP',
                [account_id],
            )
            if cur.fetchone():
                raise ContratacionRechazada('La cuenta ya tiene una suscripción vigente.')

            cur.execute('SELECT name, price, maxProfiles FROM plans WHERE planId = %s', [plan_id])
            plan = cur.fetchone()
            if plan is None:
                raise ContratacionRechazada('El plan no existe.')
            nombre, precio, max_perfiles = plan

            cur.execute(
                "SELECT COUNT(*) FROM profiles WHERE accountId = %s AND isActive = '1'",
                [account_id],
            )
            activos = cur.fetchone()[0]
            if activos > max_perfiles:
                sobran = activos - max_perfiles
                raise ContratacionRechazada(
                    f'El plan {nombre} admite {max_perfiles} perfil(es) y la cuenta tiene {activos} activos. '
                    f'Desactive {sobran} perfil(es) antes de contratarlo.'
                )

            # Inicio = ahora, fin = inicio + 30 días (RF-SUS06). LOCALTIMESTAMP está en UTC
            # porque Django pone la sesión en UTC (USE_TZ = True).
            cur.execute(
                'INSERT INTO subscriptions (accountId, planId, startsAt, endsAt)'
                " VALUES (%s, %s, LOCALTIMESTAMP, LOCALTIMESTAMP + interval '30 days')"
                ' RETURNING subscriptionId',
                [account_id, plan_id],
            )
            subscription_id = cur.fetchone()[0]

            cur.execute(
                'INSERT INTO payments (subscriptionId, paidAt, amount, reference)'
                ' VALUES (%s, LOCALTIMESTAMP, %s, %s)',
                [subscription_id, precio, f'SIM-{uuid.uuid4()}'],
            )
    except IntegrityError as e:
        # ex_subs_no_overlap solo salta si algo se saltó el bloqueo de la cuenta.
        if getattr(getattr(e.__cause__, 'diag', None), 'constraint_name', None) == 'ex_subs_no_overlap':
            raise ContratacionRechazada('La cuenta ya tiene una suscripción vigente.') from e
        raise

    return subscription_id


def _inicio_del_dia_utc(dia):
    """Medianoche del día en la zona de la aplicación (America/Bogota), en UTC sin zona como paidAt."""
    return timezone.make_aware(datetime.combine(dia, time.min)).astimezone(dt_timezone.utc).replace(tzinfo=None)


def informe_ingresos(desde, hasta=None):
    """Ingresos por plan (RF-ADM03): pagos desde el día desde (incluido) hasta el día hasta (excluido).

    Los días se toman en hora de Colombia. Sin hasta no hay límite superior.
    Incluye los planes sin pagos en el periodo.
    """
    filtro = 'pa.paidAt >= %s'
    params = [_inicio_del_dia_utc(desde)]
    if hasta is not None:
        filtro += ' AND pa.paidAt < %s'
        params.append(_inicio_del_dia_utc(hasta))
    with connection.cursor() as cur:
        # Agrega los pagos antes de unir con plans para que el filtro use ix_payments_paidat.
        cur.execute(
            'SELECT pl.planId, pl.name, COALESCE(t.total, 0)::numeric(12,2), COALESCE(t.cantidad, 0)'
            ' FROM plans pl LEFT JOIN ('
            '   SELECT s.planId, SUM(pa.amount) AS total, COUNT(*) AS cantidad'
            '   FROM payments pa JOIN subscriptions s ON s.subscriptionId = pa.subscriptionId'
            f'  WHERE {filtro}'
            '   GROUP BY s.planId'
            ' ) t ON t.planId = pl.planId'
            ' ORDER BY pl.price',
            params,
        )
        filas = [
            {'plan_id': r[0], 'plan': r[1], 'total': r[2], 'suscripciones': r[3]}
            for r in cur.fetchall()
        ]
    return filas, sum(f['total'] for f in filas)
