
from django.urls import path
from . import views

urlpatterns = [
    path('mi-lista/', views.mi_lista_view, name='mi_lista'),
    path('mi-lista/agregar/', views.agregar_mi_lista_view, name='agregar_mi_lista'),
    path('mi-lista/retirar/', views.retirar_mi_lista_view, name='retirar_mi_lista'),
    path('autorizar/', views.autorizar_reproduccion_view, name='autorizar_reproduccion'),
    path('reproducir/iniciar/', views.iniciar_reproduccion_view, name='iniciar_reproduccion'),
    path('reproductor/<str:session_id>/', views.reproductor_view, name='reproductor'),
    path('control/', views.control_reproduccion_view, name='control_reproduccion'),
    path('continuar-viendo/', views.continuar_viendo_view, name='continuar_viendo'),
]
