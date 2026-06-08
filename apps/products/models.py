"""
Models for the Product Catalog & BOMs module.

Defines the product hierarchy:
- Category: Hierarchical product categorisation (self-referential tree).
- UnitOfMeasure: Standard measurement units (kg, m, pcs, etc.).
- Product: Core product master record with SKU, pricing, and type.
- BillOfMaterial (BOM): Defines material composition of a product.
- BOMItem: Individual material line inside a BOM.
"""
from django.db import models
from simple_history.models import HistoricalRecords

from core.models import BaseModel


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------
class Category(BaseModel):
    """
    Hierarchical product category.
    Supports a single-level or multi-level tree through the optional
    *parent* self-FK.
    """
    name = models.CharField(
        max_length=255,
        help_text='Category display name.',
    )
    parent = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='children',
        help_text='Parent category (leave blank for a root category).',
    )
    description = models.TextField(
        blank=True,
        help_text='Optional description of this category.',
    )

    class Meta:
        unique_together = ['company', 'name']
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


# ---------------------------------------------------------------------------
# Unit of Measure
# ---------------------------------------------------------------------------
class UnitOfMeasure(BaseModel):
    """
    Standard unit of measurement used for products and BOM items.
    Examples: Kilogram (kg), Meter (m), Piece (pcs).
    """
    name = models.CharField(
        max_length=50,
        help_text="Full unit name, e.g. 'Kilogram'.",
    )
    abbreviation = models.CharField(
        max_length=10,
        help_text="Short abbreviation, e.g. 'kg'.",
    )

    class Meta:
        unique_together = ['company', 'abbreviation']
        verbose_name = 'Unit of Measure'
        verbose_name_plural = 'Units of Measure'
        ordering = ['name']

    def __str__(self):
        return f'{self.name} ({self.abbreviation})'


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------
class Product(BaseModel):
    """
    Core product master record.

    Every product has a unique SKU within its company, a type (raw material,
    semi-finished, or finished good), cost/selling prices, and a reorder level
    for inventory planning.
    """

    class ProductType(models.TextChoices):
        RAW_MATERIAL = 'raw_material', 'Raw Material'
        SEMI_FINISHED = 'semi_finished', 'Semi-Finished'
        FINISHED_GOOD = 'finished_good', 'Finished Good'

    sku = models.CharField(
        max_length=50,
        help_text='Stock-keeping unit code, unique per company.',
    )
    name = models.CharField(
        max_length=255,
        help_text='Product display name.',
    )
    description = models.TextField(
        blank=True,
        help_text='Optional long description of the product.',
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='products',
        help_text='Product category.',
    )
    product_type = models.CharField(
        max_length=20,
        choices=ProductType.choices,
        help_text='Classification of the product.',
    )
    unit_of_measure = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name='products',
        help_text='Default unit of measure for this product.',
    )
    cost_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Standard cost price per unit.',
    )
    selling_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Standard selling price per unit.',
    )
    reorder_level = models.PositiveIntegerField(
        default=0,
        help_text='Minimum stock level before a replenishment is triggered.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Inactive products are hidden from normal workflows.',
    )

    # Audit history
    history = HistoricalRecords()

    class Meta:
        unique_together = ['company', 'sku']
        ordering = ['name']

    def __str__(self):
        return f'{self.sku} - {self.name}'


# ---------------------------------------------------------------------------
# Bill of Material
# ---------------------------------------------------------------------------
class BillOfMaterial(BaseModel):
    """
    Defines the material composition of a single product.
    Each product may have at most one active BOM (OneToOneField).
    """
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        related_name='bom',
        help_text='The product this BOM belongs to.',
    )
    version = models.CharField(
        max_length=20,
        default='1.0',
        help_text='BOM revision/version identifier.',
    )
    is_active = models.BooleanField(
        default=True,
        help_text='Only one active BOM should exist per product.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Internal notes or revision history.',
    )

    class Meta:
        verbose_name = 'Bill of Material'
        verbose_name_plural = 'Bills of Material'
        ordering = ['-created_at']

    def __str__(self):
        return f'BOM for {self.product.name} v{self.version}'


# ---------------------------------------------------------------------------
# BOM Item (line item — NOT a BaseModel)
# ---------------------------------------------------------------------------
class BOMItem(models.Model):
    """
    A single material/component line inside a Bill of Material.
    This is a regular Django model (not BaseModel) because it inherits
    tenant context from its parent BOM.
    """
    bom = models.ForeignKey(
        BillOfMaterial,
        on_delete=models.CASCADE,
        related_name='items',
        help_text='Parent BOM.',
    )
    material = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name='used_in_boms',
        help_text='The material/component product used.',
    )
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Quantity of material required.',
    )
    unit_of_measure = models.ForeignKey(
        UnitOfMeasure,
        on_delete=models.PROTECT,
        related_name='bom_items',
        help_text='Unit in which the quantity is expressed.',
    )
    notes = models.TextField(
        blank=True,
        help_text='Optional notes for this BOM line.',
    )

    class Meta:
        unique_together = ['bom', 'material']
        verbose_name = 'BOM Item'
        verbose_name_plural = 'BOM Items'
        ordering = ['pk']

    def __str__(self):
        return f'{self.quantity} {self.unit_of_measure.abbreviation} of {self.material.name}'
