"""Prueba automatizada de Autorización de Reproducción (RF-VIS03, RF-VIS04, RNF06).

Comprueba:
- Rechazo por suscripción vencida (HTTP 403, motivo: SUSCRIPCION_VENCIDA).
- Rechazo por perfil inactivo (HTTP 403, motivo: PERFIL_INACTIVO).
- Rechazo por contenido no disponible / retirado (HTTP 403, motivo: CONTENIDO_NO_DISPONIBLE).
- Rechazo por clasificación no permitida (HTTP 403, motivo: CLASIFICACION_NO_PERMITIDA).
- Rechazo de serie sin episodio (HTTP 400).
- Rechazo por referencias inexistentes en PostgreSQL y MongoDB (HTTP 422).
- Rechazo por perfil ajeno a la cuenta (HTTP 403).
- Autorización exitosa de película y serie por episodio (HTTP 200).
- Garantía de que ninguna autorización denegada ni consulta previa genera documentos en viewing_sessions ni viewing_progress.

Ejecutar dentro de Docker:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_autorizacion.py"
"""
import json
from django.conf import settings
from django.test import Client
from cineconecta.mongo import db

settings.ALLOWED_HOSTS.append('testserver')

print("--- Iniciando pruebas de Autorización de Reproducción (RF-VIS03, RF-VIS04, RNF06) ---")

# Guardar conteos iniciales para verificar que las peticiones no crean ninguna sesión ni progreso
conteo_sesiones_inicial = db.viewing_sessions.count_documents({})
conteo_progreso_inicial = db.viewing_progress.count_documents({})

cid_pelicula_familiar = "c1000000-0000-0000-0000-000000000001"   # El páramo infinito (7+)
cid_pelicula_adulta = "c1000000-0000-0000-0000-000000000002"     # Sombras en la noche (18+)
cid_serie = "c1000000-0000-0000-0000-000000000003"               # La ruta del café (12+)
eid_serie_valido = "e1000000-0000-0000-0000-000000000001"        # Episodio 1: Semilla
cid_retirado = "c1000000-0000-0000-0000-000000000004"            # Voces del Magdalena (RETIRED)

# 1. Sin sesión debe devolver 403
c_anon = Client()
r_anon = c_anon.get(f'/ver/autorizar/?perfil_id=3&content_id={cid_pelicula_familiar}')
assert r_anon.status_code == 403, f"Esperado 403 sin sesión, obtenido {r_anon.status_code}"
print("✔ 1. Petición sin autenticación rechazada con HTTP 403.")

# 2. RF-VIS03: Rechazo por suscripción vencida (bruno@prueba.com tiene solo suscripción vencida)
c_bruno = Client()
assert c_bruno.post('/cuenta/login/', {'email': 'bruno@prueba.com', 'password': 'clave12345'}).status_code == 302
perfil_bruno_id = 4
r_vencida = c_bruno.get(f'/ver/autorizar/?perfil_id={perfil_bruno_id}&content_id={cid_pelicula_familiar}')
assert r_vencida.status_code == 403, f"Esperado 403 por suscripción vencida, obtenido {r_vencida.status_code}"
data_vencida = json.loads(r_vencida.content.decode('utf-8'))
assert data_vencida['autorizado'] is False
assert data_vencida['motivo'] == 'SUSCRIPCION_VENCIDA'
print("✔ 2. RF-VIS03: Rechazo por suscripción vencida (HTTP 403, motivo: SUSCRIPCION_VENCIDA).")

# Sesión de Ana (cuenta con suscripción vigente Estándar)
c_ana = Client()
assert c_ana.post('/cuenta/login/', {'email': 'ana@prueba.com', 'password': 'clave12345'}).status_code == 302
perfil_tomas_inactivo = 1
perfil_ninos = 2  # maxAgeRating = 7
perfil_ana = 3    # maxAgeRating = 18

# 3. RF-VIS03: Rechazo por perfil inactivo (Tomás tiene isActive = '0')
r_inactivo = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_tomas_inactivo}&content_id={cid_pelicula_familiar}')
assert r_inactivo.status_code == 403, f"Esperado 403 por perfil inactivo, obtenido {r_inactivo.status_code}"
data_inactivo = json.loads(r_inactivo.content.decode('utf-8'))
assert data_inactivo['autorizado'] is False
assert data_inactivo['motivo'] == 'PERFIL_INACTIVO'
print("✔ 3. RF-VIS03: Rechazo por perfil inactivo (HTTP 403, motivo: PERFIL_INACTIVO).")

# 4. RF-VIS03: Rechazo por contenido no disponible / retirado
r_retirado = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id={cid_retirado}')
assert r_retirado.status_code == 403, f"Esperado 403 por contenido retirado, obtenido {r_retirado.status_code}"
data_retirado = json.loads(r_retirado.content.decode('utf-8'))
assert data_retirado['autorizado'] is False
assert data_retirado['motivo'] == 'CONTENIDO_NO_DISPONIBLE'
print("✔ 4. RF-VIS03: Rechazo por contenido retirado (HTTP 403, motivo: CONTENIDO_NO_DISPONIBLE).")

