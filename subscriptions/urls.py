from django.urls import path

from . import views

urlpatterns = [
    path('planes/', views.planes_view, name='planes'),
    path('informes/ingresos/', views.informe_ingresos_view, name='informe_ingresos'),
]
