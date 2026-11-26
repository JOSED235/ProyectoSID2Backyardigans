"""Prueba del registro y el login de clientes (RF-CUE01 a 04).

Ejecutar dentro de Docker, con los datos de 02_datos.sql:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_registro.py"

Al final borra la cuenta de prueba (prueba.registro@prueba.com).
"""
import os

import psycopg
from django.conf import settings
from django.db import connection
from django.test import Client

settings.ALLOWED_HOSTS.append('testserver')


def como_dueno(consulta, params=None):
    """Limpieza de datos de prueba. El usuario de la aplicación no puede borrar (RNF17),
    así que se usa el dueño de la base (PG_USER del .env)."""
    with psycopg.connect(host=os.environ['PG_HOST'], port=os.environ['PG_PORT'], dbname=os.environ['PG_DB'],
                         user=os.environ['PG_USER'], password=os.environ['PG_PASSWORD'], autocommit=True) as con:
        con.execute(consulta, params)


CORREO = 'prueba.registro@prueba.com'


def limpiar():
    como_dueno('DELETE FROM accounts WHERE LOWER(email) = %s', [CORREO])


def registrar(**campos):
    datos = {'full_name': 'Persona Prueba', 'email': CORREO, 'password': 'segura123'}
    datos.update(campos)
    return Client().post('/cuenta/registro/', datos)


limpiar()
try:
    assert registrar(full_name='').status_code == 400
    assert registrar(full_name='x' * 151).status_code == 400
    assert registrar(email='sin-arroba').status_code == 400
    assert registrar(password='corta').status_code == 400
    print('1. RF-CUE01: nombre vacío o largo, correo mal escrito y contraseña corta dan 400.')

    r = registrar(email='ANA@prueba.com')
    assert r.status_code == 409 and 'El correo ya está registrado' in r.content.decode()
    print('2. RF-CUE02: un correo existente con otras mayúsculas da 409.')

    c = Client()
    r = c.post('/cuenta/registro/', {'full_name': 'Persona Prueba', 'email': CORREO.upper(), 'password': 'segura123'})
    assert r.status_code == 302 and c.session.get('account_id')
    print('3. RF-CUE01: registro correcto, queda con la sesión iniciada.')

    with connection.cursor() as cur:
        cur.execute('SELECT email, passwordHash FROM accounts WHERE accountId = %s', [c.session['account_id']])
        email, password_hash = cur.fetchone()
    assert email == CORREO and password_hash.startswith('$2b$12$') and 'segura123' not in password_hash
    print('4. RF-CUE03: el correo se guarda en minúscula y la contraseña solo como hash bcrypt de costo 12.')

    r = Client().post('/cuenta/login/', {'email': CORREO, 'password': 'otraclave'})
    assert r.status_code == 401 and 'Credenciales inválidas' in r.content.decode()
    assert Client().post('/cuenta/login/', {'email': CORREO, 'password': 'segura123'}).status_code == 302
    print('5. RF-CUE04: con la contraseña equivocada da 401; con la correcta entra.')

    print('Todas las pruebas de registro pasaron.')
finally:
    limpiar()
