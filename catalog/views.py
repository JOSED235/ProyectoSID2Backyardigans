"""Vistas del catálogo: búsqueda para clientes (RF-BUS) y administración (RF-CAT).

Las respuestas JSON se dan con `?formato=json` o cabecera Accept: application/json.
Errores: 400 con [{field, reason}], 401 sin sesión, 403, 404, 409 y 503 (catalog/errors.py).
"""
import json
import re
from datetime import datetime
from functools import wraps

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from catalog import integracion
from catalog.documents import CAMPOS_PROTEGIDOS, a_detalle
from catalog.errors import CatalogoError, ErrorValidacion
from catalog.etiquetas import CAMPOS, IDIOMAS, campo_legible
from catalog.schema import CLASIFICACIONES, TIPOS, TIPOS_FUENTE
from catalog.services import catalogo_por_defecto


def _quiere_json(request):
    return request.GET.get("formato") == "json" or "application/json" in request.headers.get("Accept", "")


def _json_error(error):
    return JsonResponse(error.a_dict(), status=error.status_http)


def _serializable(valor):
    return json.loads(json.dumps(valor, default=str))


def requiere_admin(vista):
    """RNF02: autorización en el servidor. 401 sin sesión, 403 si la sesión no es de administrador.

    `admin_id` lo guarda en la sesión el login de administradores (módulo de Juli).
    """
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if request.session.get("admin_id"):
            return vista(request, *args, **kwargs)
        api = _quiere_json(request) or request.content_type == "application/json"
        if not request.session.get("account_id"):
            if api:
                return JsonResponse({"error": "NoAutenticado", "message": "Inicie sesión."}, status=401)
            return redirect("admin_login")
        if api:
            return JsonResponse({"error": "AccesoDenegado", "message": "Solo para administradores."}, status=403)
        return render(request, "error.html", {"titulo": "Acceso solo para administradores", "volver": "/",
                      "mensaje": "Esta página es solo para administradores. Entre con una cuenta de administración."},
                      status=403)
    return envoltura


def requiere_cuenta(vista):
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.session.get("account_id"):
            if _quiere_json(request):
                return JsonResponse({"error": "NoAutenticado", "message": "Inicie sesión."}, status=401)
            return redirect("login")
        return vista(request, *args, **kwargs)
    return envoltura


# ---------------------------------------------------------------------- clientes

def _opciones_filtro(perfiles, perfil_id):
    """Valores existentes para los menús de género, idioma y año (según la clasificación del perfil)."""
    edad = next((p["max_age_rating"] for p in perfiles if str(p["id"]) == str(perfil_id)), None)
    try:
        return catalogo_por_defecto().opciones_filtro(edad)
    except CatalogoError:
        return {"generos": [], "idiomas": [], "anios": []}


@require_GET
@requiere_cuenta
def buscar_view(request):
    """RF-BUS01..04: /catalogo/buscar/?perfil_id=&q=&type=&genre=&language=&year=&page=&pageSize="""
    account_id = request.session["account_id"]
    g = request.GET
    perfiles = integracion.perfiles_activos(account_id)
    contexto = {"perfiles": perfiles, "params": g, "resultado": None,
                "opciones": _opciones_filtro(perfiles, g.get("perfil_id") or request.session.get("profile_id"))}
    if not g.get("perfil_id"):
        if _quiere_json(request):
            return JsonResponse({"error": "ParametroInvalido", "message": "Falta perfil_id."}, status=400)
        return render(request, "catalog/buscar.html", contexto)
    try:
        max_age = integracion.perfil_para_busqueda(g.get("perfil_id"), account_id)
        resultado = catalogo_por_defecto().buscar(
            max_age, q=g.get("q"), tipo=g.get("type"), genero=g.get("genre"), idioma=g.get("language"),
            anio=g.get("year"), page=g.get("page"), page_size=g.get("pageSize"))
    except CatalogoError as e:
        if _quiere_json(request):
            return _json_error(e)
        contexto["error"] = e.mensaje
        return render(request, "catalog/buscar.html", contexto, status=e.status_http)
    if _quiere_json(request):
        return JsonResponse(resultado)
    contexto["resultado"] = resultado
    consulta = g.copy()
    consulta.pop("page", None)
    contexto["consulta_sin_pagina"] = consulta.urlencode()
    return render(request, "catalog/buscar.html", contexto)


