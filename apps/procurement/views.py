"""
Procurement views — ViewSets for Suppliers, Purchase Requisitions,
Purchase Orders, and Goods Receipts.

All ViewSets use TenantViewMixin for automatic tenant scoping and
ModulePermission for role-based access control.
"""
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from core.mixins import TenantViewMixin
from core.permissions import ModulePermission
from core.utils import generate_document_number

from . import services
from .filters import (
    PurchaseOrderFilter,
    PurchaseRequisitionFilter,
    SupplierFilter,
)
from .models import (
    GoodsReceipt,
    PurchaseOrder,
    PurchaseRequisition,
    Supplier,
)
from .serializers import (
    ConvertPRtoPOSerializer,
    GoodsReceiptSerializer,
    PurchaseOrderDetailSerializer,
    PurchaseOrderListSerializer,
    PurchaseRequisitionDetailSerializer,
    PurchaseRequisitionListSerializer,
    SupplierSerializer,
)


# ---------------------------------------------------------------------------
# Supplier
# ---------------------------------------------------------------------------

class SupplierViewSet(TenantViewMixin, ModelViewSet):
    """CRUD for suppliers."""
    queryset = Supplier.objects.all()
    serializer_class = SupplierSerializer
    module_name = 'procurement'
    permission_classes = [IsAuthenticated, ModulePermission]
    filterset_class = SupplierFilter
    search_fields = ['code', 'name', 'email', 'contact_person']
    ordering_fields = ['code', 'name', 'created_at']


# ---------------------------------------------------------------------------
# Purchase Requisition
# ---------------------------------------------------------------------------

class PurchaseRequisitionViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD + workflow actions for Purchase Requisitions.

    Custom actions:
    - POST /api/v1/procurement/requisitions/{id}/submit/
    - POST /api/v1/procurement/requisitions/{id}/approve/
    - POST /api/v1/procurement/requisitions/{id}/reject/
    - POST /api/v1/procurement/requisitions/{id}/convert_to_po/
    """
    queryset = PurchaseRequisition.objects.select_related(
        'requested_by', 'approved_by', 'company', 'created_by',
    ).prefetch_related('items__product')
    module_name = 'procurement'
    permission_classes = [IsAuthenticated, ModulePermission]
    filterset_class = PurchaseRequisitionFilter
    search_fields = ['pr_number', 'department', 'notes']
    ordering_fields = ['pr_number', 'required_date', 'created_at']

    def get_serializer_class(self):
        if self.action == 'list':
            return PurchaseRequisitionListSerializer
        return PurchaseRequisitionDetailSerializer

    def perform_create(self, serializer):
        """Auto-generate PR number and set tenant fields."""
        company = self.get_company()
        user = self.request.user
        pr_number = generate_document_number(
            company=company,
            prefix='PR',
            model_class=PurchaseRequisition,
            field_name='pr_number',
        )
        serializer.save(
            company=company,
            created_by=user,
            pr_number=pr_number,
            requested_by=user,
        )

    # -- Workflow actions ----------------------------------------------------

    @action(detail=True, methods=['post'], url_path='submit')
    def submit(self, request, pk=None):
        """Submit a draft requisition for approval."""
        requisition = self.get_object()
        if requisition.status != 'draft':
            return Response(
                {'detail': 'Only draft requisitions can be submitted.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        requisition.status = 'submitted'
        requisition.save(update_fields=['status', 'updated_at'])
        serializer = self.get_serializer(requisition)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        """Approve a submitted requisition."""
        requisition = self.get_object()
        services.approve_requisition(requisition, approved_by=request.user)
        serializer = self.get_serializer(requisition)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):
        """Reject a submitted requisition."""
        requisition = self.get_object()
        reason = request.data.get('reason', '')
        services.reject_requisition(
            requisition, rejected_by=request.user, reason=reason,
        )
        serializer = self.get_serializer(requisition)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='convert-to-po')
    def convert_to_po(self, request, pk=None):
        """Convert an approved PR into a Purchase Order."""
        requisition = self.get_object()
        ser = ConvertPRtoPOSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        po = services.convert_pr_to_po(
            requisition=requisition,
            supplier=ser.validated_data['supplier'],
            order_date=ser.validated_data['order_date'],
            expected_delivery_date=ser.validated_data['expected_delivery_date'],
            user=request.user,
        )

        return Response(
            PurchaseOrderDetailSerializer(po).data,
            status=status.HTTP_201_CREATED,
        )


# ---------------------------------------------------------------------------
# Purchase Order
# ---------------------------------------------------------------------------

class PurchaseOrderViewSet(TenantViewMixin, ModelViewSet):
    """CRUD for Purchase Orders."""
    queryset = PurchaseOrder.objects.select_related(
        'supplier', 'requisition', 'company', 'created_by',
    ).prefetch_related('items__product')
    module_name = 'procurement'
    permission_classes = [IsAuthenticated, ModulePermission]
    filterset_class = PurchaseOrderFilter
    search_fields = ['po_number', 'supplier__name', 'notes']
    ordering_fields = ['po_number', 'order_date', 'total_amount', 'created_at']

    def get_serializer_class(self):
        if self.action == 'list':
            return PurchaseOrderListSerializer
        return PurchaseOrderDetailSerializer

    def perform_create(self, serializer):
        """Auto-generate PO number and set tenant fields."""
        company = self.get_company()
        po_number = generate_document_number(
            company=company,
            prefix='PO',
            model_class=PurchaseOrder,
            field_name='po_number',
        )
        serializer.save(
            company=company,
            created_by=self.request.user,
            po_number=po_number,
        )


# ---------------------------------------------------------------------------
# Goods Receipt
# ---------------------------------------------------------------------------

class GoodsReceiptViewSet(TenantViewMixin, ModelViewSet):
    """
    CRUD + confirmation action for Goods Receipts.

    Custom action:
    - POST /api/v1/procurement/goods-receipts/{id}/confirm/
    """
    queryset = GoodsReceipt.objects.select_related(
        'purchase_order__supplier', 'warehouse', 'company', 'created_by',
    ).prefetch_related('items__purchase_order_item__product')
    serializer_class = GoodsReceiptSerializer
    module_name = 'procurement'
    permission_classes = [IsAuthenticated, ModulePermission]
    search_fields = ['gr_number', 'purchase_order__po_number']
    ordering_fields = ['gr_number', 'received_date', 'created_at']

    def perform_create(self, serializer):
        """Auto-generate GR number and set tenant fields."""
        company = self.get_company()
        gr_number = generate_document_number(
            company=company,
            prefix='GR',
            model_class=GoodsReceipt,
            field_name='gr_number',
        )
        serializer.save(
            company=company,
            created_by=self.request.user,
            gr_number=gr_number,
        )

    @action(detail=True, methods=['post'], url_path='confirm')
    def confirm(self, request, pk=None):
        """Confirm receipt — triggers stock adjustments and PO status update."""
        goods_receipt = self.get_object()
        services.confirm_goods_receipt(goods_receipt, user=request.user)
        serializer = self.get_serializer(goods_receipt)
        return Response(serializer.data)
