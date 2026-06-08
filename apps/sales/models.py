"""
Sales models — Customer, SalesOrder, Shipment, and Invoice entities.

All tenant-scoped models inherit from BaseModel which provides automatic
company FK, timestamps, and created_by audit field.
"""
from django.db import models
from simple_history.models import HistoricalRecords

from core.models import BaseModel


# ──────────────────────────────────────────────────────────────────────────────
# Customer
# ──────────────────────────────────────────────────────────────────────────────

class Customer(BaseModel):
    """
    A customer that can place sales orders.
    Each customer code is unique within a company (tenant).
    """
    code = models.CharField(
        max_length=20,
        help_text='Unique customer code within the company (e.g. CUST-001).',
    )
    name = models.CharField(max_length=255)
    contact_person = models.CharField(max_length=255, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ['company', 'code']
        ordering = ['name']
        verbose_name = 'Customer'
        verbose_name_plural = 'Customers'

    def __str__(self):
        return f'{self.code} - {self.name}'


# ──────────────────────────────────────────────────────────────────────────────
# Sales Order
# ──────────────────────────────────────────────────────────────────────────────

class SalesOrder(BaseModel):
    """
    A sales order placed by a customer.
    Tracks lifecycle from draft → confirmed → shipped → invoiced.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('partially_shipped', 'Partially Shipped'),
        ('shipped', 'Fully Shipped'),
        ('invoiced', 'Invoiced'),
        ('cancelled', 'Cancelled'),
    ]

    so_number = models.CharField(
        max_length=30,
        help_text='Unique sales order number (e.g. SO-00001).',
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name='sales_orders',
        help_text='The customer who placed this order.',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
    )
    warehouse = models.ForeignKey(
        'inventory.Warehouse',
        on_delete=models.PROTECT,
        help_text='Warehouse to fulfill the order from.',
        null=True,  # null=True temporarily for migration, or we can just drop db
    )
    order_date = models.DateField(help_text='Date the order was placed.')
    delivery_date = models.DateField(help_text='Expected delivery date.')
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        help_text='Auto-calculated total from line items.',
    )
    notes = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'so_number']
        verbose_name = 'Sales Order'
        verbose_name_plural = 'Sales Orders'

    def __str__(self):
        return f'{self.so_number} — {self.customer.name}'

    def recalculate_total(self):
        """Recalculate total_amount from line items and save."""
        from decimal import Decimal
        total = Decimal('0.00')
        for item in self.items.all():
            total += item.line_total
        self.total_amount = total
        self.save(update_fields=['total_amount'])
        return total


class SalesOrderItem(models.Model):
    """Line item on a sales order."""
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
        help_text='Product being ordered.',
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Ordered quantity.',
    )
    quantity_shipped = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Quantity already shipped for this line.',
    )
    unit_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        help_text='Price per unit.',
    )

    class Meta:
        verbose_name = 'Sales Order Item'
        verbose_name_plural = 'Sales Order Items'

    def __str__(self):
        return f'{self.sales_order.so_number} — {self.product} × {self.quantity}'

    @property
    def line_total(self):
        """Total for this line item (quantity × unit_price)."""
        return self.quantity * self.unit_price

    @property
    def is_fully_shipped(self):
        """Whether the ordered quantity has been fully shipped."""
        return self.quantity_shipped >= self.quantity


# ──────────────────────────────────────────────────────────────────────────────
# Shipment
# ──────────────────────────────────────────────────────────────────────────────

class Shipment(BaseModel):
    """
    A shipment fulfilling (part of) a sales order.
    Each shipment pulls stock from a specific warehouse.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
    ]

    shipment_number = models.CharField(
        max_length=30,
        help_text='Auto-generated shipment number (e.g. SH-00001).',
    )
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name='shipments',
        help_text='Sales order being fulfilled.',
    )
    warehouse = models.ForeignKey(
        'inventory.Warehouse',
        on_delete=models.PROTECT,
        help_text='Warehouse the goods are shipped from.',
    )
    shipped_date = models.DateField(help_text='Date the shipment was dispatched.')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
    )
    tracking_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        unique_together = ['company', 'shipment_number']
        ordering = ['-created_at']
        verbose_name = 'Shipment'
        verbose_name_plural = 'Shipments'

    def __str__(self):
        return f'{self.shipment_number} — {self.sales_order.so_number}'


class ShipmentItem(models.Model):
    """Line item on a shipment, linked back to a sales order item."""
    shipment = models.ForeignKey(
        Shipment,
        on_delete=models.CASCADE,
        related_name='items',
    )
    sales_order_item = models.ForeignKey(
        SalesOrderItem,
        on_delete=models.PROTECT,
        help_text='The sales order line being shipped.',
    )
    quantity_shipped = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Quantity shipped in this shipment.',
    )

    class Meta:
        verbose_name = 'Shipment Item'
        verbose_name_plural = 'Shipment Items'

    def __str__(self):
        return (
            f'{self.shipment.shipment_number} — '
            f'{self.sales_order_item.product} × {self.quantity_shipped}'
        )


# ──────────────────────────────────────────────────────────────────────────────
# Invoice
# ──────────────────────────────────────────────────────────────────────────────

class Invoice(BaseModel):
    """
    An invoice generated from a sales order.
    Supports tax calculation and payment status tracking.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('sent', 'Sent'),
        ('paid', 'Paid'),
        ('overdue', 'Overdue'),
        ('cancelled', 'Cancelled'),
    ]

    invoice_number = models.CharField(
        max_length=30,
        help_text='Auto-generated invoice number (e.g. INV-00001).',
    )
    sales_order = models.ForeignKey(
        SalesOrder,
        on_delete=models.PROTECT,
        related_name='invoices',
        help_text='Sales order this invoice covers.',
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        help_text='Customer being billed.',
    )
    invoice_date = models.DateField(help_text='Date the invoice was issued.')
    due_date = models.DateField(help_text='Payment due date.')
    subtotal = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )
    tax_rate = models.DecimalField(
        max_digits=5, decimal_places=2, default=0,
        help_text='Tax rate as a percentage (e.g. 18.00 for 18%).',
    )
    tax_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
    )
    notes = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'invoice_number']
        verbose_name = 'Invoice'
        verbose_name_plural = 'Invoices'

    def __str__(self):
        return f'{self.invoice_number} — {self.customer.name}'


class InvoiceItem(models.Model):
    """Line item on an invoice."""
    invoice = models.ForeignKey(
        Invoice,
        on_delete=models.CASCADE,
        related_name='items',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
    )
    description = models.CharField(
        max_length=255, blank=True,
        help_text='Optional description overriding the product name.',
    )
    quantity = models.DecimalField(max_digits=12, decimal_places=4)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = 'Invoice Item'
        verbose_name_plural = 'Invoice Items'

    def __str__(self):
        return f'{self.invoice.invoice_number} — {self.product} × {self.quantity}'

    @property
    def line_total(self):
        """Total for this line item (quantity × unit_price)."""
        return self.quantity * self.unit_price
