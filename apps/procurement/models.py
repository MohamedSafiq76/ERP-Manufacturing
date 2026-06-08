"""
Procurement models — Suppliers, Purchase Requisitions, Purchase Orders,
and Goods Receipts for the Manufacturing ERP Lite.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from simple_history.models import HistoricalRecords

from core.models import BaseModel


# ---------------------------------------------------------------------------
# Supplier
# ---------------------------------------------------------------------------
class Supplier(BaseModel):
    """
    Represents an external supplier / vendor from whom raw materials
    or goods are purchased.
    """
    code = models.CharField(
        max_length=20,
        help_text='Unique supplier code within the company (e.g. SUP-001).',
    )
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        unique_together = ['company', 'code']
        verbose_name = 'Supplier'
        verbose_name_plural = 'Suppliers'

    def __str__(self):
        return f'{self.code} – {self.name}'


# ---------------------------------------------------------------------------
# Purchase Requisition
# ---------------------------------------------------------------------------
PR_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('submitted', 'Submitted'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
    ('converted', 'Converted to PO'),
]


class PurchaseRequisition(BaseModel):
    """
    Internal request to purchase goods.  Must be approved before
    conversion to a Purchase Order.
    """
    pr_number = models.CharField(
        max_length=30,
        editable=False,
        help_text='Auto-generated PR number (e.g. PR-00001).',
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='purchase_requisitions',
        help_text='User who raised the requisition.',
    )
    department = models.CharField(max_length=100)
    status = models.CharField(
        max_length=20,
        choices=PR_STATUS_CHOICES,
        default='draft',
    )
    required_date = models.DateField(
        help_text='Date by which the goods are needed.',
    )
    notes = models.TextField(blank=True)

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_requisitions',
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'pr_number']
        verbose_name = 'Purchase Requisition'
        verbose_name_plural = 'Purchase Requisitions'

    def __str__(self):
        return f'{self.pr_number} ({self.get_status_display()})'


class PurchaseRequisitionItem(models.Model):
    """Line item on a Purchase Requisition."""
    requisition = models.ForeignKey(
        PurchaseRequisition,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    estimated_unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Estimated cost per unit.',
    )
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Purchase Requisition Item'
        verbose_name_plural = 'Purchase Requisition Items'

    def __str__(self):
        return f'{self.product} × {self.quantity}'

    @property
    def estimated_total(self):
        """Estimated line total = quantity × estimated unit price."""
        return self.quantity * self.estimated_unit_price


# ---------------------------------------------------------------------------
# Purchase Order
# ---------------------------------------------------------------------------
PO_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('sent', 'Sent to Supplier'),
    ('partially_received', 'Partially Received'),
    ('received', 'Fully Received'),
    ('cancelled', 'Cancelled'),
]


class PurchaseOrder(BaseModel):
    """
    An official order placed with a Supplier.
    Can be created manually or converted from an approved Purchase Requisition.
    """
    po_number = models.CharField(
        max_length=30,
        help_text='Auto-generated PO number (e.g. PO-00001).',
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name='purchase_orders',
    )
    requisition = models.ForeignKey(
        PurchaseRequisition,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='purchase_orders',
        help_text='Source Purchase Requisition, if any.',
    )
    status = models.CharField(
        max_length=25,
        choices=PO_STATUS_CHOICES,
        default='draft',
    )
    order_date = models.DateField()
    expected_delivery_date = models.DateField()
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        help_text='Computed total of all line items.',
    )
    notes = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'po_number']
        verbose_name = 'Purchase Order'
        verbose_name_plural = 'Purchase Orders'

    def __str__(self):
        return f'{self.po_number} – {self.supplier.name}'

    def recalculate_total(self):
        """Recalculate total_amount from line items and persist."""
        total = sum(
            item.line_total for item in self.items.all()
        )
        self.total_amount = total
        self.save(update_fields=['total_amount'])


class PurchaseOrderItem(models.Model):
    """Line item on a Purchase Order."""
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
    )
    quantity_ordered = models.DecimalField(max_digits=12, decimal_places=4)
    quantity_received = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
    )
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = 'Purchase Order Item'
        verbose_name_plural = 'Purchase Order Items'

    def __str__(self):
        return f'{self.product} × {self.quantity_ordered}'

    @property
    def line_total(self):
        """Line total = quantity_ordered × unit_price."""
        return self.quantity_ordered * self.unit_price

    @property
    def is_fully_received(self):
        """Whether all ordered quantity has been received."""
        return self.quantity_received >= self.quantity_ordered


# ---------------------------------------------------------------------------
# Goods Receipt
# ---------------------------------------------------------------------------
GR_STATUS_CHOICES = [
    ('draft', 'Draft'),
    ('confirmed', 'Confirmed'),
]


class GoodsReceipt(BaseModel):
    """
    Records the physical receipt of goods against a Purchase Order.
    Confirmation triggers stock updates in the inventory module.
    """
    gr_number = models.CharField(
        max_length=30,
        help_text='Auto-generated GR number (e.g. GR-00001).',
    )
    purchase_order = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.PROTECT,
        related_name='goods_receipts',
    )
    warehouse = models.ForeignKey(
        'inventory.Warehouse',
        on_delete=models.PROTECT,
        related_name='goods_receipts',
    )
    received_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=GR_STATUS_CHOICES,
        default='draft',
    )
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'gr_number']
        verbose_name = 'Goods Receipt'
        verbose_name_plural = 'Goods Receipts'

    def __str__(self):
        return f'{self.gr_number} (PO: {self.purchase_order.po_number})'


class GoodsReceiptItem(models.Model):
    """Line item on a Goods Receipt."""
    goods_receipt = models.ForeignKey(
        GoodsReceipt,
        on_delete=models.CASCADE,
        related_name='items',
    )
    purchase_order_item = models.ForeignKey(
        PurchaseOrderItem,
        on_delete=models.PROTECT,
        related_name='receipt_items',
    )
    quantity_received = models.DecimalField(max_digits=12, decimal_places=4)
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Goods Receipt Item'
        verbose_name_plural = 'Goods Receipt Items'

    def __str__(self):
        return (
            f'{self.purchase_order_item.product} × {self.quantity_received}'
        )
