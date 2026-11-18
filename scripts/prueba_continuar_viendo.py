"""Pruebas aisladas de Continuar viendo (RF-VIS08, RF-VIS11).

Ejecutar:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_continuar_viendo.py"

Requiere datos de ejemplo de PostgreSQL y MongoDB. Crea copias temporales de
contenidos publicados y elimina exclusivamente sus propios documentos.
"""
import copy
import json
import uuid
from datetime import timedelta

from django.conf import settings
from django.test import Client
from django.utils import timezone

from cineconecta.mongo import db
from viewing import services

if 'testserver' not in settings.ALLOWED_HOSTS:
    settings.ALLOWED_HOSTS.append('testserver')

PROFILE_ID = 3  # Ana, según los datos de ejemplo
BASE_CONTENT_ID = 'c1000000-0000-0000-0000-000000000001'

base = db.contents.find_one({'_id': BASE_CONTENT_ID, 'status': 'PUBLISHED'})
assert base is not None, 'Falta la película publicada de ejemplo en MongoDB.'
assert base.get('type') != 'SERIES', 'Se necesita una película de ejemplo, no una serie.'

ids = [str(uuid.uuid4()), str(uuid.uuid4())]
session_ids = []

client = Client()
login = client.post('/cuenta/login/', {
    'email': 'ana@prueba.com', 'password': 'clave12345'
})
assert login.status_code == 302 and client.session.get('account_id'), 'No se pudo iniciar sesión con Ana.'


def iniciar(content_id):
    response = client.post('/ver/reproducir/iniciar/', {
        'perfil_id': PROFILE_ID, 'content_id': content_id,
    }, HTTP_ACCEPT='application/json')
    assert response.status_code == 201, f'Inicio: HTTP {response.status_code}, {response.content!r}'
    data = response.json()
    session_ids.append(data['session_id'])
    return data


def pendientes():
    return services.obtener_continuar_viendo(PROFILE_ID, client.session['account_id'])


print('--- Pruebas de Continuar viendo (RF-VIS08 y RF-VIS11) ---')
try:
    for index, content_id in enumerate(ids, start=1):
        doc = copy.deepcopy(base)
        doc['_id'] = content_id
        doc['title'] = f'Prueba Continuar Viendo {index}'
        doc['status'] = 'PUBLISHED'
        db.contents.insert_one(doc)

    # La vista requiere autenticación y renderiza con sesión válida.
    anon = Client()
    assert anon.get('/ver/continuar-viendo/').status_code == 302
    page = client.get(f'/ver/continuar-viendo/?perfil_id={PROFILE_ID}')
    assert page.status_code == 200, f'Vista: HTTP {page.status_code}'
    assert 'Continuar viendo' in page.content.decode('utf-8')
    print('✔ 1. Vista protegida y plantilla HTML accesible.')

    primera = iniciar(ids[0])
    assert primera['last_position_seconds'] == 0
    pausa = client.post('/ver/control/', {
        'session_id': primera['session_id'], 'control': 'PAUSE',
        'simulated_seconds': 30,
    }, HTTP_ACCEPT='application/json')
    assert pausa.status_code == 200
    assert pausa.json()['currentPositionSeconds'] == 30
    assert any(item['contentId'] == ids[0] for item in pendientes())
    print('✔ 2. Reproducción parcial aparece en Continuar viendo.')

    segunda = iniciar(ids[1])
    pausa2 = client.post('/ver/control/', {
        'session_id': segunda['session_id'], 'control': 'PAUSE',
        'simulated_seconds': 15,
    }, HTTP_ACCEPT='application/json')
    assert pausa2.status_code == 200
    # Fechas deterministas para no depender de la velocidad del equipo.
    ahora = timezone.now()
    db.viewing_progress.update_one(
        {'profileId': PROFILE_ID, 'contentId': ids[0]},
        {'$set': {'lastActivityAt': ahora - timedelta(minutes=10)}}
    )
    db.viewing_progress.update_one(
        {'profileId': PROFILE_ID, 'contentId': ids[1]},
        {'$set': {'lastActivityAt': ahora}}
    )
    filtrados = [item for item in pendientes() if item['contentId'] in ids]
    assert [item['contentId'] for item in filtrados] == [ids[1], ids[0]]
    print('✔ 3. Contenidos pendientes ordenados por última actividad.')

    reanudada = iniciar(ids[0])
    assert reanudada['last_position_seconds'] == 30, reanudada
    assert reanudada['session_id'] != primera['session_id']
    assert db.viewing_sessions.find_one({'_id': primera['session_id']}) is not None
    assert db.viewing_progress.count_documents({
        'profileId': PROFILE_ID, 'contentId': ids[0]
    }) == 1
    print('✔ 4. Reanuda en el segundo 30 y conserva la sesión anterior.')

    db.viewing_progress.update_one(
        {'profileId': PROFILE_ID, 'contentId': ids[1]},
        {'$set': {'completed': True, 'completedAt': timezone.now()}}
    )
    assert ids[1] not in [item['contentId'] for item in pendientes()]
    print('✔ 5. Contenido completado no aparece en Continuar viendo.')

    db.contents.update_one({'_id': ids[0]}, {'$set': {'status': 'RETIRED'}})
    assert ids[0] not in [item['contentId'] for item in pendientes()]
    before = db.viewing_sessions.count_documents({'contentId': ids[0], 'profileId': PROFILE_ID})
    rechazo = client.post('/ver/reproducir/iniciar/', {
        'perfil_id': PROFILE_ID, 'content_id': ids[0],
    }, HTTP_ACCEPT='application/json')
    assert rechazo.status_code == 409, f'Esperado 409, recibido {rechazo.status_code}'
    assert 'Contenido retirado' in rechazo.content.decode('utf-8')
    assert db.viewing_sessions.count_documents({'contentId': ids[0], 'profileId': PROFILE_ID}) == before
    assert db.viewing_sessions.find_one({'_id': primera['session_id']}) is not None
    print('✔ 6. Retirados ocultos; reproducción rechazada con HTTP 409 sin borrar historial.')

    api = client.get(f'/ver/continuar-viendo/?perfil_id={PROFILE_ID}&formato=json')
    assert api.status_code == 200, f'API: HTTP {api.status_code}'
    assert isinstance(api.json().get('items'), list)
    print('✔ 7. API JSON de Continuar viendo responde correctamente.')

    print('\nTODAS LAS PRUEBAS DEL BLOQUE 4 PASARON.')
finally:
    # No eliminar por perfil: solo las piezas y sesiones únicas de este script.
    if session_ids:
        db.viewing_sessions.delete_many({'_id': {'$in': session_ids}})
    db.viewing_progress.delete_many({'profileId': PROFILE_ID, 'contentId': {'$in': ids}})
    db.contents.delete_many({'_id': {'$in': ids}})
    print('Limpieza: eliminados únicamente los documentos temporales de esta prueba.')
