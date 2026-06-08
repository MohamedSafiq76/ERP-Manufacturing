"""
URL configuration for the Product Catalog & BOMs module.

Registers four ViewSets via DRF's DefaultRouter:
- /categories/  →  CategoryViewSet
- /uom/         →  UnitOfMeasureViewSet
- /products/    →  ProductViewSet
- /boms/        →  BillOfMaterialViewSet
"""
from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views

app_name = 'products'

router = DefaultRouter()
router.register('categories', views.CategoryViewSet, basename='category')
router.register('uom', views.UnitOfMeasureViewSet, basename='unitofmeasure')
router.register('products', views.ProductViewSet, basename='product')
router.register('boms', views.BillOfMaterialViewSet, basename='billofmaterial')

urlpatterns = [
    path('', include(router.urls)),
]
