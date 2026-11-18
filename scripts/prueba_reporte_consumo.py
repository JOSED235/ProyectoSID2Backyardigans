"""Pruebas de reporte de consumo y exportación CSV (RF-ADM04/05).

Ejecutar:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_reporte_consumo.py"

Inserta únicamente sesiones temporales con IDs únicos y las elimina en finally.
"""
import csv
import io
import uuid
from datetime import date, datetime, timezone

from django.conf import settings
from django.test import Client
from django.test.utils import setup_test_environment, teardown_test_environment
from django.db import connection

from cineconecta.mongo import db
from reports.services import reporte_consumo

if 'testserver' not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS.append('testserver')

print('--- Pruebas del reporte de consumo (RF-ADM04 y RF-ADM05) ---')

# Fecha futura para aislar los datos de prueba del consumo real.
desde = date(2099, 7, 19)
hasta = date(2099, 7, 19)
url = '/reportes/consumo/'
params = {'desde': desde.isoformat(), 'hasta': hasta.isoformat()}
prefijo = 'test-reporte-' + uuid.uuid4().hex
ids = [prefijo + '-' + str(i) for i in range(4)]

with connection.cursor() as cur:
    cur.execute('SELECT planId, name FROM plans ORDER BY planId LIMIT 2')
    planes = cur.fetchall()
assert len(planes) >= 2, 'La prueba necesita al menos dos planes existentes en PostgreSQL.'
plan_a, plan_b = planes[0][0], planes[1][0]

# Capturamos la situación previa, sin borrar ni modificar sesiones existentes.
filas_antes, sesiones_antes, segundos_antes = reporte_consumo(desde, hasta)

fecha_dentro = datetime(2099, 7, 19, 12, 0, tzinfo=timezone.utc)
fecha_fuera = datetime(2099, 7, 20, 12, 0, tzinfo=timezone.utc)
documentos = [
    {'_id': ids[0], 'startedAt': fecha_dentro, 'planIdAtStart': plan_a, 'contentType': 'MOVIE', 'watchedSeconds': 120},
    {'_id': ids[1], 'startedAt': fecha_dentro, 'planIdAtStart': plan_a, 'contentType': 'MOVIE', 'watchedSeconds': 60},
    {'_id': ids[2], 'startedAt': fecha_dentro, 'planIdAtStart': plan_b, 'contentType': 'SERIES', 'watchedSeconds': 90},
    {'_id': ids[3], 'startedAt': fecha_fuera, 'planIdAtStart': plan_a, 'contentType': 'MOVIE', 'watchedSeconds': 999},
]

setup_test_environment()

try:
    db.viewing_sessions.insert_many(documentos)

    # 1. Un usuario sin sesión administrativa no puede ver el reporte.
    invitado = Client()
    respuesta = invitado.get(url, params)
    assert respuesta.status_code == 403, f'Se esperaba 403; llegó {respuesta.status_code}'
    print('✔ 1. Acceso sin administrador bloqueado (403).')

    # 2. El formulario inicial está disponible para una sesión administrativa.
    admin = Client()
    sesion = admin.session
    sesion['admin_id'] = 'admin-prueba-temporal'
    sesion.save()
    admin.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key
    respuesta = admin.get(url)
    assert respuesta.status_code == 200, f'Se esperaba 200; llegó {respuesta.status_code}'
    print('✔ 2. Formulario accesible con sesión administrativa.')

    # 3. Validación de fechas.
    respuesta = admin.get(url, {'desde': 'fecha-invalida', 'hasta': '2099-07-19'})
    assert respuesta.status_code == 200
    assert 'error' in respuesta.context, 'Se esperaba un mensaje de fecha inválida.'
    respuesta = admin.get(url, {'desde': '2099-07-20', 'hasta': '2099-07-19'})
    assert respuesta.status_code == 200
    assert 'error' in respuesta.context, 'Se esperaba un mensaje por rango invertido.'
    print('✔ 3. Fechas inválidas y rangos invertidos controlados.')

    # 4. Agrupación por plan y tipo, sin alterar las cifras previas.
    filas, total_sesiones, total_segundos = reporte_consumo(desde, hasta)
    assert total_sesiones - sesiones_antes == 3, (total_sesiones, sesiones_antes)
    assert total_segundos - segundos_antes == 270, (total_segundos, segundos_antes)
    anteriores = {(f['plan_id'], f['tipo']): f for f in filas_antes}
    actuales = {(f['plan_id'], f['tipo']): f for f in filas}
    for clave, incremento_sesiones, incremento_segundos in [
        ((plan_a, 'MOVIE'), 2, 180),
        ((plan_b, 'SERIES'), 1, 90),
    ]:
        previo = anteriores.get(clave, {})
        actual = actuales.get(clave, {})
        assert actual.get('sesiones', 0) - previo.get('sesiones', 0) == incremento_sesiones, clave
        assert actual.get('segundos', 0) - previo.get('segundos', 0) == incremento_segundos, clave
    print('✔ 4. Agrupación por plan y tipo; 3 sesiones y 270 segundos añadidos.')

    # 5. Filtro de fechas excluye la sesión del día siguiente.
    assert total_segundos - segundos_antes == 270, 'La sesión fuera de rango no debe sumar 999 segundos.'
    print('✔ 5. La sesión fuera del rango no se incluye.')

    # 6. HTML presenta los mismos totales que el servicio.
    respuesta = admin.get(url, params)
    assert respuesta.status_code == 200
    assert respuesta.context['total_sesiones'] == total_sesiones
    assert respuesta.context['total_segundos'] == total_segundos
    assert respuesta.context['consultado'] is True
    print('✔ 6. El reporte HTML presenta los totales calculados.')

    # 7. CSV coincide con los resultados de la consulta.
    respuesta = admin.get(url, {**params, 'formato': 'csv'})
    assert respuesta.status_code == 200
    assert 'text/csv' in respuesta['Content-Type']
    lector = list(csv.reader(io.StringIO(respuesta.content.decode('utf-8-sig'))))
    assert lector[0] == ['planId', 'planName', 'contentType', 'sesiones', 'watchedSeconds', 'minutosConsumidos']
    assert len(lector) == len(filas) + 2, (len(lector), len(filas))
    for fila_csv, fila in zip(lector[1:-1], filas):
        assert fila_csv[:3] == [str(fila['plan_id']), fila['plan'], fila['tipo']]
        assert int(fila_csv[3]) == fila['sesiones']
        assert int(fila_csv[4]) == fila['segundos']
        assert float(fila_csv[5]) == fila['minutos']
    assert int(lector[-1][3]) == total_sesiones
    assert int(lector[-1][4]) == total_segundos
    print('✔ 7. CSV exportado con filas y totales correctos.')

    print('\nTODAS LAS PRUEBAS DEL BLOQUE 5 PASARON.')
finally:
    resultado = db.viewing_sessions.delete_many({'_id': {'$in': ids}})
    print(f'Limpieza: {resultado.deleted_count} sesiones temporales eliminadas; datos previos conservados.')
    teardown_test_environment()
