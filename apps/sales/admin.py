"""
Sales admin configuration.
"""
from django.contrib import admin

from .models import (
    Customer,
    Invoice,
    InvoiceItem,
    SalesOrder,
    SalesOrderItem,
    Shipment,
    ShipmentItem,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['code', 'name', 'email', 'phone', 'city', 'is_active', 'company']
    list_filter = ['is_active', 'company', 'state', 'city']
    search_fields = ['code', 'name', 'email', 'phone']


class SalesOrderItemInline(admin.TabularInline):
    model = SalesOrderItem
    extra = 0
    readonly_fields = ['quantity_shipped']


@admin.register(SalesOrder)
class SalesOrderAdmin(admin.ModelAdmin):
    list_display = ['so_number', 'customer', 'status', 'order_date', 'total_amount', 'company']
    list_filter = ['status', 'company', 'order_date']
    search_fields = ['so_number', 'customer__name']
    inlines = [SalesOrderItemInline]
    readonly_fields = ['total_amount']


class ShipmentItemInline(admin.TabularInline):
    model = ShipmentItem
    extra = 0


@admin.register(Shipment)
class ShipmentAdmin(admin.ModelAdmin):
    list_display = ['shipment_number', 'sales_order', 'warehouse', 'status', 'shipped_date', 'company']
    list_filter = ['status', 'company', 'warehouse', 'shipped_date']
    search_fields = ['shipment_number', 'sales_order__so_number', 'tracking_number']
    inlines = [ShipmentItemInline]


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'sales_order', 'customer', 'status', 'total_amount', 'due_date', 'company']
    list_filter = ['status', 'company', 'invoice_date', 'due_date']
    search_fields = ['invoice_number', 'sales_order__so_number', 'customer__name']
    inlines = [InvoiceItemInline]
    readonly_fields = ['subtotal', 'tax_amount', 'total_amount']
