"""Prueba automatizada de Reproducción Simulada, Sesiones y Progreso (RF-VIS05, RF-VIS06, RF-VIS07, RF-VIS09, RF-VIS10).

Comprueba:
1. Integración obligatoria con autorización multibase: rechazos no crean sesiones.
2. Inicio de reproducción simulada (estado inicial PLAYING, documento en viewing_sessions y viewing_progress).
3. Máquina de estados (START, PAUSE, SEEK, END) y rechazo de transiciones inválidas con HTTP 409.
4. Exclusión de saltos SEEK en el cálculo de watchedSeconds (RF-VIS07).
5. Actualización correcta de lastPositionSeconds.
6. Detección de completado al alcanzar el 90 % o con control END (RF-VIS09).
7. Prohibición de modificar sesiones finalizadas (HTTP 409).
8. Conservación de sesiones históricas: nueva reproducción genera un nuevo documento inmutable en viewing_sessions sin sobrescribir el anterior (RF-VIS10).
9. Mantenimiento de un único documento de estado por pieza en viewing_progress (RF-VIS10).
10. Renderizado correcto de la interfaz HTML del reproductor.

Ejecutar dentro de Docker:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_reproduccion.py"
"""
import json
from django.conf import settings
from django.test import Client
from cineconecta.mongo import db

settings.ALLOWED_HOSTS.append('testserver')

print("--- Iniciando pruebas de Reproducción Simulada (RF-VIS05 a RF-VIS10) ---")

perfiles_prueba = [2, 3, 4]  # Niños (2), Ana (3), Bruno (4)

cid_pelicula_familiar = "c1000000-0000-0000-0000-000000000001"  # 95 min = 5700 seg, 7+
cid_pelicula_adulta = "c1000000-0000-0000-0000-000000000002"    # 105 min = 6300 seg, 18+

# Limpieza previa exclusiva del contenido de prueba para el perfil de Ana
db.viewing_progress.delete_many({"profileId": 3, "contentId": cid_pelicula_familiar})
# Sesiones que dejó una corrida anterior interrumpida; las históricas de la semilla se conservan.
db.viewing_sessions.delete_many({"profileId": 3, "contentId": cid_pelicula_familiar,
                                 "_id": {"$not": {"$regex": "^historica-"}}})

# 1. Integración con autorización: rechazos no generan sesiones
c_bruno = Client()
assert c_bruno.post('/cuenta/login/', {'email': 'bruno@prueba.com', 'password': 'clave12345'}).status_code == 302
r_rechazo = c_bruno.post('/ver/reproducir/iniciar/', {
    'perfil_id': 4,
    'content_id': cid_pelicula_familiar,
}, HTTP_ACCEPT='application/json')
assert r_rechazo.status_code == 403, f"Esperado 403, obtenido {r_rechazo.status_code}"
assert db.viewing_sessions.count_documents({"profileId": 4}) == 0, "No debe crearse sesión tras rechazo"
assert db.viewing_progress.count_documents({"profileId": 4}) == 0, "No debe crearse progreso tras rechazo"
print("✔ 1. Integración: Reproducción denegada (suscripción vencida) no generó ninguna sesión.")

# Sesión de Ana (vigente, perfil Ana id=3)
c_ana = Client()
assert c_ana.post('/cuenta/login/', {'email': 'ana@prueba.com', 'password': 'clave12345'}).status_code == 302

# 2. Iniciar reproducción válida de película
r_inicio = c_ana.post('/ver/reproducir/iniciar/', {
    'perfil_id': 3,
    'content_id': cid_pelicula_familiar,
}, HTTP_ACCEPT='application/json')
assert r_inicio.status_code == 201, f"Esperado 201 al iniciar, obtenido {r_inicio.status_code}"
data_s1 = json.loads(r_inicio.content.decode('utf-8'))
s1_id = data_s1['session_id']
assert data_s1['state'] == 'PLAYING'
assert data_s1['last_position_seconds'] == 0
assert data_s1['watched_seconds'] == 0
assert data_s1['duration_seconds'] == 5700
assert data_s1['completed'] is False