# 5. RF-VIS03: Rechazo por clasificación por edad no permitida (Niños 7+ intentando ver 18+)
r_edad = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ninos}&content_id={cid_pelicula_adulta}')
assert r_edad.status_code == 403, f"Esperado 403 por clasificación, obtenido {r_edad.status_code}"
data_edad = json.loads(r_edad.content.decode('utf-8'))
assert data_edad['autorizado'] is False
assert data_edad['motivo'] == 'CLASIFICACION_NO_PERMITIDA'
print("✔ 5. RF-VIS03: Rechazo por clasificación de edad no permitida (HTTP 403, motivo: CLASIFICACION_NO_PERMITIDA).")

# 6. RF-VIS04: Rechazo al intentar reproducir serie sin episodeId
r_serie_sin_ep = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id={cid_serie}')
assert r_serie_sin_ep.status_code == 400, f"Esperado 400 por serie sin episodio, obtenido {r_serie_sin_ep.status_code}"
assert "Debe especificar un episodio" in r_serie_sin_ep.content.decode('utf-8')
print("✔ 6. RF-VIS04: Intento de reproducir serie sin episodeId rechazado con HTTP 400.")

# 7. RNF06: Referencia inválida de episodio en serie
r_ep_inv = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id={cid_serie}&episode_id=episodio-inexistente')
assert r_ep_inv.status_code == 422, f"Esperado 422 por episodio inexistente, obtenido {r_ep_inv.status_code}"
print("✔ 7. RNF06: Episodio inexistente en serie rechazado con HTTP 422.")

# 8. RNF06: Referencia inválida de perfil y contenido inexistente
r_perf_inv = c_ana.get(f'/ver/autorizar/?perfil_id=888888&content_id={cid_pelicula_familiar}')
assert r_perf_inv.status_code == 422
r_cont_inv = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id=contenido-inexistente')
assert r_cont_inv.status_code == 422
print("✔ 8. RNF06: Perfil o contenido inexistentes rechazados con HTTP 422.")

# 9. RNF03: Perfil que pertenece a otra cuenta
r_ajeno = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_bruno_id}&content_id={cid_pelicula_familiar}')
assert r_ajeno.status_code == 403
print("✔ 9. RNF03: Perfil de otra cuenta rechazado con HTTP 403.")

# 10. RF-VIS03: Autorización exitosa para Película
r_ok_movie = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id={cid_pelicula_familiar}')
assert r_ok_movie.status_code == 200, f"Esperado 200, obtenido {r_ok_movie.status_code}"
data_movie = json.loads(r_ok_movie.content.decode('utf-8'))
assert data_movie['autorizado'] is True
assert data_movie['content_type'] == 'MOVIE'
assert data_movie['title'] == 'El páramo infinito'
assert data_movie['duration_minutes'] == 95
assert data_movie['plan_name'] == 'Estándar'
print("✔ 10. RF-VIS03: Autorización concedida para película familiar (HTTP 200 OK).")

# 11. RF-VIS04: Autorización exitosa para Serie por episodio
r_ok_serie = c_ana.get(f'/ver/autorizar/?perfil_id={perfil_ana}&content_id={cid_serie}&episode_id={eid_serie_valido}')
assert r_ok_serie.status_code == 200, f"Esperado 200, obtenido {r_ok_serie.status_code}"
data_serie = json.loads(r_ok_serie.content.decode('utf-8'))
assert data_serie['autorizado'] is True
assert data_serie['content_type'] == 'SERIES'
assert data_serie['episode_id'] == eid_serie_valido
assert 'Semilla' in data_serie['title']
assert data_serie['duration_minutes'] == 48
print("✔ 11. RF-VIS04: Autorización concedida para episodio de serie (HTTP 200 OK).")

# 12. Garantía de NO creación de sesiones ante autorizaciones denegadas ni consultas
conteo_sesiones = db.viewing_sessions.count_documents({})
conteo_progreso = db.viewing_progress.count_documents({})
assert conteo_sesiones == conteo_sesiones_inicial, f"No deben crearse sesiones en la autorización. Inicial: {conteo_sesiones_inicial}, Final: {conteo_sesiones}"
assert conteo_progreso == conteo_progreso_inicial, f"No debe crearse progreso en la autorización. Inicial: {conteo_progreso_inicial}, Final: {conteo_progreso}"
print("✔ 12. Garantía cumplida: Ninguna autorización previa ni denegada alteró ni generó documentos en viewing_sessions o viewing_progress.")

print("\nTODAS LAS PRUEBAS DE AUTORIZACIÓN (RF-VIS03, RF-VIS04, RNF06) PASARON EXITOSAMENTE.")
