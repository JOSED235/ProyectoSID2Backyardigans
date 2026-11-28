"""Vistas de Mi lista (RF-VIS01, RF-VIS02, RNF06)."""

import logging
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.db import DatabaseError
from pymongo.errors import PyMongoError
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from cineconecta.mongo import db
from . import services

logger = logging.getLogger(__name__)


def _es_json(request):
    return (
        request.GET.get('formato') == 'json'
        or request.headers.get('x-requested-with') == 'XMLHttpRequest'
        or 'application/json' in request.headers.get('accept', '')
    )



def _error_pantalla(request, mensaje, status, titulo='No se pudo completar la acción'):
    """Página de error legible (no JSON ni texto plano) con el mismo código HTTP y un enlace para volver."""
    volver = request.META.get('HTTP_REFERER')
    if not url_has_allowed_host_and_scheme(volver, allowed_hosts={request.get_host()}):
        volver = reverse('mi_lista')
    return render(request, 'error.html', {'titulo': titulo, 'mensaje': mensaje, 'volver': volver},
                  status=status)


def manejar_fallos_bd(vista):
    @wraps(vista)
    def protegida(request, *args, **kwargs):
        try:
            return vista(request, *args, **kwargs)
        except (DatabaseError, PyMongoError):
            logger.exception("Fallo de base de datos en la vista %s", vista.__name__)
            mensaje = "El servicio no está disponible temporalmente. Inténtelo más tarde."
            if _es_json(request):
                return JsonResponse({'error': mensaje}, status=503)
            return _error_pantalla(request, mensaje, 503, 'Servicio no disponible')

    return protegida


@manejar_fallos_bd
def mi_lista_view(request):
    """Muestra Mi lista del perfil seleccionado (RF-VIS02)."""
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    perfiles = services.listar_perfiles_activos(account_id)
    if not perfiles:
        return render(request, 'viewing/mi_lista.html', {
            'error': 'La cuenta no tiene perfiles activos.',
            'perfiles': [],
            'items': [],
        })

    # Perfil seleccionado por parámetro, por sesión o el primero activo
    perfil_id_raw = request.GET.get('perfil_id') or request.session.get('profile_id')
    perfil_id = None
    if perfil_id_raw:
        try:
            perfil_id = int(perfil_id_raw)
        except ValueError:
            pass

    if not perfil_id or not any(p['id'] == perfil_id for p in perfiles):
        perfil_id = perfiles[0]['id']

    request.session['profile_id'] = perfil_id
    perfil_actual = next((p for p in perfiles if p['id'] == perfil_id), None)

    try:
        items = services.obtener_mi_lista(perfil_id, account_id)
    except services.ReferenciaInvalida as e:
        return _error_pantalla(request, str(e), 422)
    except services.PerfilNoAutorizado as e:
        return _error_pantalla(request, str(e), 403)

    if _es_json(request):
        return JsonResponse({
            'perfil_id': perfil_id,
            'items': [
                {
                    'content_id': it['content_id'],
                    'title': it['title'],
                    'disponible': it['disponible'],
                    'status': it['status'],
                    'type': it['type'],
                }
                for it in items
            ],
        })

    # Contenidos para el selector de agregar en la interfaz
    contenidos_catalogo = [
        {
            'id': c['_id'],
            'title': c.get('title', 'Sin título'),
            'status': c.get('status', 'UNKNOWN'),
            'type': c.get('type', ''),
        }
        for c in db.contents.find(
            {'status': 'PUBLISHED', 'ageRating': {'$lte': perfil_actual['max_age_rating']},
             '_id': {'$nin': [it['content_id'] for it in items]}},
            {'_id': 1, 'title': 1, 'status': 1, 'type': 1},
        ).sort('titleSearch', 1)
    ]

    return render(request, 'viewing/mi_lista.html', {
        'perfiles': perfiles,
        'perfil_actual': perfil_actual,
        'items': items,
        'contenidos_catalogo': contenidos_catalogo,
    })


