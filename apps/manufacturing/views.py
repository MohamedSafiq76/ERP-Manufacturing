"""
Manufacturing views — RESTful endpoints for production order management.

All ViewSets use TenantViewMixin for automatic company scoping and
ModulePermission for role-based access control.
"""
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from core.mixins import TenantViewMixin
from core.permissions import ModulePermission

from . import services
from .models import ProductionOrder
from .serializers import (
    ConsumeMaterialSerializer,
    ProductionOrderCreateSerializer,
    ProductionOrderDetailSerializer,
    ProductionOrderListSerializer,
    RecordOutputSerializer,
)


class ProductionOrderViewSet(TenantViewMixin, ModelViewSet):
    """
    ViewSet for managing production orders.

    list:      GET    /api/v1/manufacturing/production-orders/
    create:    POST   /api/v1/manufacturing/production-orders/
    retrieve:  GET    /api/v1/manufacturing/production-orders/{id}/
    confirm:   POST   /api/v1/manufacturing/production-orders/{id}/confirm/
    start:     POST   /api/v1/manufacturing/production-orders/{id}/start/
    consume:   POST   /api/v1/manufacturing/production-orders/{id}/consume/
    produce:   POST   /api/v1/manufacturing/production-orders/{id}/produce/
    complete:  POST   /api/v1/manufacturing/production-orders/{id}/complete/
    """

    module_name = 'manufacturing'
    permission_classes = [IsAuthenticated, ModulePermission]
    queryset = ProductionOrder.objects.select_related(
        'product', 'bom', 'warehouse', 'company', 'created_by',
    ).prefetch_related(
        'consumptions__product',
        'outputs',
    )

    # ---- Serializer routing ------------------------------------------------

    def get_serializer_class(self):
        if self.action == 'list':
            return ProductionOrderListSerializer
        if self.action == 'create':
            return ProductionOrderCreateSerializer
        if self.action == 'consume':
            return ConsumeMaterialSerializer
        if self.action == 'produce':
            return RecordOutputSerializer
        return ProductionOrderDetailSerializer

    # ---- Filtering ---------------------------------------------------------

    def get_queryset(self):
        """Apply optional query-param filters on top of tenant scoping."""
        qs = super().get_queryset()

        # Filter by status
        status_filter = self.request.query_params.get('status')
        if status_filter:
            qs = qs.filter(status=status_filter)

        # Filter by product
        product_id = self.request.query_params.get('product')
        if product_id:
            qs = qs.filter(product_id=product_id)

        # Filter by date range (planned_start_date)
        date_from = self.request.query_params.get('date_from')
        if date_from:
            qs = qs.filter(planned_start_date__gte=date_from)

        date_to = self.request.query_params.get('date_to')
        if date_to:
            qs = qs.filter(planned_start_date__lte=date_to)

        return qs

    # ---- Create (delegates to service) -------------------------------------

    def create(self, request, *args, **kwargs):
        """Create a new production order via the service layer."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        company = self.get_company()
        production_order = services.create_production_order(
            company=company,
            product=serializer.validated_data['product'],
            bom=serializer.validated_data['bom'],
            warehouse=serializer.validated_data['warehouse'],
            quantity_planned=serializer.validated_data['quantity_planned'],
            planned_start_date=serializer.validated_data['planned_start_date'],
            planned_end_date=serializer.validated_data['planned_end_date'],
            user=request.user,
        )

        detail_serializer = ProductionOrderDetailSerializer(production_order)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)

    # ---- Custom Actions ----------------------------------------------------

    @action(detail=True, methods=['post'], url_path='confirm')
    def confirm(self, request, pk=None):
        """
        Confirm a draft production order.
        Transitions status: draft → confirmed.
        """
        production_order = self.get_object()

        if production_order.status != 'draft':
            return Response(
                {'detail': 'Only draft orders can be confirmed.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        production_order.status = 'confirmed'
        production_order.save(update_fields=['status', 'updated_at'])

        serializer = ProductionOrderDetailSerializer(production_order)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='start')
    def start(self, request, pk=None):
        """
        Start production.
        Transitions status: confirmed → in_progress.
        Validates sufficient raw material stock.
        """
        production_order = self.get_object()
        services.start_production(production_order)

        serializer = ProductionOrderDetailSerializer(production_order)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='consume')
    def consume(self, request, pk=None):
        """
        Record raw material consumption.
        Deducts stock from the warehouse via inventory service.
        """
        production_order = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        services.consume_material(
            production_order=production_order,
            material_product=serializer.validated_data['product'],
            quantity=serializer.validated_data['quantity'],
            user=request.user,
        )

        # Return refreshed detail
        production_order.refresh_from_db()
        detail_serializer = ProductionOrderDetailSerializer(production_order)
        return Response(detail_serializer.data)

    @action(detail=True, methods=['post'], url_path='produce')
    def produce(self, request, pk=None):
        """
        Record finished goods output.
        Adds stock to the warehouse via inventory service.
        """
        production_order = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        output = services.record_output(
            production_order=production_order,
            quantity_produced=serializer.validated_data['quantity_produced'],
            user=request.user,
            notes=serializer.validated_data.get('notes', ''),
        )

        # Return refreshed detail
        production_order.refresh_from_db()
        detail_serializer = ProductionOrderDetailSerializer(production_order)
        return Response(detail_serializer.data)

    @action(detail=True, methods=['post'], url_path='complete')
    def complete(self, request, pk=None):
        """
        Complete a production order.
        Transitions status: in_progress → completed.
        """
        production_order = self.get_object()
        services.complete_production(production_order)

        serializer = ProductionOrderDetailSerializer(production_order)
        return Response(serializer.data)
