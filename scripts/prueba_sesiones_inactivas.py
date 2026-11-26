"""Pruebas aisladas de cierre por inactividad (RNF08).

Ejecutar:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_sesiones_inactivas.py"
"""

import uuid
from datetime import timedelta, timezone as dt_timezone

from django.conf import settings
from django.utils import timezone

from cineconecta.mongo import db
from viewing.services import cerrar_sesiones_inactivas

print('--- Pruebas de cierre por inactividad (RNF08) ---')

ahora = timezone.now()
minutos = settings.VIEWING_INACTIVITY_MINUTES
assert minutos > 0
antigua = ahora - timedelta(minutes=minutos + 5)
reciente = ahora - timedelta(minutes=max(1, minutos // 2))
prefijo = f'rnf08-test-{uuid.uuid4()}'
ids = [f'{prefijo}-{nombre}' for nombre in ('inactiva', 'pausada', 'reciente', 'anterior', 'nueva')]
perfil = (uuid.uuid4().int % (2**62)) + 1
contenido = f'{prefijo}-contenido'


def sesion(identificador, estado, fecha, posicion, vistos, episodio=None):
    return {
        '_id': identificador,
        'profileId': perfil,
        'accountId': perfil,
        'subscriptionIdAtStart': 1,
        'contentId': contenido,
        'episodeId': episodio,
        'contentType': 'SERIES' if episodio is not None else 'MOVIE',
        'planIdAtStart': 1,
        'startedAt': fecha - timedelta(minutes=1),
        'lastEventAt': fecha,
        'endedAt': None,
        'state': estado,
        'watchedSeconds': vistos,
        'lastPositionSeconds': posicion,
        'durationSeconds': 3600,
        'completed': False,
    }


try:
    db.viewing_sessions.insert_many([
        sesion(ids[0], 'PLAYING', antigua, 125, 100),
        sesion(ids[1], 'PAUSED', antigua, 220, 180),
        sesion(ids[2], 'PLAYING', reciente, 45, 40),
        sesion(ids[3], 'PLAYING', antigua, 300, 250, episodio='episodio-prueba'),
        sesion(ids[4], 'PLAYING', reciente, 500, 450, episodio='episodio-prueba'),
    ])
    db.viewing_progress.insert_one({
        '_id': f'{prefijo}-progreso',
        'profileId': perfil,
        'contentId': contenido,
        'episodeId': 'episodio-prueba',
        'lastSessionId': ids[4],
        'contentType': 'SERIES',
        'durationSeconds': 3600,
        'completedAt': None,
        'lastPositionSeconds': 500,
        'watchedSeconds': 450,
        'lastActivityAt': reciente,
        'completed': False,
    })

    progreso_antes = db.viewing_progress.find_one({'_id': f'{prefijo}-progreso'})

    simulacion = cerrar_sesiones_inactivas(aplicar=False, ahora=ahora, session_ids=ids)
    assert simulacion['simulacion'] is True
    assert simulacion['candidatas'] == 3
    assert db.viewing_sessions.find_one({'_id': ids[0]})['state'] == 'PLAYING'
    print('✔ 1. La simulación identifica sesiones inactivas sin cerrarlas.')

    resultado = cerrar_sesiones_inactivas(aplicar=True, ahora=ahora, session_ids=ids)
    assert resultado['simulacion'] is False
    assert resultado['cerradas'] == 3

    for identificador, posicion, vistos in [(ids[0], 125, 100), (ids[1], 220, 180), (ids[3], 300, 250)]:
        doc = db.viewing_sessions.find_one({'_id': identificador})
        assert doc['state'] == 'ENDED'
        assert doc['endedAt'] is not None
        fecha_cierre = doc['endedAt']
        if timezone.is_naive(fecha_cierre):
            fecha_cierre = timezone.make_aware(fecha_cierre, dt_timezone.utc)
        assert abs((fecha_cierre - ahora).total_seconds()) < 1
        assert doc['lastPositionSeconds'] == posicion
        assert doc['watchedSeconds'] == vistos
        assert doc['completed'] is False
    print('✔ 2. PLAYING y PAUSED inactivas se cierran conservando posición, tiempo y completed=False.')

    for identificador in (ids[2], ids[4]):
        doc = db.viewing_sessions.find_one({'_id': identificador})
        assert doc['state'] == 'PLAYING'
        assert doc['endedAt'] is None
    print('✔ 3. Las sesiones recientes permanecen abiertas.')

    progreso_despues = db.viewing_progress.find_one({'_id': f'{prefijo}-progreso'})
    assert progreso_despues == progreso_antes
    print('✔ 4. El progreso de una sesión más reciente no se sobrescribe.')

    segunda = cerrar_sesiones_inactivas(aplicar=True, ahora=ahora, session_ids=ids)
    assert segunda['cerradas'] == 0
    print('✔ 5. La segunda ejecución no vuelve a cerrar las sesiones.')

    print('\nTODAS LAS PRUEBAS RNF08 PASARON EXITOSAMENTE.')
finally:
    db.viewing_sessions.delete_many({'_id': {'$in': ids}})
    db.viewing_progress.delete_one({'_id': f'{prefijo}-progreso'})
    print('Limpieza: eliminados únicamente los documentos temporales RNF08.')
