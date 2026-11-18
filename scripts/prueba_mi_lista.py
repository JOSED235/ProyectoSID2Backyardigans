"""Prueba automatizada de Mi lista y referencias cruzadas (RF-VIS01, RF-VIS02, RNF06).

Ejecutar dentro de Docker:
  docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_mi_lista.py"
"""
import json
from django.conf import settings
from django.test import Client
from cineconecta.mongo import db
from viewing import services

settings.ALLOWED_HOSTS.append('testserver')

print("--- Iniciando pruebas de Mi lista (RF-VIS01, RF-VIS02, RNF06) ---")

perfil_ana_id = 3    # Perfil "Ana" de ana@prueba.com
perfil_bruno_id = 4  # Perfil de bruno@prueba.com
cid_publicado = "c1000000-0000-0000-0000-000000000001"
cid_retirado = "c1000000-0000-0000-0000-000000000004"

# Limpieza previa exclusiva de los ítems de prueba específicos
db.my_list.delete_many({"profileId": perfil_ana_id, "contentId": {"$in": [cid_publicado, cid_retirado]}})
services.asegurar_indices()

c = Client()

# 1. Sin sesión debe redirigir al login
r = c.get('/ver/mi-lista/')
assert r.status_code == 302, f"Esperado 302 sin sesión, obtenido {r.status_code}"
assert '/cuenta/login/' in r.headers['Location']
print("✔ 1. Acceso sin autenticación redirige a login.")

# 2. Iniciar sesión con Ana (cuenta con perfiles)
login_res = c.post('/cuenta/login/', {'email': 'ana@prueba.com', 'password': 'clave12345'})
assert login_res.status_code == 302, "Login falló"
perfil_ana_id = 3  # Perfil "Ana" de ana@prueba.com
perfil_bruno_id = 4  # Perfil de bruno@prueba.com

# 3. RNF06: Referencia inválida de perfil (perfil inexistente en PostgreSQL)
r_perfil_inv = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': 999999,
    'content_id': 'c1000000-0000-0000-0000-000000000001',
})
assert r_perfil_inv.status_code == 422, f"Esperado 422 para perfil inexistente, obtenido {r_perfil_inv.status_code}"
assert "El perfil 999999 no existe" in r_perfil_inv.content.decode('utf-8')
print("✔ 2. RNF06: Perfil inexistente en PostgreSQL rechazado con HTTP 422.")

# 4. RNF06: Referencia inválida de contenido (contenido inexistente en MongoDB)
r_cont_inv = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': perfil_ana_id,
    'content_id': 'uuid-contenido-que-no-existe-en-mongo',
})
assert r_cont_inv.status_code == 422, f"Esperado 422 para contenido inexistente, obtenido {r_cont_inv.status_code}"
assert "no existe" in r_cont_inv.content.decode('utf-8')
print("✔ 3. RNF06: Contenido inexistente en MongoDB rechazado con HTTP 422.")

# 5. RNF03: Perfil que no pertenece a la cuenta autenticada
r_perfil_ajeno = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': perfil_bruno_id,
    'content_id': 'c1000000-0000-0000-0000-000000000001',
})
assert r_perfil_ajeno.status_code == 403, f"Esperado 403 para perfil ajeno, obtenido {r_perfil_ajeno.status_code}"
print("✔ 4. RNF03: Perfil de otra cuenta rechazado con HTTP 403.")

# 6. RF-VIS01: Agregar contenido válido a Mi lista
cid_publicado = "c1000000-0000-0000-0000-000000000001"
r_add = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': perfil_ana_id,
    'content_id': cid_publicado,
})
assert r_add.status_code in (200, 302), f"Fallo al agregar: {r_add.status_code}"
doc_mongo = db.my_list.find_one({'profileId': perfil_ana_id, 'contentId': cid_publicado})
assert doc_mongo is not None, "El documento no se persistió en MongoDB"
assert 'addedAt' in doc_mongo, "Falta timestamp addedAt"
print("✔ 5. RF-VIS01: Contenido agregado y persistido en MongoDB.")

# 7. RF-VIS01: Duplicado devuelve HTTP 409 Conflict
r_dup = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': perfil_ana_id,
    'content_id': cid_publicado,
})
assert r_dup.status_code == 409, f"Esperado 409 para duplicado, obtenido {r_dup.status_code}"
assert "ya está en Mi lista" in r_dup.content.decode('utf-8')
print("✔ 6. RF-VIS01: Contenido duplicado rechazado con HTTP 409.")

# 8. RF-VIS02: Agregar contenido RETIRADO y verificar etiqueta "No disponible"
cid_retirado = "c1000000-0000-0000-0000-000000000004"
r_add_ret = c.post('/ver/mi-lista/agregar/', {
    'perfil_id': perfil_ana_id,
    'content_id': cid_retirado,
})
assert r_add_ret.status_code in (200, 302)

# Consultar lista en HTML
r_lista_html = c.get(f'/ver/mi-lista/?perfil_id={perfil_ana_id}')
assert r_lista_html.status_code == 200
html_content = r_lista_html.content.decode('utf-8')
assert "El páramo infinito" in html_content
assert "Voces del Magdalena" in html_content
assert "No disponible" in html_content
print("✔ 7. RF-VIS02: Contenidos listados correctamente; el retirado muestra 'No disponible'.")

# Consultar lista en formato JSON
r_lista_json = c.get(f'/ver/mi-lista/?perfil_id={perfil_ana_id}&formato=json')
assert r_lista_json.status_code == 200
data = json.loads(r_lista_json.content.decode('utf-8'))
items = {it['content_id']: it for it in data['items']}
assert items[cid_publicado]['disponible'] is True
assert items[cid_publicado]['status'] == 'PUBLISHED'
assert items[cid_retirado]['disponible'] is False
assert items[cid_retirado]['status'] == 'RETIRED'
print("✔ 8. RF-VIS02: API JSON reporta 'disponible=True' para publicado y 'disponible=False' para retirado.")

# 9. RF-VIS01: Retirar contenido de Mi lista
r_del = c.post('/ver/mi-lista/retirar/', {
    'perfil_id': perfil_ana_id,
    'content_id': cid_publicado,
})
assert r_del.status_code in (200, 302)
assert db.my_list.find_one({'profileId': perfil_ana_id, 'contentId': cid_publicado}) is None
print("✔ 9. RF-VIS01: Contenido retirado exitosamente de MongoDB.")

# Limpieza final específica y exclusiva de los ítems creados en esta prueba
db.my_list.delete_many({"profileId": perfil_ana_id, "contentId": {"$in": [cid_publicado, cid_retirado]}})
print("✔ Limpieza final realizada: se eliminaron exclusivamente los registros de prueba generados.")

print("\nTODAS LAS PRUEBAS DE MI LISTA (RF-VIS01, RF-VIS02, RNF06) PASARON EXITOSAMENTE.")
