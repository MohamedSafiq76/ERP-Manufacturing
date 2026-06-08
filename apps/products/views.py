"""
DRF ViewSets for the Product Catalog & BOMs module.

All viewsets use TenantViewMixin for automatic company scoping and
ModulePermission for role-based access control (module_name = 'products').
"""
from rest_framework import filters
from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet
from django_filters.rest_framework import DjangoFilterBackend

from core.mixins import TenantViewMixin
from core.permissions import ModulePermission

from .filters import ProductFilter
from .models import (
    Category,
    UnitOfMeasure,
    Product,
    BillOfMaterial,
)
from .serializers import (
    CategorySerializer,
    UnitOfMeasureSerializer,
    ProductListSerializer,
    ProductDetailSerializer,
    BillOfMaterialSerializer,
)


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------
class CategoryViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD operations for product categories.

    list:    GET    /api/v1/products/categories/
    create:  POST   /api/v1/products/categories/
    detail:  GET    /api/v1/products/categories/{id}/
    update:  PUT    /api/v1/products/categories/{id}/
    partial: PATCH  /api/v1/products/categories/{id}/
    delete:  DELETE /api/v1/products/categories/{id}/
    """
    queryset = Category.objects.select_related('parent', 'company').all()
    serializer_class = CategorySerializer
    module_name = 'products'
    permission_classes = [IsAuthenticated, ModulePermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']


# ---------------------------------------------------------------------------
# Unit of Measure
# ---------------------------------------------------------------------------
class UnitOfMeasureViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD operations for units of measure.

    list:    GET    /api/v1/products/uom/
    create:  POST   /api/v1/products/uom/
    detail:  GET    /api/v1/products/uom/{id}/
    update:  PUT    /api/v1/products/uom/{id}/
    partial: PATCH  /api/v1/products/uom/{id}/
    delete:  DELETE /api/v1/products/uom/{id}/
    """
    queryset = UnitOfMeasure.objects.select_related('company').all()
    serializer_class = UnitOfMeasureSerializer
    module_name = 'products'
    permission_classes = [IsAuthenticated, ModulePermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'abbreviation']
    ordering_fields = ['name', 'abbreviation']
    ordering = ['name']


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------
class ProductViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD operations for products with rich filtering, search, and ordering.

    list:    GET    /api/v1/products/products/
    create:  POST   /api/v1/products/products/
    detail:  GET    /api/v1/products/products/{id}/
    update:  PUT    /api/v1/products/products/{id}/
    partial: PATCH  /api/v1/products/products/{id}/
    delete:  DELETE /api/v1/products/products/{id}/

    Filters (query params):
        ?product_type=raw_material
        ?category=3
        ?is_active=true
        ?min_price=100&max_price=500
        ?search=bolt
        ?ordering=-created_at
    """
    queryset = Product.objects.select_related(
        'category', 'unit_of_measure', 'company',
    ).all()
    module_name = 'products'
    permission_classes = [IsAuthenticated, ModulePermission]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = ProductFilter
    search_fields = ['name', 'sku']
    ordering_fields = ['name', 'sku', 'created_at']
    ordering = ['name']

    def get_serializer_class(self):
        """Use a lightweight serializer for list, full serializer otherwise."""
        if self.action == 'list':
            return ProductListSerializer
        return ProductDetailSerializer

    def get_queryset(self):
        """
        Extend the base queryset with prefetching for the detail view
        to avoid N+1 queries on BOM items.
        """
        qs = super().get_queryset()
        if self.action == 'retrieve':
            qs = qs.prefetch_related(
                'bom__items__material',
                'bom__items__unit_of_measure',
            )
        return qs


# ---------------------------------------------------------------------------
# Bill of Material
# ---------------------------------------------------------------------------
class BillOfMaterialViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD operations for Bills of Material with nested BOM items.

    list:    GET    /api/v1/products/boms/
    create:  POST   /api/v1/products/boms/
    detail:  GET    /api/v1/products/boms/{id}/
    update:  PUT    /api/v1/products/boms/{id}/
    partial: PATCH  /api/v1/products/boms/{id}/
    delete:  DELETE /api/v1/products/boms/{id}/
    """
    queryset = BillOfMaterial.objects.select_related(
        'product', 'company',
    ).prefetch_related(
        'items__material',
        'items__unit_of_measure',
    ).all()
    serializer_class = BillOfMaterialSerializer
    module_name = 'products'
    permission_classes = [IsAuthenticated, ModulePermission]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['product__name', 'product__sku']
    ordering_fields = ['product__name', 'version', 'created_at']
    ordering = ['-created_at']
