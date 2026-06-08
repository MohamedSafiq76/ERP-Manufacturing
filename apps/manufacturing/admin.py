"""
Django Admin configuration for the Manufacturing module.

Registers ProductionOrder with inline consumptions and outputs,
plus standalone registrations for MaterialConsumption and ProductionOutput.
"""
from django.contrib import admin

from .models import MaterialConsumption, ProductionOrder, ProductionOutput


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------

class MaterialConsumptionInline(admin.TabularInline):
    """Inline display of material consumption within a production order."""

    model = MaterialConsumption
    extra = 0
    readonly_fields = ['consumed_at']
    fields = [
        'product',
        'quantity_planned',
        'quantity_consumed',
        'consumed_at',
    ]


class ProductionOutputInline(admin.TabularInline):
    """Inline display of production outputs within a production order."""

    model = ProductionOutput
    extra = 0
    readonly_fields = ['produced_at']
    fields = [
        'quantity_produced',
        'produced_at',
        'notes',
    ]


# ---------------------------------------------------------------------------
# Model Admins
# ---------------------------------------------------------------------------

@admin.register(ProductionOrder)
class ProductionOrderAdmin(admin.ModelAdmin):
    """Admin interface for production orders with inline consumptions and outputs."""

    list_display = [
        'order_number',
        'product',
        'warehouse',
        'quantity_planned',
        'quantity_produced',
        'status',
        'planned_start_date',
        'planned_end_date',
        'actual_start_date',
        'actual_end_date',
        'company',
        'created_at',
    ]
    list_filter = [
        'status',
        'company',
        'planned_start_date',
        'actual_start_date',
    ]
    search_fields = [
        'order_number',
        'product__name',
        'product__sku',
        'notes',
    ]
    readonly_fields = [
        'order_number',
        'bom_snapshot',
        'quantity_produced',
        'created_at',
        'updated_at',
        'created_by',
    ]
    raw_id_fields = ['product', 'bom', 'warehouse', 'company', 'created_by']
    inlines = [MaterialConsumptionInline, ProductionOutputInline]
    date_hierarchy = 'planned_start_date'
    list_per_page = 25


@admin.register(MaterialConsumption)
class MaterialConsumptionAdmin(admin.ModelAdmin):
    """Standalone admin for material consumption records."""

    list_display = [
        'production_order',
        'product',
        'quantity_planned',
        'quantity_consumed',
        'consumed_at',
        'company',
    ]
    list_filter = ['company', 'consumed_at']
    search_fields = [
        'production_order__order_number',
        'product__name',
        'product__sku',
    ]
    raw_id_fields = ['production_order', 'product', 'company', 'created_by']
    list_per_page = 25


@admin.register(ProductionOutput)
class ProductionOutputAdmin(admin.ModelAdmin):
    """Standalone admin for production output records."""

    list_display = [
        'production_order',
        'quantity_produced',
        'produced_at',
        'company',
    ]
    list_filter = ['company', 'produced_at']
    search_fields = [
        'production_order__order_number',
        'notes',
    ]
    raw_id_fields = ['production_order', 'company', 'created_by']
    list_per_page = 25
