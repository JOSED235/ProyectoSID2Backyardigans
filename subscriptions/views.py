import csv
from datetime import date

from django.contrib import messages
from django.http import HttpResponse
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


def informe_ingresos_view(request):
    """Ingresos por plan (RF-ADM03) con filtro de fechas y exportación a CSV (RF-ADM05)."""
    # Autorización en el servidor (RNF02). admin_id lo guarda el login de administradores.
    if not request.session.get('admin_id'):
        return render(request, 'error.html', {'titulo': 'Acceso solo para administradores', 'mensaje': 'Esta página es solo para administradores. Entre con una cuenta de administración.', 'volver': '/'}, status=403)

    desde_txt = request.GET.get('desde', '')
    hasta_txt = request.GET.get('hasta', '')
    contexto = {'desde': desde_txt, 'hasta': hasta_txt}
    if not desde_txt:
        return render(request, 'subscriptions/informe_ingresos.html', contexto)

    try:
        desde = date.fromisoformat(desde_txt)
        hasta = date.fromisoformat(hasta_txt) if hasta_txt else None
    except ValueError:
        contexto['error'] = 'Use fechas con formato AAAA-MM-DD.'
        return render(request, 'subscriptions/informe_ingresos.html', contexto)
    if hasta is not None and hasta <= desde:
        contexto['error'] = 'La fecha final debe ser posterior a la inicial.'
        return render(request, 'subscriptions/informe_ingresos.html', contexto)

    filas, total = services.informe_ingresos(desde, hasta)

    if request.GET.get('formato') == 'csv':
        respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
        respuesta['Content-Disposition'] = f'attachment; filename="ingresos_{desde_txt}_{hasta_txt or "hoy"}.csv"'
        w = csv.writer(respuesta)
        w.writerow(['planId', 'planName', 'totalRecaudado', 'suscripcionesAdquiridas'])
        for f in filas:
            w.writerow([f['plan_id'], f['plan'], f['total'], f['suscripciones']])
        w.writerow(['', 'Total general', total, sum(f['suscripciones'] for f in filas)])
        return respuesta

    contexto.update(filas=filas, total=total, total_suscripciones=sum(f['suscripciones'] for f in filas))
    return render(request, 'subscriptions/informe_ingresos.html', contexto)
