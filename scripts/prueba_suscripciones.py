"""Prueba de punta a punta de la contratación y del informe de ingresos, por HTTP.

Necesita la base recién cargada (01 y 02) porque contrata Premium para elena:
  docker compose down -v && docker compose up -d --build
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_suscripciones.py"
"""
import csv
import io
import re
from datetime import date, timedelta

from django.conf import settings
from django.test import Client

settings.ALLOWED_HOSTS.append('testserver')


def mensajes(r):
    return re.findall(r'<p style="color: \w+;">(.*?)</p>', r.content.decode())


def contratar(c, plan_id, pago):
    r = c.post('/suscripcion/planes/', {'plan_id': plan_id, 'resultado_pago': pago}, follow=True)
    m = mensajes(r)
    print(f'  plan {plan_id}, pago {pago}: {m}')
    return m[0]


c = Client()
assert c.get('/suscripcion/planes/').status_code == 302, 'sin sesión debe redirigir al login'
assert c.post('/cuenta/login/', {'email': 'elena@prueba.com', 'password': 'clave12345'}).status_code == 302
html = c.get('/suscripcion/planes/').content.decode()
ids = {nombre: pid for pid, nombre in re.findall(r'value="(\d+)" id="plan\d+".*?<label for="plan\d+">(.*?)</label>', html, re.S)}
assert set(ids) == {'Básico', 'Estándar', 'Premium'}, ids

print('Contratación (elena: vencida, 4 perfiles activos)')
assert 'Desactive 3 perfil(es)' in contratar(c, ids['Básico'], 'aprobado')
assert 'pago fue rechazado' in contratar(c, ids['Premium'], 'rechazado')
assert 'quedó activa' in contratar(c, ids['Premium'], 'aprobado')
assert 'ya tiene una suscripción vigente' in contratar(c, ids['Premium'], 'aprobado')

print('Informe de ingresos')
a = Client()
assert a.get('/suscripcion/informes/ingresos/?desde=2026-01-01').status_code == 403, 'sin admin debe dar 403'
s = a.session
s['admin_id'] = 'prueba'  # mientras exista el login de administradores
s.save()
a.cookies[settings.SESSION_COOKIE_NAME] = s.session_key

hoy = date.today()
desde, hasta = (hoy - timedelta(days=1)).isoformat(), (hoy + timedelta(days=1)).isoformat()
r = a.get(f'/suscripcion/informes/ingresos/?desde={desde}&hasta={hasta}&formato=csv')
assert r['Content-Type'].startswith('text/csv')
filas = list(csv.reader(io.StringIO(r.content.decode())))
for f in filas:
    print('  ' + ','.join(f))
assert filas[0] == ['planId', 'planName', 'totalRecaudado', 'suscripcionesAdquiridas']
premium = next(f for f in filas if f[1] == 'Premium')
assert int(premium[3]) >= 1, 'la contratación de hoy debe aparecer en el informe'
assert all(re.fullmatch(r'\d+\.\d{2}', f[2]) for f in filas[1:]), 'totales con dos decimales'
assert 'AAAA-MM-DD' in a.get('/suscripcion/informes/ingresos/?desde=ayer').content.decode()

print('OK: todas las comprobaciones pasaron.')
