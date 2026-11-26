from django.urls import path

from . import views

urlpatterns = [
    path('registro/', views.registro_view, name='registro'),
    path('login/', views.login_view, name='login'),
    path('admin/login/', views.admin_login_view, name='admin_login'),
    path('logout/', views.logout_view, name='logout'),
    path('historial/', views.historial_view, name='historial'),
    path('perfiles/', views.perfiles_view, name='perfiles'),
    path('perfiles/<int:profile_id>/editar/', views.perfil_editar_view, name='perfil_editar'),
    path('perfiles/<int:profile_id>/desactivar/', views.perfil_desactivar_view, name='perfil_desactivar'),
    path('perfiles/<int:profile_id>/seleccionar/', views.perfil_seleccionar_view, name='perfil_seleccionar'),
]
