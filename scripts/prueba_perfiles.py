"""Prueba de perfiles (RF-PER01 a 07, RNF15, RF-CUE06).

Ejecutar dentro de Docker, con los datos de 02_datos.sql:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_perfiles.py"

Usa a ana (plan Estándar: 3 perfiles, 2 activos, le queda 1 cupo).
Al final borra los perfiles de prueba, cuyo nombre empieza por "Prueba".
"""
import os
import threading
import time

import psycopg
from django.conf import settings
from django.db import connection, transaction
from django.test import Client

from accounts import perfiles

settings.ALLOWED_HOSTS.append('testserver')


def como_dueno(consulta, params=None):
    """Limpieza de datos de prueba. El usuario de la aplicación no puede borrar (RNF17),
    así que se usa el dueño de la base (PG_USER del .env)."""
    with psycopg.connect(host=os.environ['PG_HOST'], port=os.environ['PG_PORT'], dbname=os.environ['PG_DB'],
                         user=os.environ['PG_USER'], password=os.environ['PG_PASSWORD'], autocommit=True) as con:
        con.execute(consulta, params)


def sql(consulta, params=()):
    with connection.cursor() as cur:
        cur.execute(consulta, params)
        return cur.fetchall() if cur.description else None


def limpiar():
    como_dueno("DELETE FROM profiles WHERE name LIKE 'Prueba%'")


def id_cuenta(email):
    return sql('SELECT accountId FROM accounts WHERE email = %s', [email])[0][0]


limpiar()
ana = id_cuenta('ana@prueba.com')
perfil_diego = sql('SELECT p.profileId FROM profiles p JOIN accounts a ON a.accountId = p.accountId'
                   " WHERE a.email = 'diego@prueba.com' LIMIT 1")[0][0]
c = Client()

try:
    r = c.get('/cuenta/perfiles/')
    assert r.status_code == 302 and '/cuenta/login/' in r['Location']
    print('1. Sin sesión redirige al login.')

    assert c.post('/cuenta/login/', {'email': 'ana@prueba.com', 'password': 'clave12345'}).status_code == 302
    html = c.get('/cuenta/perfiles/').content.decode()
    assert 'Niños' in html and 'Tomás' not in html
    print('2. RF-PER06: se listan los activos de ana y no el inactivo (Tomás).')

    r = c.post('/cuenta/perfiles/', {'name': 'NIÑOS', 'max_age': 7})
    assert r.status_code == 409 and 'Ya existe un perfil con ese nombre' in r.content.decode()
    print('3. RF-PER02: nombre repetido (sin importar mayúsculas) da 409.')

    r = c.post('/cuenta/perfiles/', {'name': 'PruebaX', 'max_age': 5})
    assert r.status_code == 400
    print('4. Clasificación no permitida (5) da 400.')

    # RNF15: dos creaciones al mismo tiempo cuando queda un solo cupo.
    barrera = threading.Barrier(2)
    resultados = {}

    def solicitud(nombre):
        barrera.wait()
        inicio = time.time()
        try:
            with transaction.atomic():
                perfiles.crear_perfil(ana, nombre, 12)
                time.sleep(2)  # retiene el bloqueo para que se vea que la otra espera
            resultados[nombre] = 'creado'
        except perfiles.PerfilRechazado as e:
            resultados[nombre] = f'rechazado ({e.status}) tras esperar {time.time() - inicio:.1f} s'
        finally:
            connection.close()  # cada hilo usa su propia conexión

    hilos = [threading.Thread(target=solicitud, args=(n,)) for n in ('PruebaA', 'PruebaB')]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    activos = sql("SELECT COUNT(*) FROM profiles WHERE accountId = %s AND isActive = '1'", [ana])[0][0]
    assert sorted(resultados.values())[0] == 'creado' and activos == 3, (resultados, activos)
    print(f'5. RNF15: dos creaciones simultáneas con un cupo: {resultados}. Activos: {activos} de 3.')

    r = c.post('/cuenta/perfiles/', {'name': 'PruebaC', 'max_age': 7})
    assert r.status_code == 409 and 'permite 3' in r.content.decode()
    print('6. RF-PER04: con el plan lleno, crear otro da 409.')

    nuevo = sql("SELECT profileId FROM profiles WHERE accountId = %s AND name LIKE 'Prueba%%'", [ana])[0][0]
    assert c.post(f'/cuenta/perfiles/{nuevo}/editar/', {'name': 'niños', 'max_age': 7}).status_code == 409
    assert c.post(f'/cuenta/perfiles/{nuevo}/editar/', {'name': 'PruebaEditado', 'max_age': 16}).status_code == 302
    assert sql('SELECT name, maxAgeRating FROM profiles WHERE profileId = %s', [nuevo]) == [('PruebaEditado', 16)]
    print('7. RF-PER07: editar con nombre repetido da 409; editar bien guarda los cambios.')

    for accion in ('editar', 'desactivar', 'seleccionar'):
        assert c.post(f'/cuenta/perfiles/{perfil_diego}/{accion}/').status_code == 404
    print('8. RF-CUE06: editar, desactivar o seleccionar un perfil de otra cuenta da 404.')

    assert c.post(f'/cuenta/perfiles/{nuevo}/seleccionar/').status_code == 302
    assert c.session['profile_id'] == nuevo
    print('9. Seleccionar guarda el perfil en la sesión.')

    assert c.post(f'/cuenta/perfiles/{nuevo}/desactivar/').status_code == 302
    assert sql('SELECT isActive FROM profiles WHERE profileId = %s', [nuevo]) == [('0',)]
    assert 'profile_id' not in c.session and 'PruebaEditado' not in c.get('/cuenta/perfiles/').content.decode()
    print('10. RF-PER05: desactivar pone isActive = 0, no borra la fila y lo quita de la lista.')

    c.post('/cuenta/login/', {'email': 'carla@prueba.com', 'password': 'clave12345'})
    r = c.post('/cuenta/perfiles/', {'name': 'PruebaCarla', 'max_age': 0})
    assert r.status_code == 403 and 'suscripción vigente' in r.content.decode()
    print('11. RF-PER03: carla, sin suscripción vigente, recibe 403.')

    print('Todas las pruebas de perfiles pasaron.')
finally:
    limpiar()