@require_GET
@requiere_cuenta
def contenido_view(request, content_id):
    """Detalle de un contenido; si es serie muestra temporadas y episodios (RF-BUS05)."""
    try:
        max_age = integracion.perfil_para_busqueda(request.GET.get("perfil_id"), request.session["account_id"])
        detalle = catalogo_por_defecto().detalle(content_id, max_age)
    except CatalogoError as e:
        if _quiere_json(request):
            return _json_error(e)
        return render(request, "catalog/contenido.html", {"error": e.mensaje}, status=e.status_http)
    if _quiere_json(request):
        return JsonResponse(_serializable(detalle))
    return render(request, "catalog/contenido.html",
                  {"c": detalle, "perfil_id": request.GET.get("perfil_id")})


@require_GET
@requiere_cuenta
def serie_view(request, content_id):
    """RF-BUS05 en JSON: temporadas ordenadas; 404 si no es una serie disponible."""
    try:
        max_age = integracion.perfil_para_busqueda(request.GET.get("perfil_id"), request.session["account_id"])
        return JsonResponse(catalogo_por_defecto().detalle_serie(content_id, max_age))
    except CatalogoError as e:
        return _json_error(e)


# ---------------------------------------------------------------------- administración

@require_GET
@requiere_admin
def admin_lista_view(request):
    """Pantalla de administración: lista con publicar, retirar y enlace a la edición por campos."""
    try:
        contenidos = catalogo_por_defecto().listar(status=request.GET.get("status") or None)
    except CatalogoError as e:
        if _quiere_json(request):
            return _json_error(e)
        contenidos = []
        messages.error(request, e.mensaje)
    if _quiere_json(request):
        return JsonResponse({"items": contenidos})
    return render(request, "catalog/admin.html", {"contenidos": contenidos})


def _leer_json(request):
    """Cuerpo JSON de la API."""
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ErrorValidacion([{"field": "documento", "reason": "el cuerpo no es un JSON válido"}]) from e


def _detalle_errores(error):
    errores = getattr(error, "errores", None) or []
    return [f"{campo_legible(x['field'])}: {x['reason']}" for x in errores] or [error.mensaje]


def _responder_admin(request, accion, mensaje, exito_status=200, destino="catalogo_admin", **destino_kw):
    """Ejecuta la acción y responde JSON (API) o redirige con un aviso que nombra solo el título (pantalla)."""
    es_formulario = bool(request.POST)
    try:
        doc = accion()
    except CatalogoError as e:
        if es_formulario:
            messages.error(request, " · ".join(_detalle_errores(e)))
            return redirect(destino, **destino_kw)
        return _json_error(e)
    if es_formulario:
        messages.success(request, mensaje.format(titulo=doc.get("title")))
        return redirect(destino, **destino_kw)
    return JsonResponse(_serializable(a_detalle(doc)), status=exito_status)


@require_POST
@requiere_admin
def admin_crear_view(request):
    """API: crea desde JSON. La pantalla usa admin_nuevo_view."""
    return _responder_admin(request, lambda: catalogo_por_defecto().crear(_leer_json(request)),
                            "«{titulo}» se registró como borrador.", 201)


@require_POST
@requiere_admin
def admin_actualizar_view(request, content_id):
    """API: actualiza desde JSON. La pantalla usa admin_editar_view."""
    return _responder_admin(request, lambda: catalogo_por_defecto().actualizar(content_id, _leer_json(request)),
                            "«{titulo}» se actualizó.")


@require_POST
@requiere_admin
def admin_publicar_view(request, content_id):
    return _responder_admin(request, lambda: catalogo_por_defecto().publicar(content_id), "«{titulo}» se publicó.")


