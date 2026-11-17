import bcrypt
from django.db import connection
from django.shortcuts import redirect, render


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
            request.session['account_id'] = cuenta[0]
            request.session['account_name'] = cuenta[1]
            return redirect('home')

        # Mismo mensaje si el correo no existe o si la contraseña está mal,
        # para no revelar qué correos están registrados.
        error = 'Credenciales inválidas'

    return render(request, 'accounts/login.html', {'error': error})


def logout_view(request):
    if request.method == 'POST':
        request.session.flush()
    return redirect('home')
