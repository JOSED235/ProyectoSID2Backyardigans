"""Pruebas RNF08: respuestas HTTP 503 ante fallos simulados de bases de datos.

Ejecutar:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_fallos_bd.py"

No detiene servicios ni escribe en PostgreSQL o MongoDB.
"""
from unittest.mock import patch

from django.conf import settings
from django.db import DatabaseError
from django.test import Client
from django.contrib.sessions.backends.signed_cookies import SessionStore
from pymongo.errors import ConnectionFailure

settings.ALLOWED_HOSTS.append('testserver') if 'testserver' not in settings.ALLOWED_HOSTS else None

cliente = Client()
sesion = SessionStore()
sesion['account_id'] = 1
sesion['account_name'] = 'Prueba RNF08'
sesion.save()
cliente.cookies[settings.SESSION_COOKIE_NAME] = sesion.session_key

mensaje = 'El servicio no está disponible temporalmente. Inténtelo más tarde.'

print('--- Pruebas RNF08: fallos simulados de bases de datos ---')

with patch('viewing.services.listar_perfiles_activos', side_effect=DatabaseError('PG_TEST_SECRETO')):
    respuesta = cliente.get('/ver/mi-lista/', HTTP_ACCEPT='application/json')
assert respuesta.status_code == 503, f'PostgreSQL: esperado 503, obtenido {respuesta.status_code}'
assert respuesta.json() == {'error': mensaje}
assert 'PG_TEST_SECRETO' not in respuesta.content.decode()
print('✔ 1. Fallo PostgreSQL: HTTP 503 y JSON sin detalles internos.')

with patch('viewing.services.listar_perfiles_activos', side_effect=DatabaseError('PG_TEST_SECRETO')):
    respuesta = cliente.get('/ver/mi-lista/')
assert respuesta.status_code == 503
assert mensaje in respuesta.content.decode()
assert 'PG_TEST_SECRETO' not in respuesta.content.decode()
print('✔ 2. Fallo PostgreSQL: HTML/texto con mensaje controlado.')

with patch('viewing.services.listar_perfiles_activos', return_value=[{'id': 3, 'name': 'Ana', 'max_age_rating': 18}]):
    with patch('viewing.services.obtener_mi_lista', side_effect=ConnectionFailure('MONGO_TEST_SECRETO')):
        respuesta = cliente.get('/ver/mi-lista/?perfil_id=3', HTTP_ACCEPT='application/json')
assert respuesta.status_code == 503
assert respuesta.json() == {'error': mensaje}
assert 'MONGO_TEST_SECRETO' not in respuesta.content.decode()
print('✔ 3. Fallo MongoDB: HTTP 503 y JSON sin detalles internos.')

with patch('viewing.services.listar_perfiles_activos', return_value=[{'id': 3, 'name': 'Ana', 'max_age_rating': 18}]):
    with patch('viewing.services.obtener_mi_lista', side_effect=ConnectionFailure('MONGO_TEST_SECRETO')):
        respuesta = cliente.get('/ver/mi-lista/?perfil_id=3')
assert respuesta.status_code == 503
assert mensaje in respuesta.content.decode()
assert 'MONGO_TEST_SECRETO' not in respuesta.content.decode()
print('✔ 4. Fallo MongoDB: HTML/texto con mensaje controlado.')

with patch('viewing.services.listar_perfiles_activos', side_effect=ConnectionFailure('MONGO_TEST_SECRETO')):
    respuesta = cliente.get('/ver/continuar-viendo/?formato=json')
assert respuesta.status_code == 503
assert respuesta.json() == {'error': mensaje}
print('✔ 5. Continuar viendo: HTTP 503 ante fallo simulado.')

print('\nTODAS LAS PRUEBAS RNF08 PASARON.')
print('No se insertaron, modificaron ni eliminaron documentos de las bases de datos.')
