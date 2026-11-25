import bcrypt
from django.db import connection
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from cineconecta.mongo import db

from . import perfiles


def login_view(request):
    error = None

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        with connection.cursor() as cur:
            cur.execute(
                'SELECT accountId, fullName, passwordHash FROM accounts WHERE LOWER(email) = %s',
                [email],
            )
            cuenta = cur.fetchone()

        # bcrypt.checkpw toma la sal que viene dentro del hash guardado,
        # vuelve a calcular el hash de la contraseña escrita y los compara.
        if cuenta and bcrypt.checkpw(password.encode(), cuenta[2].encode()):
            request.session.flush()  # borra cualquier sesión anterior (por ejemplo, de administrador)
            request.session['account_id'] = cuenta[0]
            request.session['account_name'] = cuenta[1]
            return redirect('home')

        # Mismo mensaje si el correo no existe o si la contraseña está mal,
        # para no revelar qué correos están registrados.
        error = 'Credenciales inválidas'

    return render(request, 'accounts/login.html', {'error': error, 'titulo': 'Iniciar sesión'})


def admin_login_view(request):
    """Login de administradores (RF-ADM01). Los administradores están en MongoDB."""
    error = None

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        admin = db.admins.find_one({'email': email})

        if admin and bcrypt.checkpw(password.encode(), admin['passwordHash'].encode()):
            request.session.flush()  # un administrador no conserva la sesión de un cliente
            # Las vistas de administración revisan este valor en el servidor (RNF02).
            request.session['admin_id'] = admin['_id']
            request.session['admin_email'] = admin['email']
            return redirect('home')

        error = 'Credenciales inválidas'

    return render(request, 'accounts/login.html', {'error': error, 'titulo': 'Acceso de administradores'})


def logout_view(request):
    if request.method == 'POST':
        request.session.flush()
    return redirect('home')


# ---------------------------------------------------------------- Perfiles

def perfiles_view(request):
    """Lista los perfiles activos y permite crear uno nuevo."""
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    error, status = None, 200
    if request.method == 'POST':
        try:
            perfiles.crear_perfil(account_id, request.POST.get('name'), request.POST.get('max_age'))
            return redirect('perfiles')
        except perfiles.PerfilRechazado as e:
            error, status = str(e), e.status

    return render(request, 'accounts/perfiles.html', {
        'perfiles': perfiles.perfiles_activos(account_id),
        'clasificaciones': perfiles.CLASIFICACIONES,
        'error': error,
    }, status=status)


def perfil_editar_view(request, profile_id):
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    perfil = perfiles.obtener_perfil(account_id, profile_id)
    if not perfil:
        # 404 tanto si no existe como si es de otra cuenta (RF-CUE06).
        raise Http404()

    error, status = None, 200
    if request.method == 'POST':
        try:
            perfiles.editar_perfil(account_id, profile_id, request.POST.get('name'), request.POST.get('max_age'))
            return redirect('perfiles')
        except perfiles.PerfilRechazado as e:
            error, status = str(e), e.status

    return render(request, 'accounts/perfil_editar.html', {
        'perfil': perfil,
        'clasificaciones': perfiles.CLASIFICACIONES,
        'error': error,
    }, status=status)


@require_POST
def perfil_desactivar_view(request, profile_id):
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')
    try:
        perfiles.desactivar_perfil(account_id, profile_id)
    except perfiles.PerfilRechazado:
        raise Http404()
    if request.session.get('profile_id') == profile_id:
        del request.session['profile_id']
    return redirect('perfiles')


@require_POST
def perfil_seleccionar_view(request, profile_id):
    """Guarda el perfil elegido en la sesión; Mi lista y la reproducción lo usan."""
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')
    perfil = perfiles.obtener_perfil(account_id, profile_id)
    if not perfil:
        raise Http404()
    request.session['profile_id'] = perfil['id']
    request.session['profile_name'] = perfil['name']
    return redirect('home')