# Verificar persistencia en MongoDB
doc_s1 = db.viewing_sessions.find_one({"_id": s1_id})
assert doc_s1 is not None
assert doc_s1['planIdAtStart'] == 2  # Plan Estándar
assert doc_s1['state'] == 'PLAYING'
doc_p1 = db.viewing_progress.find_one({"profileId": 3, "contentId": cid_pelicula_familiar})
assert doc_p1 is not None
assert doc_p1['lastSessionId'] == s1_id
print("✔ 2. RF-VIS05/06: Sesión creada en estado PLAYING con planIdAtStart y registrada en viewing_sessions y viewing_progress.")

# 3. Transición inválida: START cuando ya está PLAYING -> HTTP 409
r_start_invalido = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'START',
}, HTTP_ACCEPT='application/json')
assert r_start_invalido.status_code == 409, f"Esperado 409 para START duplicado, obtenido {r_start_invalido.status_code}"
assert "ya se encuentra" in r_start_invalido.content.decode('utf-8')
print("✔ 3. RF-VIS05: START sobre sesión en PLAYING rechazado con HTTP 409.")

# 4. Control PAUSE simulando 20 segundos de reproducción real
r_pause = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'PAUSE',
    'simulated_seconds': 20,
}, HTTP_ACCEPT='application/json')
assert r_pause.status_code == 200
data_p = json.loads(r_pause.content.decode('utf-8'))
assert data_p['state'] == 'PAUSED'
assert data_p['watchedSeconds'] == 20
assert data_p['currentPositionSeconds'] == 20
print("✔ 4. RF-VIS05/07: PAUSE acumuló 20s de tiempo real (watchedSeconds=20, position=20).")

# 5. Transición inválida: PAUSE cuando ya está PAUSED -> HTTP 409
r_pause_invalido = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'PAUSE',
}, HTTP_ACCEPT='application/json')
assert r_pause_invalido.status_code == 409
assert "ya se encuentra pausada" in r_pause_invalido.content.decode('utf-8')
print("✔ 5. RF-VIS05: PAUSE sobre sesión ya pausada rechazado con HTTP 409.")

# 6. RF-VIS07: Control SEEK a segundo 600 mientras está pausado (el salto no suma a watchedSeconds)
r_seek = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'SEEK',
    'seek_seconds': 600,
}, HTTP_ACCEPT='application/json')
assert r_seek.status_code == 200
data_seek = json.loads(r_seek.content.decode('utf-8'))
assert data_seek['currentPositionSeconds'] == 600
assert data_seek['watchedSeconds'] == 20, f"El salto no debe sumar tiempo, obtenido: {data_seek['watchedSeconds']}"
print("✔ 6. RF-VIS07: Control SEEK cambió posición a 600s sin alterar watchedSeconds (permanece en 20s).")

# 7. Reanudar (START), reproducir 30 segundos más y pausar
r_start = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'START',
}, HTTP_ACCEPT='application/json')
assert r_start.status_code == 200
r_pause2 = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'PAUSE',
    'simulated_seconds': 30,
}, HTTP_ACCEPT='application/json')
assert r_pause2.status_code == 200
data_p2 = json.loads(r_pause2.content.decode('utf-8'))
assert data_p2['watchedSeconds'] == 50   # 20 + 30
assert data_p2['currentPositionSeconds'] == 630  # 600 + 30
assert data_p2['completed'] is False
print("✔ 7. RF-VIS07: Reanudación y reproducción acumulan correctamente (watchedSeconds=50, position=630).")

# 8. RF-VIS09: Avanzar al 91 % de la duración (duración: 5700s, 91 % = 5187s -> saltar a 5200s)
r_seek_90 = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'SEEK',
    'seek_seconds': 5200,
}, HTTP_ACCEPT='application/json')
assert r_seek_90.status_code == 200
data_seek_90 = json.loads(r_seek_90.content.decode('utf-8'))
assert data_seek_90['currentPositionSeconds'] == 5200
assert data_seek_90['completed'] is True, "Al superar el 90% debe marcar completed=True"

# Verificar en viewing_progress
doc_prog_90 = db.viewing_progress.find_one({"profileId": 3, "contentId": cid_pelicula_familiar})
assert doc_prog_90['completed'] is True
assert doc_prog_90['completedAt'] is not None
print("✔ 8. RF-VIS09: Detección automática de completado al alcanzar el 90% (completed=True, completedAt registrado).")

