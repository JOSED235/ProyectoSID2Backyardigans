"""Pruebas aisladas de conciliación RNF07; no acceden a bases de datos reales."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from viewing import services

PROFILE_ID = 987654321
BASE = datetime(2026, 11, 18, 12, tzinfo=timezone.utc)


class Resultado:
    def __init__(self, matched=0, modified=0, upserted=None):
        self.matched_count = matched
        self.modified_count = modified
        self.upserted_id = upserted


class CursorSimulado:
    def __init__(self, documentos):
        self.documentos = documentos

    def sort(self, criterios):
        for campo, direccion in reversed(criterios):
            self.documentos.sort(key=lambda d: d.get(campo) or datetime.min.replace(tzinfo=timezone.utc)
                                 if campo != '_id' else str(d.get(campo, '')), reverse=direccion == -1)
        return self.documentos


class ColeccionSimulada:
    def __init__(self, documentos=None):
        self.documentos = [dict(doc) for doc in (documentos or [])]
        self.escrituras = 0

    def find(self, filtro):
        return CursorSimulado([dict(d) for d in self.documentos if self._coincide(d, filtro)])

    def find_one(self, filtro):
        return next((dict(d) for d in self.documentos if self._coincide(d, filtro)), None)

    @staticmethod
    def _coincide(doc, filtro):
        return all(doc.get(k) == v for k, v in filtro.items())

    def update_one(self, filtro, cambio, upsert=False):
        for doc in self.documentos:
            if self._coincide(doc, filtro):
                antes = dict(doc)
                doc.update(cambio['$set'])
                self.escrituras += 1
                return Resultado(matched=1, modified=int(doc != antes))
        if upsert:
            nuevo = dict(filtro)
            nuevo.update(cambio['$set'])
            nuevo['_id'] = 'progreso-' + str(len(self.documentos) + 1)
            self.documentos.append(nuevo)
            self.escrituras += 1
            return Resultado(upserted=nuevo['_id'])
        return Resultado()


class BaseSimulada:
    def __init__(self, sesiones, progresos):
        self.viewing_sessions = ColeccionSimulada(sesiones)
        self.viewing_progress = ColeccionSimulada(progresos)


def sesion(identificador='sesion-1', contenido='contenido-1', momento=BASE,
           posicion=120, completado=False, episodio=None):
    return {
        '_id': identificador, 'profileId': PROFILE_ID, 'contentId': contenido,
        'episodeId': episodio, 'contentType': 'MOVIE', 'startedAt': momento,
        'lastEventAt': momento, 'lastPositionSeconds': posicion,
        'durationSeconds': 600, 'completed': completado,
        'completedAt': momento if completado else None,
    }


def progreso(identificador='progreso-1', contenido='contenido-1', momento=BASE,
             posicion=120, sesion_id='sesion-1', completado=False):
    return {
        '_id': identificador, 'profileId': PROFILE_ID, 'contentId': contenido,
        'episodeId': None, 'contentType': 'MOVIE',
        'lastPositionSeconds': posicion, 'durationSeconds': 600,
        'completed': completado, 'completedAt': momento if completado else None,
        'lastActivityAt': momento, 'lastSessionId': sesion_id,
    }


def conciliar(base, aplicar):
    with patch.object(services, 'db', base), \
         patch.object(services, 'asegurar_indices'), \
         patch.object(services, 'verificar_perfil'):
        return services.conciliar_progreso_perfil(PROFILE_ID, aplicar=aplicar)


def ejecutar():
    print('--- Pruebas RNF07: conciliación aislada ---')

    base = BaseSimulada([sesion()], [])
    resultado = conciliar(base, aplicar=True)
    assert resultado['faltantes'] == 1 and resultado['actualizados'] == 1
    assert base.viewing_progress.documentos[0]['lastPositionSeconds'] == 120
    print('✔ 1. Reconstruye progreso faltante.')

    base = BaseSimulada([sesion(posicion=250)], [progreso(posicion=80)])
    resultado = conciliar(base, aplicar=True)
    assert resultado['desactualizados'] == 1 and resultado['actualizados'] == 1
    assert base.viewing_progress.documentos[0]['lastPositionSeconds'] == 250
    print('✔ 2. Actualiza progreso desactualizado.')

    mas_reciente = BASE + timedelta(minutes=5)
    base = BaseSimulada([sesion()], [progreso(momento=mas_reciente, posicion=300)])
    resultado = conciliar(base, aplicar=True)
    assert resultado['omitidos_por_fecha'] == 1 and resultado['actualizados'] == 0
    assert base.viewing_progress.documentos[0]['lastPositionSeconds'] == 300
    print('✔ 3. Conserva progreso más reciente.')

    base = BaseSimulada([sesion()], [])
    resultado = conciliar(base, aplicar=False)
    assert resultado['simulacion'] is True and resultado['faltantes'] == 1
    assert base.viewing_progress.documentos == [] and base.viewing_progress.escrituras == 0
    print('✔ 4. Modo simulación no escribe.')

    base = BaseSimulada([sesion(), sesion('sesion-2', 'contenido-2', BASE + timedelta(minutes=1))], [])
    historial_antes = [dict(d) for d in base.viewing_sessions.documentos]
    conciliar(base, aplicar=True)
    assert base.viewing_sessions.documentos == historial_antes
    assert base.viewing_sessions.escrituras == 0
    print('✔ 5. Conserva íntegramente el historial.')

    base = BaseSimulada([sesion()], [])
    conciliar(base, aplicar=True)
    resultado = conciliar(base, aplicar=True)
    assert resultado['sin_cambios'] == 1 and resultado['actualizados'] == 0
    assert len(base.viewing_progress.documentos) == 1
    print('✔ 6. Repetir la conciliación no genera duplicados.')
    print('\nTODAS LAS PRUEBAS RNF07 PASARON.')
    print('Solo se utilizaron colecciones simuladas en memoria.')


if __name__ == '__main__':
    ejecutar()
