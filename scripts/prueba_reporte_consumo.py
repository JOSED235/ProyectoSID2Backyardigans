"""Pruebas de reporte de consumo y exportación CSV (RF-ADM04/05).

Ejecutar:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_reporte_consumo.py"

Inserta únicamente sesiones temporales con IDs únicos y las elimina en finally.
"""
import csv
import io
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from django.conf import settings
from django.test import Client
from django.test.utils import setup_test_environment, teardown_test_environment
from django.db import connection

from cineconecta.mongo import db
from reports.services import reporte_consumo, formatear_minutos

if 'testserver' not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS.append('testserver')

print('--- Pruebas del reporte de consumo (RF-ADM04 y RF-ADM05) ---')

desde = date(2099, 7, 19)
hasta = date(2099, 7, 19)
url = '/reportes/consumo/'
params = {'desde': desde.isoformat(), 'hasta': hasta.isoformat()}
prefijo = 'test-reporte-' + uuid.uuid4().hex
ids = [prefijo + '-' + str(i) for i in range(5)]
perfil_prueba = (uuid.uuid4().int % (2**62)) + 1

with connection.cursor() as cur:
    cur.execute('SELECT planId, name FROM plans ORDER BY planId LIMIT 2')
    planes = cur.fetchall()

assert len(planes) >= 2, 'La prueba necesita al menos dos planes existentes en PostgreSQL.'
plan_a, plan_b = planes[0][0], planes[1][0]

filas_antes, sesiones_antes, segundos_antes = reporte_consumo(desde, hasta)

fecha_dentro = datetime(2099, 7, 19, 12, 0, tzinfo=timezone.utc)
fecha_fuera = datetime(2099, 7, 20, 12, 0, tzinfo=timezone.utc)

documentos = [
    {
        '_id': ids[0],
        'profileId': perfil_prueba,
        'startedAt': fecha_dentro,
        'planIdAtStart': plan_a,
        'contentType': 'MOVIE',
        'watchedSeconds': 120,
    },
    {
        '_id': ids[1],
        'profileId': perfil_prueba,
        'startedAt': fecha_dentro,
        'planIdAtStart': plan_a,
        'contentType': 'MOVIE',
        'watchedSeconds': 60,
    },
    {
        '_id': ids[2],
        'profileId': perfil_prueba,
        'startedAt': fecha_dentro,
        'planIdAtStart': plan_b,
        'contentType': 'SERIES',
        'watchedSeconds': 90,
    },
    {
        '_id': ids[3],
        'profileId': perfil_prueba,
        'startedAt': fecha_fuera,
        'planIdAtStart': plan_a,
        'contentType': 'MOVIE',
        'watchedSeconds': 999,
    },
    {
        '_id': ids[4],
        'profileId': perfil_prueba,
        'startedAt': fecha_dentro,
        'planIdAtStart': plan_a,
        'contentType': 'MOVIE',
        'watchedSeconds': 30,
    },
]

# Completar las sesiones temporales con los campos del esquema documental.
for documento in documentos:
    documento.update({
        'accountId': perfil_prueba,
        'subscriptionIdAtStart': 1 if documento['planIdAtStart'] == plan_a else 2,
        'contentId': prefijo + '-contenido-' + documento['contentType'],
        'episodeId': prefijo + '-episodio' if documento['contentType'] == 'SERIES' else None,
        'durationSeconds': 3600,
        'lastPositionSeconds': documento['watchedSeconds'],
        'lastEventAt': documento['startedAt'] + timedelta(seconds=documento['watchedSeconds']),
        'endedAt': documento['startedAt'] + timedelta(seconds=documento['watchedSeconds']),
        'state': 'ENDED',
        'completed': False,
    })

setup_test_environment()

