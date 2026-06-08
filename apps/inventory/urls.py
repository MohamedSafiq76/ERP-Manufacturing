"""
URL configuration for the Inventory Management module.

Uses DRF's DefaultRouter for ViewSet-based endpoints and
``path()`` for the action-based adjustment/transfer endpoints.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = 'inventory'

router = DefaultRouter()
router.register(r'warehouses', views.WarehouseViewSet, basename='warehouse')
router.register(r'stock-items', views.StockItemViewSet, basename='stockitem')
router.register(r'stock-movements', views.StockMovementViewSet, basename='stockmovement')

urlpatterns = [
    # Router-generated ViewSet URLs
    path('', include(router.urls)),

    # Action endpoints
    path('adjust/', views.StockAdjustmentView.as_view(), name='stock-adjust'),
    path('transfer/', views.StockTransferView.as_view(), name='stock-transfer'),
]
