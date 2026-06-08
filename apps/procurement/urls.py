"""
Procurement URL configuration using DRF DefaultRouter.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = 'procurement'

router = DefaultRouter()
router.register(r'suppliers', views.SupplierViewSet, basename='supplier')
router.register(
    r'requisitions',
    views.PurchaseRequisitionViewSet,
    basename='requisition',
)
router.register(
    r'purchase-orders',
    views.PurchaseOrderViewSet,
    basename='purchase-order',
)
router.register(
    r'goods-receipts',
    views.GoodsReceiptViewSet,
    basename='goods-receipt',
)

urlpatterns = [
    path('', include(router.urls)),
]
