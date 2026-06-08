"""
Manufacturing URL configuration.

Uses DRF DefaultRouter for automatic route generation from ViewSets.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = 'manufacturing'

router = DefaultRouter()
router.register(
    r'production-orders',
    views.ProductionOrderViewSet,
    basename='productionorder',
)

urlpatterns = [
    path('', include(router.urls)),
]
