"""Prueba del historial de suscripciones y pagos (RF-CUE05, RF-CUE06).

Ejecutar dentro de Docker, con los datos de 02_datos.sql:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_historial.py"

No modifica datos.
"""
from django.conf import settings
from django.test import Client
from django.test.utils import setup_test_environment

settings.ALLOWED_HOSTS.append('testserver')
setup_test_environment()  # para poder leer response.context (los datos que recibe la plantilla)


def entrar(email):
    c = Client()
    assert c.post('/cuenta/login/', {'email': email, 'password': 'clave12345'}).status_code == 302
    return c


r = Client().get('/cuenta/historial/')
assert r.status_code == 302 and '/cuenta/login/' in r['Location']
print('1. Sin sesión redirige al login.')

r = entrar('ana@prueba.com').get('/cuenta/historial/')
filas = r.context['suscripciones']
assert [s['estado'] for s in filas] == ['VIGENTE', 'VENCIDA', 'VENCIDA'], filas
assert [s['plan'] for s in filas] == ['Estándar', 'Estándar', 'Básico']
assert all(s['inicio'] > t['inicio'] for s, t in zip(filas, filas[1:]))
assert all(s['pago_id'] and s['monto'] == s['precio'] and s['referencia'] for s in filas)
print('2. ana ve sus 3 suscripciones de la más reciente a la más antigua, la primera vigente,'
      ' cada una con su pago por el precio del plan.')

c = entrar('diego@prueba.com')
ids_diego = {s['id'] for s in c.get('/cuenta/historial/').context['suscripciones']}
ids_ana = {s['id'] for s in filas}
assert ids_diego and not ids_diego & ids_ana
assert c.get('/cuenta/historial/', {'account_id': filas[0]['id']}).context['suscripciones'][0]['id'] in ids_diego
print('3. RF-CUE06: diego solo ve las suyas, aunque mande otro account_id en la URL.')

assert entrar('carla@prueba.com').get('/cuenta/historial/').context['suscripciones'] == []
print('4. carla, sin suscripciones, ve la lista vacía.')

print('Todas las pruebas del historial pasaron.')