@require_POST
@requiere_admin
def admin_retirar_view(request, content_id):
    return _responder_admin(request, lambda: catalogo_por_defecto().retirar(content_id), "«{titulo}» se retiró.")


@require_POST
@requiere_admin
def admin_atributo_view(request, content_id):
    """RF-CAT08: JSON {"attributeName", "attributeValue"} o los mismos campos desde el formulario de edición."""
    def accion():
        if request.POST:
            nombre, valor = request.POST.get("attributeName", "").strip(), request.POST.get("attributeValue", "")
            try:
                valor = json.loads(valor)  # 2024, true o ["a", "b"] se guardan con su tipo
            except json.JSONDecodeError:
                valor = valor.strip() or None
        else:
            datos = _leer_json(request)
            datos = datos if isinstance(datos, dict) else {}
            nombre, valor = datos.get("attributeName"), datos.get("attributeValue")
        return catalogo_por_defecto().agregar_atributo(content_id, nombre, valor)
    return _responder_admin(request, accion, "Se agregó el atributo a «{titulo}».",
                            destino="catalogo_admin_editar", content_id=content_id)


# ---------------------------------------------------------------- formulario por campos

def _lista(texto):
    """'Drama, Comedia' -> ['Drama', 'Comedia']."""
    return [x.strip() for x in (texto or "").split(",") if x.strip()]


def _filas(post, *campos):
    """Filas de campos repetidos (name="cast_actor" varias veces) sin las vacías."""
    columnas = [post.getlist(c) for c in campos]
    return [fila for fila in zip(*columnas) if any(v.strip() for v in fila)]


def _indices(post, patron):
    return sorted({int(m.group(1)) for m in (re.match(patron, k) for k in post) if m})


def _temporadas(post):
    """Temporadas y episodios del formulario. Las filas marcadas "Quitar" o vacías no se envían."""
    temporadas = []
    for i in _indices(post, r"^t(\d+)_numero$"):
        if post.get(f"t{i}_quitar"):
            continue
        episodios = []
        for j in _indices(post, rf"^t{i}e(\d+)_titulo$"):
            p = f"t{i}e{j}_"
            campos = {c: post.get(p + c, "").strip() for c in ("id", "numero", "titulo", "sinopsis", "duracion")}
            if post.get(p + "quitar") or not any(campos.values()):
                continue
            ep = {"episodeNumber": campos["numero"], "title": campos["titulo"], "synopsis": campos["sinopsis"],
                  "durationMinutes": campos["duracion"]}
            if campos["id"]:
                ep["episodeId"] = campos["id"]
            episodios.append(ep)
        numero, descripcion = post.get(f"t{i}_numero", "").strip(), post.get(f"t{i}_descripcion", "").strip()
        if numero or descripcion or episodios:
            temporadas.append({"seasonNumber": numero, "description": descripcion, "episodes": episodios})
    return temporadas


def _datos_formulario(post, tipo, creando):
    """Convierte el formulario en el documento que esperan crear() y actualizar().

    Al editar, un campo opcional vacío se envía como None para quitarlo del documento.
    """
    d = {
        "title": post.get("title", ""), "synopsis": post.get("synopsis", ""),
        "releaseYear": post.get("releaseYear", ""), "ageRating": post.get("ageRating", ""),
        "coverUrl": post.get("coverUrl", ""), "genres": _lista(post.get("genres")),
        "productionCountries": _lista(post.get("productionCountries")),
        "audioLanguages": post.getlist("audioLanguages"), "subtitleLanguages": post.getlist("subtitleLanguages"),
    }
    if tipo in ("MOVIE", "DOCUMENTARY"):
        d["durationMinutes"] = post.get("durationMinutes", "")
        d["directors"] = _lista(post.get("directors"))
    if tipo == "MOVIE":
        d["cast"] = [{"actorName": a, **({"characterName": p} if p.strip() else {})}
                     for a, p in _filas(post, "cast_actor", "cast_personaje")]
    if tipo == "DOCUMENTARY":
        d["topics"] = _lista(post.get("topics"))
        d["interviewees"] = _lista(post.get("interviewees")) or None
        d["participatingSources"] = [{"name": n, "kind": k}
                                     for n, k in _filas(post, "fuente_nombre", "fuente_tipo")] or None
    if tipo == "SERIES":
        d["seasons"] = _temporadas(post)
    if creando:
        d = {k: v for k, v in d.items() if v is not None} | {"type": tipo}
    return d


