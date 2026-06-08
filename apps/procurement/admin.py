"""
Django Admin configuration for Procurement models.
Line items are registered as inlines on their parent models.
"""
from django.contrib import admin

from .models import (
    GoodsReceipt,
    GoodsReceiptItem,
    PurchaseOrder,
    PurchaseOrderItem,
    PurchaseRequisition,
    PurchaseRequisitionItem,
    Supplier,
)


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------

class PurchaseRequisitionItemInline(admin.TabularInline):
    model = PurchaseRequisitionItem
    extra = 1
    fields = ['product', 'quantity', 'estimated_unit_price', 'notes']


class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ['product', 'quantity_ordered', 'quantity_received', 'unit_price']
    readonly_fields = ['quantity_received']


class GoodsReceiptItemInline(admin.TabularInline):
    model = GoodsReceiptItem
    extra = 1
    fields = ['purchase_order_item', 'quantity_received', 'notes']


# ---------------------------------------------------------------------------
# Model Admins
# ---------------------------------------------------------------------------

@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'contact_person', 'email', 'phone', 'is_active', 'company']
    list_filter = ['is_active', 'company']
    search_fields = ['code', 'name', 'email', 'contact_person']
    ordering = ['name']


@admin.register(PurchaseRequisition)
class PurchaseRequisitionAdmin(admin.ModelAdmin):
    list_display = [
        'pr_number', 'department', 'requested_by', 'status',
        'required_date', 'approved_by', 'approved_at', 'company',
    ]
    list_filter = ['status', 'department', 'company']
    search_fields = ['pr_number', 'department', 'notes']
    readonly_fields = ['pr_number', 'approved_at', 'created_at', 'updated_at']
    inlines = [PurchaseRequisitionItemInline]
    date_hierarchy = 'created_at'


@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = [
        'po_number', 'supplier', 'status',
        'order_date', 'expected_delivery_date', 'total_amount', 'company',
    ]
    list_filter = ['status', 'supplier', 'company']
    search_fields = ['po_number', 'supplier__name', 'notes']
    readonly_fields = ['po_number', 'total_amount', 'created_at', 'updated_at']
    inlines = [PurchaseOrderItemInline]
    date_hierarchy = 'order_date'


@admin.register(GoodsReceipt)
class GoodsReceiptAdmin(admin.ModelAdmin):
    list_display = [
        'gr_number', 'purchase_order', 'warehouse',
        'received_date', 'status', 'company',
    ]
    list_filter = ['status', 'company']
    search_fields = ['gr_number', 'purchase_order__po_number']
    readonly_fields = ['gr_number', 'created_at', 'updated_at']
    inlines = [GoodsReceiptItemInline]
    date_hierarchy = 'received_date'
