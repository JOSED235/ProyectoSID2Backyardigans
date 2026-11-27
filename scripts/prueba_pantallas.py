"""Recorrido por HTTP de las pantallas de cliente y administrador, como lo haría una persona.

Comprueba que cada página responde, que los errores se ven como página (no JSON ni texto plano)
y que Mi lista respeta la clasificación del perfil.

Ejecutar (con Docker arriba y las semillas cargadas):
    docker compose exec -T web sh -c "python manage.py shell < scripts/prueba_pantallas.py"
Deja la base como estaba: borra lo que agrega a Mi lista y las sesiones que crea.
"""
import re
from datetime import datetime, timezone

from django.conf import settings
from django.test import Client

from cineconecta.mongo import db

settings.ALLOWED_HOSTS.append("testserver")

NINOS, ANA = 2, 3  # perfiles de ana@prueba.com: Niños (7+) y Ana (18+)
PARAMO = "c1000000-0000-0000-0000-000000000001"  # película 7+
SOMBRAS = "c1000000-0000-0000-0000-000000000002"  # película 18+
RUTA = "c1000000-0000-0000-0000-000000000003"  # serie 12+
PRUEBA = [PARAMO, SOMBRAS, RUTA]


def ok(condicion, mensaje):
    if not condicion:
        raise SystemExit(f"FALLA: {mensaje}")
    print(f"✔ {mensaje}")


def es_pagina(r):
    return r["Content-Type"].startswith("text/html") and "<!DOCTYPE html>" in r.content.decode()


def avisos(r):
    return re.findall(r'class="aviso aviso--\w+">(.*?)</p>', r.content.decode())


def limpiar():
    db.my_list.delete_many({"profileId": {"$in": [NINOS, ANA]}, "contentId": {"$in": PRUEBA}})


