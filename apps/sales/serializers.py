"""
Sales serializers — read/write representations for all sales models.

Separate list/detail serializers are provided for SalesOrder and Invoice
to optimise payload sizes.
"""
from decimal import Decimal

from rest_framework import serializers

from .models import (
    Customer,
    Invoice,
    InvoiceItem,
    SalesOrder,
    SalesOrderItem,
    Shipment,
    ShipmentItem,
)


# ──────────────────────────────────────────────────────────────────────────────
# Customer
# ──────────────────────────────────────────────────────────────────────────────

class CustomerSerializer(serializers.ModelSerializer):
    """Full Customer representation (used for list & detail)."""

    class Meta:
        model = Customer
        fields = [
            'id', 'code', 'name', 'contact_person', 'email', 'phone',
            'address', 'city', 'state', 'is_active',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ──────────────────────────────────────────────────────────────────────────────
# Sales Order
# ──────────────────────────────────────────────────────────────────────────────

class SalesOrderItemSerializer(serializers.ModelSerializer):
    """Sales order line item — writable and used nested inside the SO serializer."""
    line_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    is_fully_shipped = serializers.BooleanField(read_only=True)
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = SalesOrderItem
        fields = [
            'id', 'product', 'product_name', 'quantity',
            'quantity_shipped', 'unit_price', 'line_total',
            'is_fully_shipped',
        ]
        read_only_fields = ['id', 'quantity_shipped']


class SalesOrderListSerializer(serializers.ModelSerializer):
    """Lightweight SO representation for list views."""
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = SalesOrder
        fields = [
            'id', 'so_number', 'customer', 'customer_name', 'status',
            'status_display', 'order_date', 'delivery_date', 'total_amount',
            'created_at',
        ]
        read_only_fields = [
            'id', 'so_number', 'status', 'total_amount', 'created_at',
        ]


class SalesOrderDetailSerializer(serializers.ModelSerializer):
    """
    Full SO representation with nested writable items.
    Used for create / retrieve / update.
    """
    items = SalesOrderItemSerializer(many=True)
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = SalesOrder
        fields = [
            'id', 'so_number', 'customer', 'customer_name', 'status',
            'status_display', 'order_date', 'delivery_date', 'total_amount',
            'notes', 'items', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'so_number', 'status', 'total_amount',
            'created_at', 'updated_at',
        ]

    # ── Writable nested create / update ──────────────────────────────────

    def create(self, validated_data):
        items_data = validated_data.pop('items')
        sales_order = SalesOrder.objects.create(**validated_data)
        for item_data in items_data:
            SalesOrderItem.objects.create(sales_order=sales_order, **item_data)
        # Calculate total
        sales_order.recalculate_total()
        return sales_order

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)

        # Update header fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Replace items if provided
        if items_data is not None:
            instance.items.all().delete()
            for item_data in items_data:
                SalesOrderItem.objects.create(sales_order=instance, **item_data)
            instance.recalculate_total()

        return instance


# ──────────────────────────────────────────────────────────────────────────────
# Shipment
# ──────────────────────────────────────────────────────────────────────────────

class ShipmentItemSerializer(serializers.ModelSerializer):
    """Read-only representation of a shipment line item."""
    product_name = serializers.CharField(
        source='sales_order_item.product.name', read_only=True,
    )

    class Meta:
        model = ShipmentItem
        fields = [
            'id', 'sales_order_item', 'product_name', 'quantity_shipped',
        ]
        read_only_fields = ['id']


class ShipmentSerializer(serializers.ModelSerializer):
    """Full Shipment representation with nested items (read-oriented)."""
    items = ShipmentItemSerializer(many=True, read_only=True)
    so_number = serializers.CharField(
        source='sales_order.so_number', read_only=True,
    )
    warehouse_name = serializers.CharField(
        source='warehouse.name', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = Shipment
        fields = [
            'id', 'shipment_number', 'sales_order', 'so_number',
            'warehouse', 'warehouse_name', 'shipped_date', 'status',
            'status_display', 'tracking_number', 'notes', 'items',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'shipment_number', 'status',
            'created_at', 'updated_at',
        ]


class CreateShipmentSerializer(serializers.Serializer):
    """
    Write-only serializer for creating a shipment via
    services.create_shipment.
    """
    sales_order = serializers.PrimaryKeyRelatedField(
        queryset=SalesOrder.objects.all(),
    )
    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Shipment._meta.get_field('warehouse').related_model.objects.all()
        if Shipment._meta.get_field('warehouse').related_model
        else serializers.empty,
    )
    shipped_date = serializers.DateField()
    tracking_number = serializers.CharField(
        required=False, allow_blank=True, default='',
    )
    items_data = serializers.ListField(
        child=serializers.DictField(),
        help_text=(
            'List of {"sales_order_item_id": <int>, '
            '"quantity_shipped": <decimal>}.'
        ),
    )

    def validate_items_data(self, value):
        """Ensure each entry has the required keys and positive qty."""
        for entry in value:
            if 'sales_order_item_id' not in entry:
                raise serializers.ValidationError(
                    'Each item must include "sales_order_item_id".'
                )
            if 'quantity_shipped' not in entry:
                raise serializers.ValidationError(
                    'Each item must include "quantity_shipped".'
                )
            qty = Decimal(str(entry['quantity_shipped']))
            if qty <= 0:
                raise serializers.ValidationError(
                    'quantity_shipped must be greater than zero.'
                )
        return value


# ──────────────────────────────────────────────────────────────────────────────
# Invoice
# ──────────────────────────────────────────────────────────────────────────────

class InvoiceItemSerializer(serializers.ModelSerializer):
    """Invoice line item serializer."""
    line_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = InvoiceItem
        fields = [
            'id', 'product', 'product_name', 'description',
            'quantity', 'unit_price', 'line_total',
        ]
        read_only_fields = ['id']


class InvoiceListSerializer(serializers.ModelSerializer):
    """Lightweight invoice representation for list views."""
    customer_name = serializers.CharField(
        source='customer.name', read_only=True,
    )
    so_number = serializers.CharField(
        source='sales_order.so_number', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = Invoice
        fields = [
            'id', 'invoice_number', 'sales_order', 'so_number',
            'customer', 'customer_name', 'invoice_date', 'due_date',
            'total_amount', 'status', 'status_display', 'created_at',
        ]
        read_only_fields = fields


class InvoiceDetailSerializer(serializers.ModelSerializer):
    """Full invoice representation with nested items."""
    items = InvoiceItemSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(
        source='customer.name', read_only=True,
    )
    so_number = serializers.CharField(
        source='sales_order.so_number', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = Invoice
        fields = [
            'id', 'invoice_number', 'sales_order', 'so_number',
            'customer', 'customer_name', 'invoice_date', 'due_date',
            'subtotal', 'tax_rate', 'tax_amount', 'total_amount',
            'status', 'status_display', 'notes', 'items',
            'created_at', 'updated_at',
        ]
        read_only_fields = fields


class GenerateInvoiceSerializer(serializers.Serializer):
    """
    Write-only serializer for generating an invoice from a sales order
    via services.generate_invoice.
    """
    sales_order = serializers.PrimaryKeyRelatedField(
        queryset=SalesOrder.objects.all(),
    )
    invoice_date = serializers.DateField()
    due_date = serializers.DateField()
    tax_rate = serializers.DecimalField(
        max_digits=5, decimal_places=2, required=False, default=Decimal('0'),
    )

    def validate(self, data):
        if data['due_date'] < data['invoice_date']:
            raise serializers.ValidationError(
                {'due_date': 'Due date cannot be before the invoice date.'}
            )
        return data
