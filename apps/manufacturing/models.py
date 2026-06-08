"""
Manufacturing models — Production orders, material consumption, and output tracking.

These models support the full manufacturing lifecycle:
  Draft → Confirmed → In Progress → Completed/Cancelled
"""
from django.db import models
from simple_history.models import HistoricalRecords

from core.models import BaseModel


class ProductionOrder(BaseModel):
    """
    A manufacturing order to produce a finished good from a Bill of Materials.

    Lifecycle:
      1. Draft    — order created, BOM snapshot frozen
      2. Confirmed — order reviewed and approved
      3. In Progress — raw materials being consumed, goods being produced
      4. Completed — production finished
      5. Cancelled — order voided (only from draft/confirmed)
    """

    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    order_number = models.CharField(
        max_length=30,
        help_text='Auto-generated sequential order number (e.g. MO-00001).',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
        related_name='production_orders',
        help_text='The finished good to be produced.',
    )
    bom = models.ForeignKey(
        'products.BillOfMaterial',
        on_delete=models.PROTECT,
        related_name='production_orders',
        help_text='The Bill of Materials used for this production order.',
    )
    bom_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text='Frozen copy of BOM items at order creation time.',
    )
    warehouse = models.ForeignKey(
        'inventory.Warehouse',
        on_delete=models.PROTECT,
        related_name='production_orders',
        help_text='Source warehouse for raw materials and target for finished goods.',
    )
    quantity_planned = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Number of finished goods planned to produce.',
    )
    quantity_produced = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Number of finished goods actually produced so far.',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
    )
    planned_start_date = models.DateField(
        help_text='Planned start date for production.',
    )
    planned_end_date = models.DateField(
        help_text='Planned completion date for production.',
    )
    actual_start_date = models.DateField(
        null=True,
        blank=True,
        help_text='Actual date production started.',
    )
    actual_end_date = models.DateField(
        null=True,
        blank=True,
        help_text='Actual date production was completed.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Internal notes or special instructions.',
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ['-created_at']
        unique_together = ['company', 'order_number']
        verbose_name = 'Production Order'
        verbose_name_plural = 'Production Orders'

    def __str__(self):
        return f'MO-{self.order_number}: {self.product.name}'


class MaterialConsumption(BaseModel):
    """
    Tracks planned and actual consumption of raw materials for a production order.
    One record per BOM line item; updated as materials are consumed during production.
    """

    production_order = models.ForeignKey(
        ProductionOrder,
        on_delete=models.CASCADE,
        related_name='consumptions',
        help_text='The parent production order.',
    )
    product = models.ForeignKey(
        'products.Product',
        on_delete=models.PROTECT,
        related_name='material_consumptions',
        help_text='The raw material being consumed.',
    )
    quantity_planned = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Planned quantity to consume (derived from BOM × planned qty).',
    )
    quantity_consumed = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        default=0,
        help_text='Actual quantity consumed so far.',
    )
    consumed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text='Timestamp of the last consumption event.',
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Material Consumption'
        verbose_name_plural = 'Material Consumptions'

    def __str__(self):
        return f'{self.product.name}: {self.quantity_consumed} consumed'


class ProductionOutput(BaseModel):
    """
    Records batches of finished goods produced against a production order.
    Multiple output records may be created as production proceeds.
    """

    production_order = models.ForeignKey(
        ProductionOrder,
        on_delete=models.CASCADE,
        related_name='outputs',
        help_text='The parent production order.',
    )
    quantity_produced = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Quantity of finished goods produced in this batch.',
    )
    produced_at = models.DateTimeField(
        auto_now_add=True,
        help_text='Timestamp when this output was recorded.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Notes about this production batch (e.g. quality remarks).',
    )

    class Meta:
        ordering = ['-produced_at']
        verbose_name = 'Production Output'
        verbose_name_plural = 'Production Outputs'

    def __str__(self):
        return f'{self.production_order.order_number}: {self.quantity_produced} produced'