@manejar_fallos_bd
def agregar_mi_lista_view(request):
    """Agrega un contenido a Mi lista (RF-VIS01, RNF06)."""
    account_id = request.session.get('account_id')
    if not account_id:
        if _es_json(request):
            return HttpResponseForbidden('Debe iniciar sesión.')
        return redirect('login')

    if request.method != 'POST':
        return HttpResponse('Método no permitido', status=405)

    perfil_id_raw = request.POST.get('perfil_id') or request.session.get('profile_id')
    content_id = (request.POST.get('content_id') or '').strip()

    try:
        perfil_id = int(perfil_id_raw)
    except (TypeError, ValueError):
        if _es_json(request):
            return JsonResponse({'error': 'ID de perfil inválido.'}, status=422)
        return _error_pantalla(request, 'Seleccione un perfil válido.', 422)

    try:
        services.agregar_a_mi_lista(perfil_id, content_id, account_id)
        if _es_json(request):
            return JsonResponse({'mensaje': 'Contenido agregado a Mi lista.'}, status=201)
        messages.success(request, 'Contenido agregado a Mi lista.')
    except services.ReferenciaInvalida as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=422)
        return _error_pantalla(request, str(e), 422)
    except services.AutorizacionDenegada as e:
        if _es_json(request):
            return JsonResponse({'error': e.detalle, 'motivo': e.motivo}, status=403)
        return _error_pantalla(request, e.detalle, 403, 'No se agregó a Mi lista')
    except services.ContenidoDuplicado as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=409)
        return _error_pantalla(request, str(e), 409)
    except services.PerfilNoAutorizado as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=403)
        return _error_pantalla(request, str(e), 403)

    return redirect(f"{reverse('mi_lista')}?perfil_id={perfil_id}")


@manejar_fallos_bd
def retirar_mi_lista_view(request):
    """Retira un contenido de Mi lista (RF-VIS01)."""
    account_id = request.session.get('account_id')
    if not account_id:
        if _es_json(request):
            return HttpResponseForbidden('Debe iniciar sesión.')
        return redirect('login')

    if request.method != 'POST':
        return HttpResponse('Método no permitido', status=405)

    perfil_id_raw = request.POST.get('perfil_id') or request.session.get('profile_id')
    content_id = (request.POST.get('content_id') or '').strip()

    try:
        perfil_id = int(perfil_id_raw)
    except (TypeError, ValueError):
        if _es_json(request):
            return JsonResponse({'error': 'ID de perfil inválido.'}, status=422)
        return _error_pantalla(request, 'Seleccione un perfil válido.', 422)

    try:
        services.retirar_de_mi_lista(perfil_id, content_id, account_id)
        if _es_json(request):
            return JsonResponse({'mensaje': 'Contenido retirado de Mi lista.'}, status=200)
        messages.success(request, 'Contenido retirado de Mi lista.')
    except services.ReferenciaInvalida as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=422)
        return _error_pantalla(request, str(e), 422)
    except services.PerfilNoAutorizado as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=403)
        return _error_pantalla(request, str(e), 403)

    return redirect(f"{reverse('mi_lista')}?perfil_id={perfil_id}")


