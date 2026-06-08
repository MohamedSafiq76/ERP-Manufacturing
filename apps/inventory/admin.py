"""
Django Admin configuration for the Inventory Management module.

Registers Warehouse, StockItem, and StockMovement with useful
list displays, filters, search, and inline editing.
"""
from django.contrib import admin

from .models import StockItem, StockMovement, Warehouse


# ------------------------------------------------------------------
# Inline: StockItems within a Warehouse
# ------------------------------------------------------------------

class StockItemInline(admin.TabularInline):
    """Inline view of stock items within a warehouse admin page."""

    model = StockItem
    extra = 0
    readonly_fields = ('product', 'quantity_on_hand', 'quantity_reserved', 'created_at')
    fields = ('product', 'quantity_on_hand', 'quantity_reserved')
    can_delete = False


# ------------------------------------------------------------------
# Warehouse
# ------------------------------------------------------------------

@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    """Admin configuration for Warehouse."""

    list_display = ('code', 'name', 'manager_name', 'phone', 'is_active', 'company')
    list_filter = ('is_active', 'company')
    search_fields = ('code', 'name', 'manager_name')
    list_editable = ('is_active',)
    ordering = ('code',)
    inlines = [StockItemInline]


# ------------------------------------------------------------------
# StockItem
# ------------------------------------------------------------------

@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    """Admin configuration for StockItem."""

    list_display = (
        'product',
        'warehouse',
        'quantity_on_hand',
        'quantity_reserved',
        'get_quantity_available',
        'get_is_low_stock',
        'company',
    )
    list_filter = ('warehouse', 'company')
    search_fields = ('product__name', 'warehouse__code', 'warehouse__name')
    list_select_related = ('product', 'warehouse', 'company')
    ordering = ('product__name', 'warehouse__code')

    @admin.display(description='Qty Available')
    def get_quantity_available(self, obj):
        return obj.quantity_available

    @admin.display(description='Low Stock?', boolean=True)
    def get_is_low_stock(self, obj):
        return obj.is_low_stock


# ------------------------------------------------------------------
# StockMovement
# ------------------------------------------------------------------

@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    """Admin configuration for StockMovement (read-only audit trail)."""

    list_display = (
        'id',
        'movement_type',
        'product',
        'warehouse',
        'quantity',
        'reference_type',
        'reference_id',
        'created_by',
        'created_at',
    )
    list_filter = ('movement_type', 'warehouse', 'company')
    search_fields = ('product__name', 'warehouse__code', 'reference_type', 'notes')
    list_select_related = ('product', 'warehouse', 'created_by', 'company')
    ordering = ('-created_at',)
    readonly_fields = (
        'company',
        'product',
        'warehouse',
        'movement_type',
        'quantity',
        'reference_type',
        'reference_id',
        'notes',
        'created_by',
        'created_at',
    )
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        """Stock movements are created via services only."""
        return False

    def has_change_permission(self, request, obj=None):
        """Stock movements are immutable."""
        return False

    def has_delete_permission(self, request, obj=None):
        """Stock movements must never be deleted."""
        return False
