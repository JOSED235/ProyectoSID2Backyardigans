"""Vistas del catálogo: búsqueda para clientes (RF-BUS) y administración (RF-CAT).

Las respuestas JSON se dan con `?formato=json` o cabecera Accept: application/json.
Errores: 400 con [{field, reason}], 401 sin sesión, 403, 404, 409 y 503 (catalog/errors.py).
"""
import json
from functools import wraps

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from catalog import integracion
from catalog.errors import CatalogoError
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
        if not request.session.get("account_id"):
            return JsonResponse({"error": "NoAutenticado", "message": "Inicie sesión."}, status=401)
        return JsonResponse({"error": "AccesoDenegado", "message": "Solo para administradores."}, status=403)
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

@require_GET
@requiere_cuenta
def buscar_view(request):
    """RF-BUS01..04: /catalogo/buscar/?perfil_id=&q=&type=&genre=&language=&year=&page=&pageSize="""
    account_id = request.session["account_id"]
    g = request.GET
    contexto = {"perfiles": integracion.perfiles_activos(account_id), "params": g, "resultado": None}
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
    """Pantalla de administración: lista, crear o editar con JSON, publicar y retirar."""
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
    """Cuerpo JSON (API) o campo 'documento' del formulario (pantalla)."""
    texto = request.POST.get("documento") if request.POST else request.body.decode("utf-8")
    try:
        datos = json.loads(texto or "{}")
    except json.JSONDecodeError as e:
        from catalog.errors import ErrorValidacion
        raise ErrorValidacion([{"field": "documento", "reason": f"JSON inválido: {e.msg}"}])
    return datos


def _responder_admin(request, accion, exito_status=200):
    """Ejecuta la acción y responde JSON (API) o redirige con mensaje (pantalla)."""
    es_formulario = bool(request.POST)
    try:
        doc = accion()
    except CatalogoError as e:
        if es_formulario:
            detalle = "; ".join(f"{x['field']}: {x['reason']}" for x in getattr(e, "errores", [])) or e.mensaje
            messages.error(request, detalle)
            return redirect("catalogo_admin")
        return _json_error(e)
    if es_formulario:
        messages.success(request, f"{doc.get('title')} ({doc['_id']}): {doc.get('status')}.")
        return redirect("catalogo_admin")
    from catalog.documents import a_detalle
    return JsonResponse(_serializable(a_detalle(doc)), status=exito_status)


@require_POST
@requiere_admin
def admin_crear_view(request):
    return _responder_admin(request, lambda: catalogo_por_defecto().crear(_leer_json(request)), 201)


@require_POST
@requiere_admin
def admin_actualizar_view(request, content_id):
    return _responder_admin(request, lambda: catalogo_por_defecto().actualizar(content_id, _leer_json(request)))


@require_POST
@requiere_admin
def admin_publicar_view(request, content_id):
    return _responder_admin(request, lambda: catalogo_por_defecto().publicar(content_id))


@require_POST
@requiere_admin
def admin_retirar_view(request, content_id):
    return _responder_admin(request, lambda: catalogo_por_defecto().retirar(content_id))


@require_POST
@requiere_admin
def admin_atributo_view(request, content_id):
    """RF-CAT08: {"attributeName": "...", "attributeValue": ...}."""
    def accion():
        datos = _leer_json(request)
        if not isinstance(datos, dict):
            datos = {}
        return catalogo_por_defecto().agregar_atributo(content_id, datos.get("attributeName"),
                                                       datos.get("attributeValue"))
    return _responder_admin(request, accion)
