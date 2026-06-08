"""
Inventory Management views.

Provides:
- WarehouseViewSet     – full CRUD for warehouses
- StockItemViewSet     – read-only stock positions with filtering
- StockMovementViewSet – read-only audit trail of stock movements
- StockAdjustmentView  – POST endpoint for manual stock adjustments
- StockTransferView    – POST endpoint for inter-warehouse transfers
"""
from rest_framework import mixins, status
from rest_framework.generics import CreateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet, ModelViewSet

from core.mixins import TenantViewMixin
from core.permissions import ModulePermission

from . import services
from .models import StockItem, StockMovement, Warehouse
from .serializers import (
    StockAdjustmentSerializer,
    StockItemSerializer,
    StockMovementSerializer,
    StockTransferSerializer,
    WarehouseSerializer,
)


# ------------------------------------------------------------------
# Warehouse CRUD
# ------------------------------------------------------------------

class WarehouseViewSet(TenantViewMixin, ModelViewSet):
    """
    ViewSet providing full CRUD for warehouses.

    Endpoints:
        GET    /warehouses/          – list warehouses
        POST   /warehouses/          – create a warehouse
        GET    /warehouses/{id}/     – retrieve a warehouse
        PUT    /warehouses/{id}/     – full update
        PATCH  /warehouses/{id}/     – partial update
        DELETE /warehouses/{id}/     – delete a warehouse
    """

    queryset = Warehouse.objects.all()
    serializer_class = WarehouseSerializer
    module_name = 'inventory'
    permission_classes = [IsAuthenticated, ModulePermission]
    search_fields = ['code', 'name', 'manager_name']
    filterset_fields = ['is_active']


# ------------------------------------------------------------------
# Stock Items (read-only)
# ------------------------------------------------------------------

class StockItemViewSet(
    TenantViewMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    GenericViewSet,
):
    """
    Read-only view of current stock positions.

    Supports filtering:
        ?warehouse=<id>   – filter by warehouse
        ?product=<id>     – filter by product
        ?low_stock=true   – show only items at or below reorder level
    """

    queryset = StockItem.objects.select_related('product', 'warehouse').all()
    serializer_class = StockItemSerializer
    module_name = 'inventory'
    permission_classes = [IsAuthenticated, ModulePermission]

    def get_queryset(self):
        qs = super().get_queryset()

        # Filter by warehouse
        warehouse_id = self.request.query_params.get('warehouse')
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)

        # Filter by product
        product_id = self.request.query_params.get('product')
        if product_id:
            qs = qs.filter(product_id=product_id)

        # Filter for low-stock items
        low_stock = self.request.query_params.get('low_stock', '').lower()
        if low_stock in ('true', '1', 'yes'):
            # Use a list comprehension post-filter because is_low_stock
            # depends on the product's reorder_level (not a DB column).
            # For large datasets this should be replaced with an annotated
            # query; acceptable for ERP-scale data.
            qs_list = list(qs)
            low_stock_ids = [item.pk for item in qs_list if item.is_low_stock]
            qs = qs.filter(pk__in=low_stock_ids)

        return qs


# ------------------------------------------------------------------
# Stock Movements (read-only audit trail)
# ------------------------------------------------------------------

class StockMovementViewSet(
    TenantViewMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    GenericViewSet,
):
    """
    Read-only audit trail of all stock movements.

    Supports filtering:
        ?warehouse=<id>        – filter by warehouse
        ?product=<id>          – filter by product
        ?movement_type=<type>  – filter by movement type
    """

    queryset = StockMovement.objects.select_related('product', 'warehouse').all()
    serializer_class = StockMovementSerializer
    module_name = 'inventory'
    permission_classes = [IsAuthenticated, ModulePermission]

    def get_queryset(self):
        qs = super().get_queryset()

        warehouse_id = self.request.query_params.get('warehouse')
        if warehouse_id:
            qs = qs.filter(warehouse_id=warehouse_id)

        product_id = self.request.query_params.get('product')
        if product_id:
            qs = qs.filter(product_id=product_id)

        movement_type = self.request.query_params.get('movement_type')
        if movement_type:
            qs = qs.filter(movement_type=movement_type)

        return qs


# ------------------------------------------------------------------
# Action endpoints
# ------------------------------------------------------------------

class StockAdjustmentView(TenantViewMixin, CreateAPIView):
    """
    POST endpoint for manual stock adjustments.

    Accepts a product, warehouse, quantity (+ or −), and optional notes.
    Delegates to ``services.adjust_stock`` and returns the created
    ``StockMovement`` record.
    """

    serializer_class = StockAdjustmentSerializer
    module_name = 'inventory'
    permission_classes = [IsAuthenticated, ModulePermission]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        company = self.get_company()

        try:
            movement = services.adjust_stock(
                company=company,
                product=serializer.validated_data['product'],
                warehouse=serializer.validated_data['warehouse'],
                quantity=serializer.validated_data['quantity'],
                movement_type='adjustment',
                notes=serializer.validated_data.get('notes', ''),
                user=request.user,
            )
        except ValueError as exc:
            return Response(
                {'detail': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            StockMovementSerializer(movement).data,
            status=status.HTTP_201_CREATED,
        )


class StockTransferView(TenantViewMixin, CreateAPIView):
    """
    POST endpoint for inter-warehouse stock transfers.

    Accepts a product, source warehouse, destination warehouse, and
    quantity.  Delegates to ``services.transfer_stock`` and returns
    both outbound and inbound ``StockMovement`` records.
    """

    serializer_class = StockTransferSerializer
    module_name = 'inventory'
    permission_classes = [IsAuthenticated, ModulePermission]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        company = self.get_company()

        try:
            out_movement, in_movement = services.transfer_stock(
                company=company,
                product=serializer.validated_data['product'],
                from_warehouse=serializer.validated_data['from_warehouse'],
                to_warehouse=serializer.validated_data['to_warehouse'],
                quantity=serializer.validated_data['quantity'],
                user=request.user,
            )
        except ValueError as exc:
            return Response(
                {'detail': str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                'outbound': StockMovementSerializer(out_movement).data,
                'inbound': StockMovementSerializer(in_movement).data,
            },
            status=status.HTTP_201_CREATED,
        )