# 9. Finalizar sesión (control END)
r_end = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'END',
}, HTTP_ACCEPT='application/json')
assert r_end.status_code == 200
data_end = json.loads(r_end.content.decode('utf-8'))
assert data_end['state'] == 'ENDED'
assert data_end['completed'] is True
doc_s1_ended = db.viewing_sessions.find_one({"_id": s1_id})
assert doc_s1_ended['state'] == 'ENDED'
assert doc_s1_ended['endedAt'] is not None
print("✔ 9. RF-VIS05/09: Control END finaliza la sesión y marca endedAt.")

# 10. Prohibición de modificar sesiones finalizadas (HTTP 409)
r_post_end = c_ana.post('/ver/control/', {
    'session_id': s1_id,
    'control': 'START',
}, HTTP_ACCEPT='application/json')
assert r_post_end.status_code == 409
assert "ya ha finalizado" in r_post_end.content.decode('utf-8')
print("✔ 10. RF-VIS05: Intentar operar sobre una sesión finalizada rechazado con HTTP 409.")

# 11. RF-VIS10: Segunda reproducción crea un NUEVO documento inmutable sin sobrescribir el anterior
r_inicio_2 = c_ana.post('/ver/reproducir/iniciar/', {
    'perfil_id': 3,
    'content_id': cid_pelicula_familiar,
}, HTTP_ACCEPT='application/json')
assert r_inicio_2.status_code == 201
data_s2 = json.loads(r_inicio_2.content.decode('utf-8'))
s2_id = data_s2['session_id']
assert s2_id != s1_id, "Debe generar un nuevo identificador de sesión"

# Comprobar que en viewing_sessions existen exactamente dos documentos independientes
# Se excluyen las sesiones históricas de semilla_mongo.py (_id "historica-<subscriptionId>").
sesiones = list(db.viewing_sessions.find({"profileId": 3, "contentId": cid_pelicula_familiar,
                                          "_id": {"$not": {"$regex": "^historica-"}}}))
assert len(sesiones) == 2, f"Deben existir 2 sesiones históricas, encontradas {len(sesiones)}"
s1_verif = next(s for s in sesiones if s['_id'] == s1_id)
s2_verif = next(s for s in sesiones if s['_id'] == s2_id)
assert s1_verif['state'] == 'ENDED', "La sesión 1 debe seguir en ENDED intacta"
assert s1_verif['watchedSeconds'] == 50, "Los watchedSeconds de la sesión 1 no deben alterarse"
assert s2_verif['state'] == 'PLAYING', "La nueva sesión 2 debe estar en PLAYING"
assert s2_verif['watchedSeconds'] == 0, "La nueva sesión 2 debe iniciar con watchedSeconds=0"

# Comprobar que en viewing_progress existe un ÚNICO documento actualizado
progreso = list(db.viewing_progress.find({"profileId": 3, "contentId": cid_pelicula_familiar}))
assert len(progreso) == 1, f"Debe existir exactamente 1 documento de progreso, encontrados {len(progreso)}"
assert progreso[0]['lastSessionId'] == s2_id
print("✔ 11. RF-VIS10: Conservación histórica garantizada: 2 documentos en viewing_sessions y 1 único en viewing_progress.")

# 12. Renderizado de interfaz del reproductor (HTML)
r_html = c_ana.get(f'/ver/reproductor/{s2_id}/')
assert r_html.status_code == 200
html_text = r_html.content.decode('utf-8')
assert "El páramo infinito" in html_text
assert "REPRODUCIENDO" in html_text
assert "watchedSeconds" in html_text
print("✔ 12. Interfaz HTML del reproductor renderizada correctamente con estado y controles.")

# Limpieza final específica de las sesiones y el progreso creados en esta prueba
db.viewing_sessions.delete_many({"_id": {"$in": [s1_id, s2_id]}})
db.viewing_progress.delete_many({"profileId": 3, "contentId": cid_pelicula_familiar})
print("✔ Limpieza final realizada: se eliminaron exclusivamente las sesiones s1, s2 y el progreso de la prueba.")

print("\nTODAS LAS PRUEBAS DE REPRODUCCIÓN (RF-VIS05 a RF-VIS10) PASARON EXITOSAMENTE.")
