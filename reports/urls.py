from django.urls import path
from . import views

urlpatterns = [
    path('consumo/', views.informe_consumo_view, name='informe_consumo'),
]
