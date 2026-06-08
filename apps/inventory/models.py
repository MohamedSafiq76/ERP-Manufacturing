"""
Inventory Management models.

Provides warehouse management, stock tracking (on-hand & reserved quantities),
and a full audit trail of stock movements (receipts, shipments, adjustments,
transfers, and production I/O).
"""
from django.db import models
from simple_history.models import HistoricalRecords

from core.models import BaseModel


class Warehouse(BaseModel):
    """
    A physical storage location belonging to a company.

    Each warehouse has a unique code within its company and tracks
    an optional manager and contact info.
    """

    code = models.CharField(
        max_length=20,
        help_text='Unique warehouse code within the company (e.g. WH-01).',
    )
    name = models.CharField(
        max_length=255,
        help_text='Human-readable warehouse name.',
    )
    address = models.TextField(
        blank=True,
        help_text='Full street address of the warehouse.',
    )
    manager_name = models.CharField(
        max_length=255,
        blank=True,
        help_text='Name of the warehouse manager.',
    )
    phone = models.CharField(
        max_length=20,
        blank=True,
        help_text='Contact phone number for the warehouse.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Whether this warehouse is currently operational.',
    )

    class Meta:
        unique_together = ['company', 'code']
        ordering = ['code']
        verbose_name = 'Warehouse'
        verbose_name_plural = 'Warehouses'

    def __str__(self):
        return f'{self.code} - {self.name}'


class StockItem(BaseModel):
    """
    Tracks the current inventory position for a specific product in a
    specific warehouse.

    ``quantity_on_hand`` is the total physical stock.
    ``quantity_reserved`` is the portion reserved for pending sales orders.
    ``quantity_available`` (property) = on_hand − reserved.
    """

    product = models.ForeignKey(
        'products.Product',
        on_delete=models.CASCADE,
        related_name='stock_items',
        help_text='The product being tracked.',
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name='stock_items',
        help_text='The warehouse where this stock is held.',
    )
    quantity_on_hand = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Total physical quantity in stock.',
    )
    quantity_reserved = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Quantity reserved for pending sales orders.',
    )

    history = HistoricalRecords()

    class Meta:
        unique_together = ['company', 'product', 'warehouse']
        ordering = ['product__name', 'warehouse__code']
        verbose_name = 'Stock Item'
        verbose_name_plural = 'Stock Items'

    # ------------------------------------------------------------------
    # Computed properties
    # ------------------------------------------------------------------

    @property
    def quantity_available(self):
        """Quantity that is physically on hand and not reserved."""
        return self.quantity_on_hand - self.quantity_reserved

    @property
    def is_low_stock(self):
        """
        Returns True when available stock falls at or below the product's
        reorder level.  Safely returns False if the product has no
        ``reorder_level`` attribute.
        """
        reorder_level = getattr(self.product, 'reorder_level', None)
        if reorder_level is None:
            return False
        return self.quantity_available <= reorder_level

    def __str__(self):
        return f'{self.product.name} @ {self.warehouse.code}: {self.quantity_on_hand}'


class StockMovement(BaseModel):
    """
    An immutable ledger entry recording every stock change.

    ``quantity`` is positive for inbound movements (goods receipt,
    production output, adjustment up, transfer in) and negative for
    outbound movements (sales shipment, production input, adjustment
    down, transfer out).

    Optional ``reference_type`` / ``reference_id`` link the movement
    back to the originating document (e.g. PurchaseOrder #42).
    """

    MOVEMENT_TYPE_CHOICES = [
        ('goods_receipt', 'Goods Receipt'),
        ('production_in', 'Production Input'),
        ('production_out', 'Production Output'),
        ('sales_shipment', 'Sales Shipment'),
        ('adjustment', 'Manual Adjustment'),
        ('transfer', 'Warehouse Transfer'),
    ]

    product = models.ForeignKey(
        'products.Product',
        on_delete=models.CASCADE,
        related_name='stock_movements',
        help_text='The product affected by this movement.',
    )
    warehouse = models.ForeignKey(
        Warehouse,
        on_delete=models.CASCADE,
        related_name='stock_movements',
        help_text='The warehouse where the movement took place.',
    )
    movement_type = models.CharField(
        max_length=20,
        choices=MOVEMENT_TYPE_CHOICES,
        help_text='Category of the stock movement.',
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Positive for IN, negative for OUT.',
    )
    reference_type = models.CharField(
        max_length=50,
        blank=True,
        help_text="Source document type, e.g. 'PurchaseOrder'.",
    )
    reference_id = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='PK of the source document.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Free-text notes about this movement.',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Stock Movement'
        verbose_name_plural = 'Stock Movements'

    def __str__(self):
        return f'{self.movement_type}: {self.quantity} {self.product.name}'
