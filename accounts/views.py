from datetime import timezone

import bcrypt
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, connection
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from cineconecta.mongo import db

from . import perfiles

# Hash de relleno: si el correo no existe se compara igual, así la respuesta tarda lo mismo
# y no revela qué correos están registrados.
_HASH_RELLENO = bcrypt.hashpw(b'relleno', bcrypt.gensalt(12))


def _clave_valida(password, password_hash):
    """bcrypt.checkpw siempre se ejecuta, exista o no la cuenta."""
    ok = bcrypt.checkpw(password.encode(), password_hash.encode() if password_hash else _HASH_RELLENO)
    return ok and password_hash is not None


@sensitive_post_parameters('password')  # si hay un error, Django no muestra la contraseña en el reporte
def registro_view(request):
    """Registro de cuentas (RF-CUE01 a 03)."""
    error, status = None, 200
    datos = {'full_name': '', 'email': ''}

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        datos = {'full_name': full_name, 'email': email}

        try:
            validate_email(email)
            correo_valido = len(email) <= 254
        except ValidationError:
            correo_valido = False

        if not 1 <= len(full_name) <= 150:
            error, status = 'El nombre debe tener entre 1 y 150 caracteres.', 400
        elif not correo_valido:
            error, status = 'Correo no válido.', 400
        elif len(password) < 8:
            error, status = 'La contraseña debe tener al menos 8 caracteres.', 400
        else:
            # Se guarda solo el hash. gensalt(12) crea una sal aleatoria con costo 12,
            # y bcrypt la incluye dentro del hash (RF-CUE03).
            password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()
            try:
                with connection.cursor() as cur:
                    cur.execute(
                        'INSERT INTO accounts (fullName, email, passwordHash) VALUES (%s, %s, %s)'
                        ' RETURNING accountId',
                        [full_name, email, password_hash],
                    )
                    account_id = cur.fetchone()[0]
            except IntegrityError:
                # ux_accounts_email_ci: el correo ya existe, sin importar mayúsculas (RF-CUE02).
                error, status = 'El correo ya está registrado.', 409
            else:
                request.session.flush()
                request.session['account_id'] = account_id
                request.session['account_name'] = full_name
                return redirect('home')

    return render(request, 'accounts/registro.html', {'error': error, 'datos': datos}, status=status)


@sensitive_post_parameters('password')
def login_view(request):
    error, status = None, 200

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
        if _clave_valida(password, cuenta[2] if cuenta else None):
            request.session.flush()  # borra cualquier sesión anterior (por ejemplo, de administrador)
            request.session['account_id'] = cuenta[0]
            request.session['account_name'] = cuenta[1]
            return redirect('home')

        # Mismo mensaje si el correo no existe o si la contraseña está mal,
        # para no revelar qué correos están registrados.
        error, status = 'Credenciales inválidas', 401

    return render(request, 'accounts/login.html', {'error': error, 'titulo': 'Iniciar sesión'}, status=status)


def historial_view(request):
    """Historial de suscripciones y pagos de la cuenta (RF-CUE05)."""
    # La cuenta sale de la sesión, nunca de la URL: solo se ve el historial propio (RF-CUE06).
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    with connection.cursor() as cur:
        cur.execute(
            "SELECT s.subscriptionId, pl.name, pl.price, s.startsAt, s.endsAt,"
            "       CASE WHEN s.startsAt <= LOCALTIMESTAMP AND LOCALTIMESTAMP < s.endsAt"
            "            THEN 'VIGENTE' ELSE 'VENCIDA' END,"
            "       p.paymentId, p.amount, p.paidAt, p.reference"
            " FROM subscriptions s"
            " JOIN plans pl ON pl.planId = s.planId"
            " LEFT JOIN payments p ON p.subscriptionId = s.subscriptionId"
            " WHERE s.accountId = %s"
            " ORDER BY s.startsAt DESC",
            [account_id],
        )
        filas = cur.fetchall()

    # Las fechas se guardan en UTC sin zona; se marcan como UTC y la plantilla
    # las muestra en hora de Colombia (TIME_ZONE).
    utc = lambda f: f.replace(tzinfo=timezone.utc) if f else None
    suscripciones = [
        {'id': f[0], 'plan': f[1], 'precio': f[2], 'inicio': utc(f[3]), 'fin': utc(f[4]), 'estado': f[5],
         'pago_id': f[6], 'monto': f[7], 'pagado': utc(f[8]), 'referencia': f[9]}
        for f in filas
    ]
    return render(request, 'accounts/historial.html', {'suscripciones': suscripciones})


@sensitive_post_parameters('password')
def admin_login_view(request):
    """Login de administradores (RF-ADM01). Los administradores están en MongoDB."""
    error, status = None, 200

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')

        admin = db.admins.find_one({'email': email})

        if _clave_valida(password, admin['passwordHash'] if admin else None):
            request.session.flush()  # un administrador no conserva la sesión de un cliente
            # Las vistas de administración revisan este valor en el servidor (RNF02).
            request.session['admin_id'] = admin['_id']
            request.session['admin_email'] = admin['email']
            return redirect('home')

        error, status = 'Credenciales inválidas', 401

    return render(request, 'accounts/login.html', {'error': error, 'titulo': 'Acceso de administradores'},
                  status=status)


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
        request.session.pop('profile_name', None)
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
