"""
Sales views — API endpoints for Customer, SalesOrder, Shipment, and Invoice.
"""
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from core.mixins import TenantViewMixin
from core.permissions import ModulePermission
from core.utils import generate_document_number

from . import services
from .filters import CustomerFilter, InvoiceFilter, SalesOrderFilter
from .models import Customer, Invoice, SalesOrder, Shipment
from .serializers import (
    CreateShipmentSerializer,
    CustomerSerializer,
    GenerateInvoiceSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    SalesOrderDetailSerializer,
    SalesOrderListSerializer,
    ShipmentSerializer,
)


class CustomerViewSet(TenantViewMixin, viewsets.ModelViewSet):
    """CRUD operations for Customers."""
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [permissions.IsAuthenticated, ModulePermission]
    module_name = 'sales'
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = CustomerFilter
    search_fields = ['code', 'name', 'email', 'phone']
    ordering_fields = ['name', 'code', 'created_at']


class SalesOrderViewSet(TenantViewMixin, viewsets.ModelViewSet):
    """
    CRUD operations for Sales Orders.
    Custom actions: confirm.
    """
    queryset = SalesOrder.objects.select_related('customer').prefetch_related('items__product')
    permission_classes = [permissions.IsAuthenticated, ModulePermission]
    module_name = 'sales'
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = SalesOrderFilter
    search_fields = ['so_number', 'customer__name']
    ordering_fields = ['order_date', 'total_amount', 'created_at']

    def get_serializer_class(self):
        if self.action == 'list':
            return SalesOrderListSerializer
        return SalesOrderDetailSerializer

    def perform_create(self, serializer):
        so_number = generate_document_number(
            company=self.get_company(),
            prefix='SO',
            model_class=SalesOrder,
            field_name='so_number',
        )
        serializer.save(
            company=self.get_company(),
            created_by=self.request.user,
            so_number=so_number,
        )

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """Confirm a draft sales order."""
        sales_order = self.get_object()
        try:
            services.confirm_sales_order(sales_order, user=request.user)
            return Response(
                {'message': 'Sales order confirmed successfully.'},
                status=status.HTTP_200_OK,
            )
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ShipmentViewSet(TenantViewMixin, viewsets.ModelViewSet):
    """
    CRUD for Shipments.
    Creation uses a custom serializer to process items and update stock.
    """
    queryset = Shipment.objects.select_related('sales_order', 'warehouse').prefetch_related('items__sales_order_item__product')
    permission_classes = [permissions.IsAuthenticated, ModulePermission]
    module_name = 'sales'
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['shipment_number', 'sales_order__so_number', 'tracking_number']
    ordering_fields = ['shipped_date', 'created_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return CreateShipmentSerializer
        return ShipmentSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            shipment = services.create_shipment(
                sales_order=data['sales_order'],
                warehouse=data['warehouse'],
                shipped_date=data['shipped_date'],
                items_data=data['items_data'],
                tracking_number=data.get('tracking_number', ''),
                user=request.user,
            )
            response_serializer = ShipmentSerializer(shipment)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def ship(self, request, pk=None):
        """Mark a draft shipment as actually shipped."""
        shipment = self.get_object()
        if shipment.status != 'draft':
            return Response(
                {'error': 'Shipment is already shipped or delivered.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        shipment.status = 'shipped'
        shipment.save(update_fields=['status'])
        return Response({'message': 'Shipment marked as shipped.'})

    @action(detail=True, methods=['post'])
    def deliver(self, request, pk=None):
        """Mark a shipment as delivered."""
        shipment = self.get_object()
        if shipment.status != 'shipped':
            return Response(
                {'error': 'Only shipped shipments can be marked as delivered.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        shipment.status = 'delivered'
        shipment.save(update_fields=['status'])
        return Response({'message': 'Shipment marked as delivered.'})


class InvoiceViewSet(TenantViewMixin, viewsets.ModelViewSet):
    """
    CRUD for Invoices.
    Creation uses a custom serializer to generate from a sales order.
    """
    queryset = Invoice.objects.select_related('sales_order', 'customer').prefetch_related('items__product')
    permission_classes = [permissions.IsAuthenticated, ModulePermission]
    module_name = 'sales'
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_class = InvoiceFilter
    search_fields = ['invoice_number', 'sales_order__so_number', 'customer__name']
    ordering_fields = ['invoice_date', 'due_date', 'total_amount', 'created_at']

    def get_serializer_class(self):
        if self.action == 'create':
            return GenerateInvoiceSerializer
        if self.action == 'list':
            return InvoiceListSerializer
        return InvoiceDetailSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            invoice = services.generate_invoice(
                sales_order=data['sales_order'],
                invoice_date=data['invoice_date'],
                due_date=data['due_date'],
                tax_rate=data['tax_rate'],
                user=request.user,
            )
            response_serializer = InvoiceDetailSerializer(invoice)
            return Response(response_serializer.data, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'])
    def mark_paid(self, request, pk=None):
        """Mark an invoice as paid."""
        invoice = self.get_object()
        try:
            services.mark_invoice_paid(invoice)
            return Response({'message': 'Invoice marked as paid.'})
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
