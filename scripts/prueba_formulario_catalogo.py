"""Prueba por HTTP de la administración del catálogo con formularios por campos y de los menús de búsqueda.

Ejecutar (con Docker arriba y las semillas cargadas):
    docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_formulario_catalogo.py"
Crea una película y una serie de prueba y las borra al final (y al empezar, por si quedó una corrida a medias).
"""
import re

from django.conf import settings
from django.test import Client

from catalog.services import catalogo_por_defecto


def ok(condicion, mensaje):
    if not condicion:
        raise SystemExit(f"FALLA: {mensaje}")
    print(f"✔ {mensaje}")


def avisos(respuesta):
    return re.findall(r'class="aviso aviso--\w+">(.*?)</p>', respuesta.content.decode())


TITULOS = ["Prueba formulario", "Prueba editada", "Serie formulario"]
catalogo_por_defecto().coleccion.delete_many({"title": {"$in": TITULOS}})

settings.ALLOWED_HOSTS.append("testserver")
# Los formularios reales envían csrfmiddlewaretoken; aquí un campo cualquiera marca que viene de la pantalla.
c = Client()
r = c.post("/cuenta/admin/login/", {"email": "admin@cineconecta.com", "password": "clave12345"})
ok(r.status_code == 302, "login de administrador")

r = c.get("/catalogo/admin/nuevo/")
ok("¿Qué tipo de contenido es?" in r.content.decode(), "primero se elige el tipo")

r = c.get("/catalogo/admin/nuevo/?tipo=MOVIE")
html = r.content.decode()
ok("obligatorio" in html and "opcional" in html and "documento" not in html, "formulario por campos sin JSON")

base = {"type": "MOVIE", "title": "Prueba formulario", "synopsis": "Sinopsis.", "releaseYear": "2024",
        "ageRating": "12", "coverUrl": "https://cdn.example.com/p.jpg", "genres": "Drama, Comedia",
        "productionCountries": "co", "audioLanguages": ["es", "en"], "durationMinutes": "95",
        "directors": "Ana Pérez", "cast_actor": ["Luis Gómez", ""], "cast_personaje": ["Juan", ""]}

r = c.post("/catalogo/admin/nuevo/", dict(base, title="", audioLanguages=[]))
html = r.content.decode()
ok(r.status_code == 400 and "Título: no puede estar vacío" in html and "Idiomas de audio" in html,
   "errores en español y nombres de campo legibles")
ok('value="Drama, Comedia"' in html, "al fallar conserva lo escrito")

r = c.post("/catalogo/admin/nuevo/", base, follow=True)
ok(avisos(r) == ["«Prueba formulario» se registró como borrador."], "aviso de registro solo con el título")
doc = catalogo_por_defecto().coleccion.find_one({"title": "Prueba formulario"})
ok(doc["genres"] == ["Drama", "Comedia"] and doc["productionCountries"] == ["CO"]
   and doc["cast"] == [{"actorName": "Luis Gómez", "characterName": "Juan"}] and doc["status"] == "DRAFT",
   "documento guardado con listas, códigos y reparto")
pid = doc["_id"]

r = c.get(f"/catalogo/admin/contenidos/{pid}/editar/")
ok("Editar «Prueba formulario»" in r.content.decode(), "pantalla de edición con el título")
r = c.post(f"/catalogo/admin/contenidos/{pid}/editar/",
           dict(base, title="Prueba editada", cast_actor=["", ""], cast_personaje=["", ""]), follow=True)
ok(avisos(r) == ["«Prueba editada» se actualizó."], "aviso de edición solo con el título")
ok(catalogo_por_defecto().obtener(pid)["cast"] == [], "borrar el nombre quita al actor")

r = c.post(f"/catalogo/admin/contenidos/{pid}/atributo/", {"attributeName": "premios", "attributeValue": '["India Catalina"]'},
           follow=True)
ok(catalogo_por_defecto().obtener(pid)["premios"] == ["India Catalina"], "atributo adicional desde el formulario")

r = c.post(f"/catalogo/admin/contenidos/{pid}/publicar/", {"desde": "pantalla"}, follow=True)
ok(avisos(r) == ["«Prueba editada» se publicó."], "aviso de publicación solo con el título")

# Serie: temporada nueva con un episodio, luego se agrega otro y se quita el primero.
serie = {"type": "SERIES", "title": "Serie formulario", "synopsis": "", "releaseYear": "2025", "ageRating": "0",
         "coverUrl": "https://cdn.example.com/s.jpg", "genres": "Drama", "productionCountries": "CO",
         "audioLanguages": ["es"], "t0_numero": "1", "t0_descripcion": "",
         "t0e0_numero": "1", "t0e0_titulo": "Piloto", "t0e0_duracion": "40", "t0e0_sinopsis": ""}
r = c.post("/catalogo/admin/nuevo/", serie, follow=True)
ok(avisos(r) == ["«Serie formulario» se registró como borrador."], "serie registrada")
sid = catalogo_por_defecto().coleccion.find_one({"title": "Serie formulario"})["_id"]
ep1 = catalogo_por_defecto().obtener(sid)["seasons"][0]["episodes"][0]["episodeId"]
html = c.get(f"/catalogo/admin/contenidos/{sid}/editar/").content.decode()
ok("Temporada nueva" in html and "Episodio nuevo" in html, "filas vacías para agregar temporada y episodio")
edicion = dict(serie, t0e0_id=ep1, t0e0_quitar="on", t0e1_numero="2", t0e1_titulo="Segundo", t0e1_duracion="42",
               t0e1_sinopsis="", t1_numero="", t1_descripcion="", t1e0_numero="", t1e0_titulo="", t1e0_duracion="",
               t1e0_sinopsis="")
r = c.post(f"/catalogo/admin/contenidos/{sid}/editar/", edicion, follow=True)
guardada = catalogo_por_defecto().obtener(sid)
ok([e["title"] for e in guardada["seasons"][0]["episodes"]] == ["Segundo"] and len(guardada["seasons"]) == 1
   and guardada["retiredEpisodeIds"] == [ep1], "episodio quitado queda en retiredEpisodeIds")

for x in (pid, sid):
    r = c.post(f"/catalogo/admin/contenidos/{x}/retirar/", {"desde": "pantalla"}, follow=True)
ok(avisos(r) == ["«Serie formulario» se retiró."], "aviso de retiro solo con el título")
r = c.get(f"/catalogo/admin/contenidos/{sid}/editar/", follow=True)
ok(avisos(r) == ["«Serie formulario» está retirado y ya no se puede editar."], "no se edita lo retirado")

html = c.get("/catalogo/admin/").content.decode()
ok("DRAFT" not in re.sub(r'value="DRAFT"|estado--DRAFT', "", html) and "contentId" not in html,
   "lista sin códigos en inglés ni identificadores")

# Menús de búsqueda con lo que existe.
cliente = Client()
cliente.post("/cuenta/login/", {"email": "ana@prueba.com", "password": "clave12345"})
html = cliente.get("/catalogo/buscar/").content.decode()
ok('<select name="genre">' in html and '<select name="language">' in html and '<select name="year">' in html,
   "género, idioma y año son menús desplegables")
ok(">Español<" in html, "idiomas con su nombre en español")
catalogo_por_defecto().coleccion.delete_many({"title": {"$in": TITULOS}})
print("Todas las comprobaciones pasaron.")