@manejar_fallos_bd
def autorizar_reproduccion_view(request):
    """Verifica y autoriza la reproducción antes de iniciar sesión (RF-VIS03, RF-VIS04, RNF06)."""
    account_id = request.session.get('account_id')
    if not account_id:
        return JsonResponse({'error': 'Debe iniciar sesión.'}, status=403)

    perfil_id_raw = (
        request.GET.get('perfil_id')
        or request.POST.get('perfil_id')
        or request.session.get('profile_id')
    )
    content_id = (request.GET.get('content_id') or request.POST.get('content_id') or '').strip()
    episode_id = (request.GET.get('episode_id') or request.POST.get('episode_id') or '').strip() or None

    try:
        perfil_id = int(perfil_id_raw)
    except (TypeError, ValueError):
        return JsonResponse({'error': 'ID de perfil inválido o no especificado.'}, status=422)

    try:
        resultado = services.verificar_autorizacion_reproduccion(
            account_id, perfil_id, content_id, episode_id
        )
        return JsonResponse(resultado, status=200)
    except services.AutorizacionDenegada as e:
        return JsonResponse({
            'autorizado': False,
            'motivo': e.motivo,
            'detalle': e.detalle,
        }, status=403)
    except services.ContenidoRetirado as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=409)
        messages.error(request, str(e))
        return _error_pantalla(request, str(e), 409)
    except services.SerieSinEpisodio as e:
        return JsonResponse({'error': str(e)}, status=400)
    except services.ReferenciaInvalida as e:
        return JsonResponse({'error': str(e)}, status=422)
    except services.PerfilNoAutorizado as e:
        return JsonResponse({'error': str(e)}, status=403)


@manejar_fallos_bd
def iniciar_reproduccion_view(request):
    """Inicia una nueva sesión de reproducción simulada tras validar autorización (RF-VIS05, RF-VIS06)."""
    account_id = request.session.get('account_id')
    if not account_id:
        if _es_json(request):
            return JsonResponse({'error': 'Debe iniciar sesión.'}, status=403)
        return redirect('login')

    if request.method != 'POST':
        return HttpResponse('Método no permitido', status=405)

    perfil_id_raw = (
        request.POST.get('perfil_id')
        or request.session.get('profile_id')
    )
    content_id = (request.POST.get('content_id') or '').strip()
    episode_id = (request.POST.get('episode_id') or '').strip() or None

    try:
        perfil_id = int(perfil_id_raw)
    except (TypeError, ValueError):
        if _es_json(request):
            return JsonResponse({'error': 'ID de perfil inválido o no especificado.'}, status=422)
        return _error_pantalla(request, 'Seleccione un perfil antes de reproducir.', 422, 'No se pudo reproducir')

    try:
        sesion = services.iniciar_sesion_reproduccion(account_id, perfil_id, content_id, episode_id)
        if _es_json(request):
            return JsonResponse({
                'session_id': sesion['_id'],
                'state': sesion['state'],
                'last_position_seconds': sesion['lastPositionSeconds'],
                'duration_seconds': sesion['durationSeconds'],
                'watched_seconds': sesion['watchedSeconds'],
                'completed': sesion['completed'],
                'title': sesion.get('title'),
            }, status=201)
        return redirect('reproductor', session_id=sesion['_id'])
    except services.AutorizacionDenegada as e:
        if _es_json(request):
            return JsonResponse({'autorizado': False, 'motivo': e.motivo, 'detalle': e.detalle}, status=403)
        return _error_pantalla(request, e.detalle, 403, 'No se pudo reproducir')
    except (services.ContenidoRetirado, services.SerieSinEpisodio, services.ReferenciaInvalida,
            services.PerfilNoAutorizado) as e:
        status = {services.ContenidoRetirado: 409, services.SerieSinEpisodio: 400,
                  services.ReferenciaInvalida: 422, services.PerfilNoAutorizado: 403}[type(e)]
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=status)
        return _error_pantalla(request, str(e), status, 'No se pudo reproducir')


@manejar_fallos_bd
def reproductor_view(request, session_id):
    """Interfaz del reproductor simulado con controles de reproducción (RF-VIS05)."""
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    try:
        sesion = services.obtener_sesion(session_id, account_id)
    except services.ReferenciaInvalida as e:
        return _error_pantalla(request, str(e), 422)
    except services.PerfilNoAutorizado as e:
        return _error_pantalla(request, str(e), 403)

    porcentaje = 0
    if sesion.get('durationSeconds', 0) > 0:
        porcentaje = round((sesion.get('lastPositionSeconds', 0) / sesion['durationSeconds']) * 100, 1)

    return render(request, 'viewing/reproductor.html', {
        'sesion': sesion,
        'porcentaje': porcentaje,
    })


