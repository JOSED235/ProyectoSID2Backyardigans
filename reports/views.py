import csv
from datetime import date

from django.http import HttpResponse
from django.shortcuts import render

from .services import formatear_minutos, reporte_consumo


def informe_consumo_view(request):
    if not request.session.get('admin_id'):
        return render(request, 'error.html', {'titulo': 'Acceso solo para administradores', 'mensaje': 'Esta página es solo para administradores. Entre con una cuenta de administración.', 'volver': '/'}, status=403)

    desde_txt = request.GET.get('desde', '')
    hasta_txt = request.GET.get('hasta', '')
    contexto = {'desde': desde_txt, 'hasta': hasta_txt}
    if not desde_txt or not hasta_txt:
        return render(request, 'reports/informe_consumo.html', contexto)

    try:
        desde = date.fromisoformat(desde_txt)
        hasta = date.fromisoformat(hasta_txt)
    except ValueError:
        contexto['error'] = 'Use fechas con formato AAAA-MM-DD.'
        return render(request, 'reports/informe_consumo.html', contexto)

    if hasta < desde:
        contexto['error'] = 'La fecha final no puede ser anterior a la inicial.'
        return render(request, 'reports/informe_consumo.html', contexto)

    filas, total_sesiones, total_segundos = reporte_consumo(desde, hasta)

    if request.GET.get('formato') == 'csv':
        respuesta = HttpResponse(content_type='text/csv; charset=utf-8')
        respuesta['Content-Disposition'] = f'attachment; filename="consumo_{desde_txt}_{hasta_txt}.csv"'
        writer = csv.writer(respuesta)
        writer.writerow([
            'planId', 'planName', 'contentType',
            'sesiones', 'perfilesDistintos',
            'watchedSeconds', 'minutosConsumidos'
        ])

        for fila in filas:
            writer.writerow([
                fila['plan_id'],
                fila['plan'],
                fila['tipo'],
                fila['sesiones'],
                fila['perfiles_distintos'],
                fila['segundos'],
                fila['minutos'],
            ])

        writer.writerow([
            '', 'Total general', '', total_sesiones, '',
            total_segundos, formatear_minutos(total_segundos)
        ])
        return respuesta

    contexto.update(
        filas=filas,
        total_sesiones=total_sesiones,
        total_segundos=total_segundos,
        total_minutos=formatear_minutos(total_segundos),
        consultado=True
    )
    return render(request, 'reports/informe_consumo.html', contexto)
