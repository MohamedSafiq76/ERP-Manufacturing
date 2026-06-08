"""
Django Admin configuration for the Product Catalog & BOMs module.

Registers all models with useful list_display, list_filter, search_fields,
and inline admin classes for related line items.
"""
from django.contrib import admin

from .models import (
    Category,
    UnitOfMeasure,
    Product,
    BillOfMaterial,
    BOMItem,
)


# ---------------------------------------------------------------------------
# Category
# ---------------------------------------------------------------------------
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'parent', 'company', 'created_at']
    list_filter = ['company', 'parent']
    search_fields = ['name', 'description']
    list_select_related = ['parent', 'company']
    ordering = ['name']


# ---------------------------------------------------------------------------
# Unit of Measure
# ---------------------------------------------------------------------------
@admin.register(UnitOfMeasure)
class UnitOfMeasureAdmin(admin.ModelAdmin):
    list_display = ['name', 'abbreviation', 'company', 'created_at']
    list_filter = ['company']
    search_fields = ['name', 'abbreviation']
    list_select_related = ['company']
    ordering = ['name']


# ---------------------------------------------------------------------------
# Product
# ---------------------------------------------------------------------------
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = [
        'sku', 'name', 'product_type', 'category',
        'unit_of_measure', 'cost_price', 'selling_price',
        'is_active', 'company',
    ]
    list_filter = ['product_type', 'is_active', 'category', 'company']
    search_fields = ['sku', 'name', 'description']
    list_select_related = ['category', 'unit_of_measure', 'company']
    list_editable = ['is_active']
    ordering = ['name']
    fieldsets = (
        (None, {
            'fields': ('sku', 'name', 'description', 'category', 'product_type'),
        }),
        ('Measurement & Pricing', {
            'fields': (
                'unit_of_measure', 'cost_price', 'selling_price',
            ),
        }),
        ('Inventory', {
            'fields': ('reorder_level', 'is_active'),
        }),
        ('Tenant & Audit', {
            'fields': ('company', 'created_by'),
            'classes': ('collapse',),
        }),
    )


# ---------------------------------------------------------------------------
# BOM Item Inline
# ---------------------------------------------------------------------------
class BOMItemInline(admin.TabularInline):
    model = BOMItem
    extra = 1
    fields = ['material', 'quantity', 'unit_of_measure', 'notes']
    autocomplete_fields = ['material', 'unit_of_measure']


# ---------------------------------------------------------------------------
# Bill of Material
# ---------------------------------------------------------------------------
@admin.register(BillOfMaterial)
class BillOfMaterialAdmin(admin.ModelAdmin):
    list_display = [
        'product', 'version', 'is_active',
        'company', 'created_at',
    ]
    list_filter = ['is_active', 'company']
    search_fields = ['product__name', 'product__sku', 'notes']
    list_select_related = ['product', 'company']
    ordering = ['-created_at']
    inlines = [BOMItemInline]
    fieldsets = (
        (None, {
            'fields': ('product', 'version', 'is_active', 'notes'),
        }),
        ('Tenant & Audit', {
            'fields': ('company', 'created_by'),
            'classes': ('collapse',),
        }),
    )