try:
    db.viewing_sessions.insert_many(documentos)

    # 1. Acceso administrativo.
    invitado = Client()
    respuesta = invitado.get(url, params)
    assert respuesta.status_code == 403
    print('✔ 1. Acceso sin administrador bloqueado (403).')

    # 2. Formulario administrativo.
    admin = Client()
    sesion = admin.session
    sesion['admin_id'] = 'admin-prueba-temporal'
    sesion.save()
    admin.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key

    respuesta = admin.get(url)
    assert respuesta.status_code == 200
    print('✔ 2. Formulario accesible con sesión administrativa.')

    # 3. Fechas inválidas.
    respuesta = admin.get(url, {'desde': 'fecha-invalida', 'hasta': '2099-07-19'})
    assert respuesta.status_code == 200
    assert 'error' in respuesta.context

    respuesta = admin.get(url, {'desde': '2099-07-20', 'hasta': '2099-07-19'})
    assert respuesta.status_code == 200
    assert 'error' in respuesta.context
    print('✔ 3. Fechas inválidas y rangos invertidos controlados.')

    # 4. Agrupación por plan y tipo.
    filas, total_sesiones, total_segundos = reporte_consumo(desde, hasta)

    assert total_sesiones - sesiones_antes == 4
    assert total_segundos - segundos_antes == 300

    anteriores = {(f['plan_id'], f['tipo']): f for f in filas_antes}
    actuales = {(f['plan_id'], f['tipo']): f for f in filas}

    for clave, incremento_sesiones, incremento_segundos in [
        ((plan_a, 'MOVIE'), 3, 210),
        ((plan_b, 'SERIES'), 1, 90),
    ]:
        previo = anteriores.get(clave, {})
        actual = actuales.get(clave, {})
        assert actual.get('sesiones', 0) - previo.get('sesiones', 0) == incremento_sesiones
        assert actual.get('segundos', 0) - previo.get('segundos', 0) == incremento_segundos

    print('✔ 4. Agrupación por plan y tipo correcta.')

    # 5. Perfiles distintos por grupo.
    fila_pelicula = actuales[(plan_a, 'MOVIE')]
    fila_serie = actuales[(plan_b, 'SERIES')]

    assert fila_pelicula['sesiones'] - anteriores.get(
        (plan_a, 'MOVIE'), {}
    ).get('sesiones', 0) == 3

    assert fila_serie['sesiones'] - anteriores.get(
        (plan_b, 'SERIES'), {}
    ).get('sesiones', 0) == 1

    perfiles_antes_pelicula = anteriores.get(
        (plan_a, 'MOVIE'), {}
    ).get('perfiles_distintos', 0)

    perfiles_antes_serie = anteriores.get(
        (plan_b, 'SERIES'), {}
    ).get('perfiles_distintos', 0)

    assert fila_pelicula['perfiles_distintos'] - perfiles_antes_pelicula == 1
    assert fila_serie['perfiles_distintos'] - perfiles_antes_serie == 1

    print('✔ 5. Tres sesiones del mismo perfil cuentan como un perfil distinto por grupo.')

    # 6. Filtro de fechas.
    assert total_segundos - segundos_antes == 300
    print('✔ 6. Sesiones fuera del rango excluidas.')

    # 7. Minutos con dos decimales.
    assert formatear_minutos(90) == Decimal('1.50')
    assert formatear_minutos(120) == Decimal('2.00')
    assert formatear_minutos(1) == Decimal('0.02')
    print('✔ 7. Minutos calculados con Decimal y dos decimales.')

    # 8. Plan histórico.
    assert (plan_a, 'MOVIE') in actuales
    assert (plan_b, 'SERIES') in actuales

    assert fila_pelicula['segundos'] - anteriores.get(
        (plan_a, 'MOVIE'), {}
    ).get('segundos', 0) == 210

    assert fila_serie['segundos'] - anteriores.get(
        (plan_b, 'SERIES'), {}
    ).get('segundos', 0) == 90

    assert documentos[0]['profileId'] == documentos[2]['profileId']
    assert documentos[0]['planIdAtStart'] != documentos[2]['planIdAtStart']

    print('✔ 8. Un mismo perfil conserva consumos separados por plan histórico.')

    # 9. HTML.
    respuesta = admin.get(url, params)
    assert respuesta.status_code == 200
    assert respuesta.context['total_sesiones'] == total_sesiones
    assert respuesta.context['total_segundos'] == total_segundos
    assert respuesta.context['consultado'] is True
    assert b'Perfiles distintos' in respuesta.content
    print('✔ 9. HTML presenta sesiones, perfiles distintos y totales.')

    # 10. CSV.
    respuesta = admin.get(url, {**params, 'formato': 'csv'})
    assert respuesta.status_code == 200
    assert 'text/csv' in respuesta['Content-Type']

    lector = list(csv.reader(io.StringIO(respuesta.content.decode('utf-8-sig'))))

    assert lector[0] == [
        'planId', 'planName', 'contentType',
        'sesiones', 'perfilesDistintos',
        'watchedSeconds', 'minutosConsumidos'
    ]
    assert len(lector) == len(filas) + 2

    for fila_csv, fila in zip(lector[1:-1], filas):
        assert fila_csv[:3] == [str(fila['plan_id']), fila['plan'], fila['tipo']]
        assert int(fila_csv[3]) == fila['sesiones']
        assert int(fila_csv[4]) == fila['perfiles_distintos']
        assert int(fila_csv[5]) == fila['segundos']
        assert Decimal(fila_csv[6]) == fila['minutos']

    assert int(lector[-1][3]) == total_sesiones
    assert int(lector[-1][5]) == total_segundos
    print('✔ 10. CSV exportado correctamente.')

    print('\nTODAS LAS PRUEBAS DEL BLOQUE 5 PASARON.')

finally:
    resultado = db.viewing_sessions.delete_many({'_id': {'$in': ids}})
    print(f'Limpieza: {resultado.deleted_count} sesiones temporales eliminadas.')
    teardown_test_environment()