def _contexto_formulario(doc, tipo, errores=None):
    """Datos para la plantilla. Agrega filas vacías para un actor, fuente, temporada o episodio nuevos."""
    doc = dict(doc)
    if tipo == "SERIES":
        temporadas = [dict(t, episodes=list(t.get("episodes", [])) + [{}])
                      for t in sorted(doc.get("seasons", []), key=lambda t: str(t.get("seasonNumber")).zfill(4))]
        doc["seasons"] = temporadas + [{"seasonNumber": "", "description": "", "episodes": [{}]}]
    conocidos = set(CAMPOS) | set(CAMPOS_PROTEGIDOS)
    return {
        "c": doc, "tipo": tipo, "errores": errores or [], "content_id": doc.get("_id"),
        "cast": list(doc.get("cast") or []) + [{}, {}],
        "fuentes": list(doc.get("participatingSources") or []) + [{}, {}],
        # Códigos guardados que no están en la lista también se muestran, para no perderlos al guardar.
        "idiomas": IDIOMAS | {x: x.upper() for x in (doc.get("audioLanguages") or []) + (doc.get("subtitleLanguages") or [])
                              if x not in IDIOMAS},
        "clasificaciones": CLASIFICACIONES, "tipos_fuente": TIPOS_FUENTE,
        "anio_maximo": datetime.now().year + 1,
        "extra": {k: v for k, v in doc.items() if k not in conocidos},
    }


@requiere_admin
def admin_nuevo_view(request):
    """Registrar contenido con un formulario por campos (queda en borrador)."""
    tipo = (request.POST.get("type") or request.GET.get("tipo") or "").upper()
    if tipo not in TIPOS:
        return render(request, "catalog/admin_formulario.html", {"elegir_tipo": True, "tipos": TIPOS})
    if request.method != "POST":
        return render(request, "catalog/admin_formulario.html", _contexto_formulario({"type": tipo}, tipo))
    datos = _datos_formulario(request.POST, tipo, creando=True)
    try:
        doc = catalogo_por_defecto().crear(datos)
    except CatalogoError as e:
        return render(request, "catalog/admin_formulario.html",
                      _contexto_formulario(datos, tipo, _detalle_errores(e)), status=e.status_http)
    messages.success(request, f"«{doc.get('title')}» se registró como borrador.")
    return redirect("catalogo_admin")


@requiere_admin
def admin_editar_view(request, content_id):
    """Editar un contenido campo por campo, indicando cuáles son obligatorios."""
    cat = catalogo_por_defecto()
    try:
        actual = cat.obtener(content_id)
    except CatalogoError as e:
        messages.error(request, e.mensaje)
        return redirect("catalogo_admin")
    if actual.get("status") == "RETIRED":
        messages.error(request, f"«{actual.get('title')}» está retirado y ya no se puede editar.")
        return redirect("catalogo_admin")
    tipo = actual.get("type")
    if request.method != "POST":
        return render(request, "catalog/admin_formulario.html", _contexto_formulario(actual, tipo))
    cambios = _datos_formulario(request.POST, tipo, creando=False)
    try:
        doc = cat.actualizar(content_id, cambios)
    except CatalogoError as e:
        mostrado = {**actual, **{k: v for k, v in cambios.items() if v is not None}}
        return render(request, "catalog/admin_formulario.html",
                      _contexto_formulario(mostrado, tipo, _detalle_errores(e)), status=e.status_http)
    messages.success(request, f"«{doc.get('title')}» se actualizó.")
    return redirect("catalogo_admin")
