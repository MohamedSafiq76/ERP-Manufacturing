"""
Sales URL configuration.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    CustomerViewSet,
    InvoiceViewSet,
    SalesOrderViewSet,
    ShipmentViewSet,
)

app_name = 'sales'

router = DefaultRouter()
router.register(r'customers', CustomerViewSet, basename='customer')
router.register(r'orders', SalesOrderViewSet, basename='salesorder')
router.register(r'shipments', ShipmentViewSet, basename='shipment')
router.register(r'invoices', InvoiceViewSet, basename='invoice')

urlpatterns = [
    path('', include(router.urls)),
]