@manejar_fallos_bd
def control_reproduccion_view(request):
    """Procesa eventos START, PAUSE, SEEK, END sobre una sesión activa (RF-VIS05, RF-VIS07, RF-VIS09)."""
    account_id = request.session.get('account_id')
    if not account_id:
        if _es_json(request):
            return JsonResponse({'error': 'Debe iniciar sesión.'}, status=403)
        return redirect('login')

    if request.method != 'POST':
        return HttpResponse('Método no permitido', status=405)

    session_id = (request.POST.get('session_id') or '').strip()
    control = (request.POST.get('control') or '').strip()
    seek_seconds = request.POST.get('seek_seconds') or request.POST.get('seekSeconds')
    # Solo las pruebas automáticas (DEBUG) pueden fijar los segundos; si no, el cliente podría inflar watchedSeconds.
    simulated_seconds = request.POST.get('simulated_seconds') if settings.DEBUG else None

    try:
        res = services.procesar_control_reproduccion(
            account_id, session_id, control, seek_seconds, simulated_seconds
        )
        if _es_json(request):
            return JsonResponse(res, status=200)
        messages.success(request, {
            'START': 'Reproducción reanudada.', 'PAUSE': 'Reproducción en pausa.',
            'SEEK': f'Se saltó al segundo {seek_seconds}.', 'END': 'Reproducción finalizada.',
        }.get(control.upper(), 'Control aplicado.'))
        return redirect('reproductor', session_id=session_id)
    except services.TransicionInvalida as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=409)
        messages.error(request, str(e))
        return redirect('reproductor', session_id=session_id)
    except services.ReferenciaInvalida as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=422)
        return _error_pantalla(request, str(e), 422)
    except services.PerfilNoAutorizado as e:
        if _es_json(request):
            return JsonResponse({'error': str(e)}, status=403)
        return _error_pantalla(request, str(e), 403)


@manejar_fallos_bd
def continuar_viendo_view(request):
    """Muestra los contenidos pendientes del perfil seleccionado (RF-VIS08, RF-VIS11)."""
    account_id = request.session.get('account_id')
    if not account_id:
        if _es_json(request):
            return JsonResponse({'error': 'Debe iniciar sesión.'}, status=403)
        return redirect('login')

    perfiles = services.listar_perfiles_activos(account_id)
    if not perfiles:
        if _es_json(request):
            return JsonResponse({'perfil_id': None, 'items': []})
        return render(request, 'viewing/continuar_viendo.html', {
            'error': 'La cuenta no tiene perfiles activos.',
            'perfiles': [],
            'items': [],
        })

    perfil_id_raw = request.GET.get('perfil_id') or request.session.get('profile_id')
    try:
        perfil_id = int(perfil_id_raw)
    except (TypeError, ValueError):
        perfil_id = None

    if not any(p['id'] == perfil_id for p in perfiles):
        perfil_id = perfiles[0]['id']

    request.session['profile_id'] = perfil_id
    perfil_actual = next(p for p in perfiles if p['id'] == perfil_id)

    try:
        items = services.obtener_continuar_viendo(perfil_id, account_id)
    except services.ReferenciaInvalida as e:
        return JsonResponse({'error': str(e)}, status=422) if _es_json(request) else _error_pantalla(request, str(e), 422)
    except services.PerfilNoAutorizado as e:
        return JsonResponse({'error': str(e)}, status=403) if _es_json(request) else _error_pantalla(request, str(e), 403)

    if _es_json(request):
        return JsonResponse({
            'perfil_id': perfil_id,
            'items': items,
        }, json_dumps_params={'default': str})

    return render(request, 'viewing/continuar_viendo.html', {
        'perfiles': perfiles,
        'perfil_actual': perfil_actual,
        'items': items,
    })
