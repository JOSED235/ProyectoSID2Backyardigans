from django.contrib import messages
from django.shortcuts import redirect, render

from . import services


def planes_view(request):
    """Lista de planes (RF-SUS01) y contratación con pago simulado (RF-SUS02 a 10)."""
    # La cuenta sale de la sesión firmada, nunca del formulario (RNF03).
    account_id = request.session.get('account_id')
    if not account_id:
        return redirect('login')

    if request.method == 'POST':
        try:
            plan_id = int(request.POST.get('plan_id', ''))
        except ValueError:
            messages.error(request, 'Seleccione un plan.')
            return redirect('planes')

        pago_aprobado = request.POST.get('resultado_pago') == 'aprobado'
        try:
            services.contratar(account_id, plan_id, pago_aprobado)
            messages.success(request, 'Pago aprobado. La suscripción quedó activa por 30 días.')
        except services.ContratacionRechazada as e:
            messages.error(request, str(e))
        return redirect('planes')

    return render(request, 'subscriptions/planes.html', {
        'planes': services.listar_planes(),
        'vigente': services.suscripcion_vigente(account_id),
    })
