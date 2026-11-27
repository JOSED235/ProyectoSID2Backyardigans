from django.urls import path

from catalog import views

urlpatterns = [
    path('buscar/', views.buscar_view, name='catalogo_buscar'),
    path('contenido/<str:content_id>/', views.contenido_view, name='catalogo_contenido'),
    path('series/<str:content_id>/', views.serie_view, name='catalogo_serie'),
    path('admin/', views.admin_lista_view, name='catalogo_admin'),
    path('admin/nuevo/', views.admin_nuevo_view, name='catalogo_admin_nuevo'),
    path('admin/contenidos/<str:content_id>/editar/', views.admin_editar_view, name='catalogo_admin_editar'),
    path('admin/contenidos/', views.admin_crear_view, name='catalogo_admin_crear'),
    path('admin/contenidos/<str:content_id>/', views.admin_actualizar_view, name='catalogo_admin_actualizar'),
    path('admin/contenidos/<str:content_id>/publicar/', views.admin_publicar_view, name='catalogo_admin_publicar'),
    path('admin/contenidos/<str:content_id>/retirar/', views.admin_retirar_view, name='catalogo_admin_retirar'),
    path('admin/contenidos/<str:content_id>/atributo/', views.admin_atributo_view, name='catalogo_admin_atributo'),
]