FILTRO = {"profileId": {"$in": [NINOS, ANA]}}
sesiones_antes = set(db.viewing_sessions.distinct("_id", FILTRO))
progreso_antes = set(db.viewing_progress.distinct("_id", FILTRO))
limpiar()
try:
    # ------------------------------------------------------------------ visitante
    v = Client()
    for url in ("/", "/cuenta/login/", "/cuenta/registro/", "/cuenta/admin/login/"):
        ok(v.get(url).status_code == 200, f"visitante abre {url}")
    ok(v.get("/ver/mi-lista/").status_code == 302, "Mi lista sin sesión lleva al login")
    r = v.get("/catalogo/admin/")
    ok(r.status_code == 302 and "/cuenta/admin/login/" in r["Location"], "administración sin sesión lleva al login de administradores")

    # ------------------------------------------------------------------ cliente
    c = Client()
    ok(c.post("/cuenta/login/", {"email": "ana@prueba.com", "password": "clave12345"}).status_code == 302, "login de ana")
    for url in ("/", "/catalogo/buscar/", f"/catalogo/buscar/?perfil_id={ANA}", f"/catalogo/buscar/?perfil_id={ANA}&q=el",
                f"/catalogo/contenido/{RUTA}/?perfil_id={ANA}", "/ver/mi-lista/", "/ver/continuar-viendo/",
                "/cuenta/perfiles/", "/suscripcion/planes/"):
        r = c.get(url)
        ok(r.status_code == 200 and es_pagina(r), f"cliente abre {url}")

    r = c.get("/catalogo/admin/")
    ok(r.status_code == 403 and es_pagina(r) and "solo para administradores" in r.content.decode(),
       "cliente en administración ve una página 403, no JSON")
    ok(c.get("/suscripcion/informes/ingresos/?desde=2026-01-01").status_code == 403, "cliente no ve informe de ingresos")
    ok(es_pagina(c.get("/reportes/consumo/")), "informe de consumo rechazado con página")

    # Búsqueda con el perfil Niños: nada por encima de 7+
    html = c.get(f"/catalogo/buscar/?perfil_id={NINOS}&pageSize=50").content.decode()
    ok("Sombras en la noche" not in html and "La ruta del café" not in html, "la cartelera de Niños oculta 12+ y 18+")

    # Mi lista de Niños: el selector solo ofrece lo permitido
    html = c.get(f"/ver/mi-lista/?perfil_id={NINOS}").content.decode()
    selector = html.split('name="content_id" id="content_id"')[1].split("</select>")[0]
    ok("El páramo infinito" in selector and "Sombras en la noche" not in selector
       and "La ruta del café" not in selector and "Voces del Magdalena" not in selector,
       "selector de Mi lista de Niños: solo publicado y permitido")

    # El caso reportado: agregar 12+ a Niños se rechaza con una página clara
    r = c.post("/ver/mi-lista/agregar/", {"perfil_id": NINOS, "content_id": RUTA},
               HTTP_REFERER=f"http://testserver/ver/mi-lista/?perfil_id={NINOS}")
    ok(r.status_code == 403 and es_pagina(r) and "Niños" in r.content.decode() and "autorizado" not in r.content.decode(),
       "agregar 12+ a Niños: página 403 en español, sin JSON")
    ok(f'href="http://testserver/ver/mi-lista/?perfil_id={NINOS}"' in r.content.decode(), "la página de error ofrece volver")
    ok(db.my_list.count_documents({"profileId": NINOS, "contentId": RUTA}) == 0, "no se guardó en Mi lista")
    r = c.post("/ver/mi-lista/agregar/", {"perfil_id": NINOS, "content_id": RUTA}, HTTP_ACCEPT="application/json")
    ok(r.status_code == 403 and r.json()["motivo"] == "CLASIFICACION_NO_PERMITIDA", "la API responde 403 con motivo")

    # Algo guardado antes de esta regla: se ve marcado y sin botón de reproducir
    db.my_list.insert_one({"profileId": NINOS, "contentId": SOMBRAS, "addedAt": datetime.now(timezone.utc)})
    html = c.get(f"/ver/mi-lista/?perfil_id={NINOS}").content.decode()
    tarjeta = html.split("Sombras en la noche")[1].split("</article>")[0]
    ok("No permitido para este perfil" in tarjeta and "Reproducir" not in tarjeta, "contenido viejo no permitido: marcado y sin reproducir")

    # Reproducir algo no permitido por formulario: página, no JSON
    r = c.post("/ver/reproducir/iniciar/", {"perfil_id": NINOS, "content_id": SOMBRAS})
    ok(r.status_code == 403 and es_pagina(r) and "CLASIFICACION_NO_PERMITIDA" not in r.content.decode(),
       "reproducir no permitido: página 403 legible")
    r = c.post("/ver/reproducir/iniciar/", {"perfil_id": ANA, "content_id": RUTA})
    ok(r.status_code == 400 and es_pagina(r) and "episodio" in r.content.decode(), "serie sin episodio: página 400 legible")

    # Flujo feliz: agregar permitido, reproducir desde Mi lista y usar los controles
    r = c.post("/ver/mi-lista/agregar/", {"perfil_id": NINOS, "content_id": PARAMO}, follow=True)
    ok(avisos(r) == ["Contenido agregado a Mi lista."], "agregar permitido a Niños")
    r = c.post("/ver/mi-lista/agregar/", {"perfil_id": NINOS, "content_id": PARAMO})
    ok(r.status_code == 409 and es_pagina(r) and "ya está en Mi lista" in r.content.decode(), "duplicado: página 409 legible")
    r = c.post("/ver/reproducir/iniciar/", {"perfil_id": NINOS, "content_id": PARAMO})
    ok(r.status_code == 302 and "/ver/reproductor/" in r["Location"], "reproducir desde Mi lista abre el reproductor")
    sesion = r["Location"].rstrip("/").split("/")[-1]
    html = c.get(r["Location"]).content.decode()
    ok("REPRODUCIENDO" in html and "Película" in html and "MOVIE" not in html, "reproductor en español")
    for datos, aviso in (({"control": "PAUSE"}, "Reproducción en pausa."),
                         ({"control": "SEEK", "seek_seconds": "600"}, "Se saltó al segundo 600."),
                         ({"control": "START"}, "Reproducción reanudada."),
                         ({"control": "END"}, "Reproducción finalizada.")):
        r = c.post("/ver/control/", dict(datos, session_id=sesion), follow=True)
        ok(avisos(r) == [aviso], f"control {datos['control']}: «{aviso}»")
    ok("La función terminó" in r.content.decode(), "al finalizar ya no hay controles")
    r = c.post("/ver/control/", {"control": "PAUSE", "session_id": sesion}, follow=True)
    ok(avisos(r) == ["La sesión ya ha finalizado y no admite más controles."], "control sobre sesión finalizada: aviso claro")

    # Serie por episodio desde el detalle
    html = c.get(f"/catalogo/contenido/{RUTA}/?perfil_id={ANA}").content.decode()
    episodio = re.search(r'name="episode_id" value="([^"]+)"', html).group(1)
    r = c.post("/ver/reproducir/iniciar/", {"perfil_id": ANA, "content_id": RUTA, "episode_id": episodio})
    ok(r.status_code == 302, "reproducir un episodio de la serie")
    ok("La ruta del café" in c.get(f"/ver/continuar-viendo/?perfil_id={ANA}").content.decode(), "aparece en Continuar viendo")

    r = c.post("/ver/mi-lista/retirar/", {"perfil_id": NINOS, "content_id": PARAMO}, follow=True)
    ok(avisos(r) == ["Contenido retirado de Mi lista."], "quitar de Mi lista")
    r = c.get("/ver/reproductor/no-existe/")
    ok(es_pagina(r) and r.status_code in (403, 404, 422), "sesión inexistente: página legible")

    # ------------------------------------------------------------------ administrador
    a = Client()
    ok(a.post("/cuenta/admin/login/", {"email": "admin@cineconecta.com", "password": "clave12345"}).status_code == 302,
       "login de administrador")
    for url in ("/", "/catalogo/admin/", "/catalogo/admin/?status=DRAFT", "/catalogo/admin/nuevo/",
                "/catalogo/admin/nuevo/?tipo=SERIES", "/catalogo/admin/nuevo/?tipo=DOCUMENTARY",
                f"/catalogo/admin/contenidos/{RUTA}/editar/",
                "/suscripcion/informes/ingresos/?desde=2026-01-01", "/reportes/consumo/?desde=2026-09-01&hasta=2026-11-30"):
        r = a.get(url)
        ok(r.status_code == 200 and es_pagina(r), f"administrador abre {url}")
    html = a.get(f"/catalogo/admin/contenidos/{RUTA}/editar/").content.decode()
    ok("Temporada 1" in html and "Episodio nuevo" in html and "Quitar este episodio" in html, "edición de serie con episodios")
    ok(a.get("/suscripcion/informes/ingresos/?desde=2026-01-01&formato=csv")["Content-Type"].startswith("text/csv"), "CSV de ingresos")
    ok(a.get("/reportes/consumo/?desde=2026-09-01&hasta=2026-11-30&formato=csv")["Content-Type"].startswith("text/csv"), "CSV de consumo")
    print("Todas las comprobaciones pasaron.")
finally:
    limpiar()
    # Solo lo que creó esta prueba.
    db.viewing_sessions.delete_many({"_id": {"$in": list(set(db.viewing_sessions.distinct("_id", FILTRO)) - sesiones_antes)}})
    db.viewing_progress.delete_many({"_id": {"$in": list(set(db.viewing_progress.distinct("_id", FILTRO)) - progreso_antes)}})
