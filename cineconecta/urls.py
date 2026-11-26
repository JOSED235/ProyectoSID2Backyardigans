from django.urls import include, path
from django.views.generic import TemplateView

urlpatterns = [
    path('', TemplateView.as_view(template_name='home.html'), name='home'),
    path('cuenta/', include('accounts.urls')),
    path('suscripcion/', include('subscriptions.urls')),
    path('ver/', include('viewing.urls')),
    path('reportes/', include('reports.urls')),
    path('catalogo/', include('catalog.urls')),
]
