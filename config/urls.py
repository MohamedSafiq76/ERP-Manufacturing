"""
URL configuration for Manufacturing ERP Lite.
"""
from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    # Django Admin
    path('admin/', admin.site.urls),

    # API v1 endpoints
    path('api/v1/company/', include('apps.company.urls')),
    path('api/v1/accounts/', include('apps.accounts.urls')),
    path('api/v1/products/', include('apps.products.urls')),
    path('api/v1/inventory/', include('apps.inventory.urls')),
    path('api/v1/procurement/', include('apps.procurement.urls')),
    path('api/v1/manufacturing/', include('apps.manufacturing.urls')),
    path('api/v1/sales/', include('apps.sales.urls')),
    path('api/v1/dashboard/', include('apps.dashboard.urls')),

    # API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
    path(
        'api/redoc/',
        SpectacularRedocView.as_view(url_name='schema'),
        name='redoc',
    ),

    # DRF browsable API authentication
    path('api-auth/', include('rest_framework.urls')),
]

# Admin site customization
admin.site.site_header = 'Manufacturing ERP Lite'
admin.site.site_title = 'ERP Admin'
admin.site.index_title = 'Administration'
