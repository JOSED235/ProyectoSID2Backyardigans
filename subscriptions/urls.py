from django.urls import path

from . import views

urlpatterns = [
    path('planes/', views.planes_view, name='planes'),
]
