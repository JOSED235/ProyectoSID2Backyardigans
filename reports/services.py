from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db import connection

from cineconecta.mongo import db
from subscriptions.services import _inicio_del_dia_utc


def formatear_minutos(segundos):
    minutos = Decimal(str(segundos)) / Decimal('60')
    return minutos.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def reporte_consumo(desde, hasta):
    # Días en hora de Colombia, igual que el informe de ingresos.
    inicio = _inicio_del_dia_utc(desde)
    fin = _inicio_del_dia_utc(hasta + timedelta(days=1))

    pipeline = [
        {'$match': {'startedAt': {'$gte': inicio, '$lt': fin}}},
        {'$group': {
            '_id': {'plan': '$planIdAtStart', 'tipo': '$contentType'},
            'sesiones': {'$sum': 1},
            'perfiles': {'$addToSet': '$profileId'},
            'segundos': {'$sum': {'$ifNull': ['$watchedSeconds', 0]}},
        }},
        {'$project': {
            'sesiones': 1,
            'perfilesDistintos': {'$size': '$perfiles'},
            'segundos': 1,
        }},
        {'$sort': {'_id.plan': 1, '_id.tipo': 1}},
    ]
    agrupados = list(db.viewing_sessions.aggregate(pipeline))

    with connection.cursor() as cursor:
        cursor.execute('SELECT planId, name FROM plans')
        nombres = dict(cursor.fetchall())

    filas = []
    for item in agrupados:
        plan_id = item['_id']['plan']
        segundos = item['segundos']
        filas.append({
            'plan_id': plan_id,
            'plan': nombres.get(plan_id, f'Plan {plan_id} (no disponible)'),
            'tipo': item['_id']['tipo'] or 'SIN_TIPO',
            'sesiones': item['sesiones'],
            'perfiles_distintos': item['perfilesDistintos'],
            'segundos': segundos,
            'minutos': formatear_minutos(segundos),
        })

    return filas, sum(f['sesiones'] for f in filas), sum(f['segundos'] for f in filas)
