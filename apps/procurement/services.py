"""
Procurement service layer — business logic for requisition approval,
PO conversion, and goods-receipt confirmation.

All multi-model mutations live here, keeping views and serializers thin.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.utils import generate_document_number

from .models import (
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
)


# ---------------------------------------------------------------------------
# Purchase Requisition workflow
# ---------------------------------------------------------------------------

def approve_requisition(requisition, approved_by):
    """
    Approve a purchase requisition.

    Args:
        requisition: PurchaseRequisition instance.
        approved_by: User who is approving.

    Raises:
        ValidationError: If the requisition is not in 'submitted' status.

    Returns:
        PurchaseRequisition: The updated instance.
    """
    if requisition.status != 'submitted':
        raise ValidationError(
            {'status': f'Cannot approve a requisition with status '
                       f'"{requisition.get_status_display()}". '
                       f'Only submitted requisitions can be approved.'}
        )

    requisition.status = 'approved'
    requisition.approved_by = approved_by
    requisition.approved_at = timezone.now()
    requisition.save(update_fields=['status', 'approved_by', 'approved_at', 'updated_at'])
    return requisition


def reject_requisition(requisition, rejected_by, reason=''):
    """
    Reject a purchase requisition.

    Args:
        requisition: PurchaseRequisition instance.
        rejected_by: User who is rejecting.
        reason: Optional rejection reason appended to notes.

    Raises:
        ValidationError: If the requisition is not in 'submitted' status.

    Returns:
        PurchaseRequisition: The updated instance.
    """
    if requisition.status != 'submitted':
        raise ValidationError(
            {'status': f'Cannot reject a requisition with status '
                       f'"{requisition.get_status_display()}". '
                       f'Only submitted requisitions can be rejected.'}
        )

    requisition.status = 'rejected'
    requisition.approved_by = rejected_by  # records who acted
    requisition.approved_at = timezone.now()
    if reason:
        requisition.notes = (
            f'{requisition.notes}\n\nRejection reason: {reason}'.strip()
        )
    requisition.save(
        update_fields=['status', 'approved_by', 'approved_at', 'notes', 'updated_at']
    )
    return requisition


# ---------------------------------------------------------------------------
# PR → PO conversion
# ---------------------------------------------------------------------------

@transaction.atomic
def convert_pr_to_po(requisition, supplier, order_date,
                     expected_delivery_date, user=None):
    """
    Convert an approved Purchase Requisition into a Purchase Order.

    Creates a PO with line items mirrored from the PR items and
    marks the PR as 'converted'.

    Args:
        requisition: PurchaseRequisition instance (must be 'approved').
        supplier: Supplier instance to place the order with.
        order_date: date for the PO.
        expected_delivery_date: date for expected delivery.
        user: Optional user performing the action (used as created_by).

    Raises:
        ValidationError: If requisition is not approved or has no items.

    Returns:
        PurchaseOrder: The newly created PO.
    """
    if requisition.status != 'approved':
        raise ValidationError(
            {'status': 'Only approved requisitions can be converted to '
                       'a Purchase Order.'}
        )

    pr_items = requisition.items.select_related('product').all()
    if not pr_items.exists():
        raise ValidationError(
            {'items': 'The requisition has no line items to convert.'}
        )

    # Generate sequential PO number
    po_number = generate_document_number(
        company=requisition.company,
        prefix='PO',
        model_class=PurchaseOrder,
        field_name='po_number',
    )

    # Create PO header
    po = PurchaseOrder.objects.create(
        company=requisition.company,
        po_number=po_number,
        supplier=supplier,
        requisition=requisition,
        order_date=order_date,
        expected_delivery_date=expected_delivery_date,
        status='draft',
        created_by=user,
    )

    # Create PO line items from PR items
    total = Decimal('0.00')
    po_items = []
    for pr_item in pr_items:
        line_total = pr_item.quantity * pr_item.estimated_unit_price
        total += line_total
        po_items.append(
            PurchaseOrderItem(
                purchase_order=po,
                product=pr_item.product,
                quantity_ordered=pr_item.quantity,
                unit_price=pr_item.estimated_unit_price,
            )
        )
    PurchaseOrderItem.objects.bulk_create(po_items)

    # Set PO total
    po.total_amount = total
    po.save(update_fields=['total_amount'])

    # Mark PR as converted
    requisition.status = 'converted'
    requisition.save(update_fields=['status', 'updated_at'])

    return po


# ---------------------------------------------------------------------------
# Goods Receipt confirmation
# ---------------------------------------------------------------------------

@transaction.atomic
def confirm_goods_receipt(goods_receipt, user=None):
    """
    Confirm a Goods Receipt, triggering inventory and PO updates.

    For each GR item:
      1. Increment PurchaseOrderItem.quantity_received.
      2. Adjust stock via inventory services (adjust_stock).
      3. Update PO status to 'partially_received' or 'received'.
      4. Recalculate PO total_amount.

    Args:
        goods_receipt: GoodsReceipt instance (must be in 'draft' status).
        user: Optional user performing the confirmation.

    Raises:
        ValidationError: If receipt is not in draft status.

    Returns:
        GoodsReceipt: The confirmed instance.
    """
    if goods_receipt.status != 'draft':
        raise ValidationError(
            {'status': 'Only draft goods receipts can be confirmed.'}
        )

    # Lazy import to avoid circular dependencies — the inventory app
    # may not be loaded at module-import time.
    from apps.inventory.services import adjust_stock

    gr_items = goods_receipt.items.select_related(
        'purchase_order_item__product',
        'purchase_order_item__purchase_order',
    ).all()

    if not gr_items.exists():
        raise ValidationError(
            {'items': 'The goods receipt has no line items.'}
        )

    purchase_order = goods_receipt.purchase_order

    for gr_item in gr_items:
        po_item = gr_item.purchase_order_item

        # 1. Update quantity received on the PO item
        po_item.quantity_received += gr_item.quantity_received
        po_item.save(update_fields=['quantity_received'])

        # 2. Create inventory stock adjustment
        adjust_stock(
            company=purchase_order.company,
            product=po_item.product,
            warehouse=goods_receipt.warehouse,
            quantity=gr_item.quantity_received,
            movement_type='goods_receipt',
            reference_type='GoodsReceipt',
            reference_id=goods_receipt.id,
            user=user,
        )

    # 3. Determine PO fulfilment status
    all_po_items = purchase_order.items.all()
    all_received = all(item.is_fully_received for item in all_po_items)

    if all_received:
        purchase_order.status = 'received'
    else:
        purchase_order.status = 'partially_received'
    purchase_order.save(update_fields=['status', 'updated_at'])

    # 4. Recalculate PO total (in case prices were adjusted)
    purchase_order.recalculate_total()

    # Mark GR as confirmed
    goods_receipt.status = 'confirmed'
    goods_receipt.save(update_fields=['status', 'updated_at'])

    return goods_receipt
