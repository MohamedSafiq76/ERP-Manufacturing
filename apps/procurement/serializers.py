"""
Procurement serializers — separate list / detail representations where
appropriate, with writable nested items on requisitions and goods receipts.
"""
from rest_framework import serializers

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
# Supplier
# ---------------------------------------------------------------------------

class SupplierSerializer(serializers.ModelSerializer):
    """Full CRUD serializer for suppliers."""

    class Meta:
        model = Supplier
        fields = [
            'id', 'code', 'name', 'contact_person', 'email',
            'phone', 'address', 'is_active',
            'created_at', 'updated_at', 'created_by',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by']


# ---------------------------------------------------------------------------
# Purchase Requisition
# ---------------------------------------------------------------------------

class PurchaseRequisitionItemSerializer(serializers.ModelSerializer):
    """Writable line-item serializer embedded in PR detail."""
    estimated_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    product_name = serializers.CharField(
        source='product.name', read_only=True,
    )

    class Meta:
        model = PurchaseRequisitionItem
        fields = [
            'id', 'product', 'product_name', 'quantity',
            'estimated_unit_price', 'estimated_total', 'notes',
        ]
        read_only_fields = ['id']


class PurchaseRequisitionListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list endpoints."""
    requested_by_name = serializers.CharField(
        source='requested_by.get_full_name', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseRequisition
        fields = [
            'id', 'pr_number', 'requested_by', 'requested_by_name',
            'department', 'status', 'status_display',
            'required_date', 'item_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'pr_number', 'status', 'created_at', 'updated_at',
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class PurchaseRequisitionDetailSerializer(serializers.ModelSerializer):
    """
    Detail / create / update serializer with nested writable items.
    Items are created/replaced on every write (PUT / POST).
    """
    items = PurchaseRequisitionItemSerializer(many=True)
    requested_by_name = serializers.CharField(
        source='requested_by.get_full_name', read_only=True,
    )
    approved_by_name = serializers.CharField(
        source='approved_by.get_full_name', read_only=True,
        allow_null=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = PurchaseRequisition
        fields = [
            'id', 'pr_number',
            'requested_by', 'requested_by_name',
            'department', 'status', 'status_display',
            'required_date', 'notes',
            'approved_by', 'approved_by_name', 'approved_at',
            'items',
            'created_at', 'updated_at', 'created_by',
        ]
        read_only_fields = [
            'id', 'pr_number', 'status',
            'approved_by', 'approved_at',
            'created_at', 'updated_at', 'created_by',
        ]

    # -- Writable nested items -----------------------------------------------

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        requisition = PurchaseRequisition.objects.create(**validated_data)
        self._create_items(requisition, items_data)
        return requisition

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if items_data is not None:
            # Replace strategy: delete old, create new
            instance.items.all().delete()
            self._create_items(instance, items_data)

        return instance

    @staticmethod
    def _create_items(requisition, items_data):
        PurchaseRequisitionItem.objects.bulk_create([
            PurchaseRequisitionItem(requisition=requisition, **item)
            for item in items_data
        ])


# ---------------------------------------------------------------------------
# Purchase Order
# ---------------------------------------------------------------------------

class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Line-item serializer for PO detail views."""
    line_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    is_fully_received = serializers.BooleanField(read_only=True)
    product_name = serializers.CharField(
        source='product.name', read_only=True,
    )

    class Meta:
        model = PurchaseOrderItem
        fields = [
            'id', 'product', 'product_name',
            'quantity_ordered', 'quantity_received',
            'unit_price', 'line_total', 'is_fully_received',
        ]
        read_only_fields = ['id', 'quantity_received']


class PurchaseOrderListSerializer(serializers.ModelSerializer):
    """Lightweight PO list serializer."""
    supplier_name = serializers.CharField(
        source='supplier.name', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = PurchaseOrder
        fields = [
            'id', 'po_number', 'supplier', 'supplier_name',
            'status', 'status_display',
            'order_date', 'expected_delivery_date', 'total_amount',
            'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'po_number', 'total_amount',
            'created_at', 'updated_at',
        ]


class PurchaseOrderDetailSerializer(serializers.ModelSerializer):
    """
    Full PO detail serializer with nested items (writable on create/update).
    """
    items = PurchaseOrderItemSerializer(many=True)
    supplier_name = serializers.CharField(
        source='supplier.name', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = PurchaseOrder
        fields = [
            'id', 'po_number',
            'supplier', 'supplier_name',
            'requisition',
            'status', 'status_display',
            'order_date', 'expected_delivery_date',
            'total_amount', 'notes',
            'items',
            'created_at', 'updated_at', 'created_by',
        ]
        read_only_fields = [
            'id', 'po_number', 'total_amount',
            'created_at', 'updated_at', 'created_by',
        ]

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        po = PurchaseOrder.objects.create(**validated_data)
        self._create_items(po, items_data)
        po.recalculate_total()
        return po

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if items_data is not None:
            instance.items.all().delete()
            self._create_items(instance, items_data)
            instance.recalculate_total()

        return instance

    @staticmethod
    def _create_items(po, items_data):
        PurchaseOrderItem.objects.bulk_create([
            PurchaseOrderItem(purchase_order=po, **item)
            for item in items_data
        ])


# ---------------------------------------------------------------------------
# Goods Receipt
# ---------------------------------------------------------------------------

class GoodsReceiptItemSerializer(serializers.ModelSerializer):
    """Line-item serializer for GR detail views."""
    product_name = serializers.CharField(
        source='purchase_order_item.product.name', read_only=True,
    )

    class Meta:
        model = GoodsReceiptItem
        fields = [
            'id', 'purchase_order_item', 'product_name',
            'quantity_received', 'notes',
        ]
        read_only_fields = ['id']


class GoodsReceiptSerializer(serializers.ModelSerializer):
    """
    Full GR serializer with writable nested items.
    """
    items = GoodsReceiptItemSerializer(many=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    po_number = serializers.CharField(
        source='purchase_order.po_number', read_only=True,
    )
    warehouse_name = serializers.CharField(
        source='warehouse.name', read_only=True,
    )

    class Meta:
        model = GoodsReceipt
        fields = [
            'id', 'gr_number',
            'purchase_order', 'po_number',
            'warehouse', 'warehouse_name',
            'received_date', 'status', 'status_display',
            'notes', 'items',
            'created_at', 'updated_at', 'created_by',
        ]
        read_only_fields = [
            'id', 'gr_number', 'status',
            'created_at', 'updated_at', 'created_by',
        ]

    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        gr = GoodsReceipt.objects.create(**validated_data)
        GoodsReceiptItem.objects.bulk_create([
            GoodsReceiptItem(goods_receipt=gr, **item)
            for item in items_data
        ])
        return gr

    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if items_data is not None:
            instance.items.all().delete()
            GoodsReceiptItem.objects.bulk_create([
                GoodsReceiptItem(goods_receipt=instance, **item)
                for item in items_data
            ])
        return instance


# ---------------------------------------------------------------------------
# Conversion helper serializer
# ---------------------------------------------------------------------------

class ConvertPRtoPOSerializer(serializers.Serializer):
    """
    Validates input for converting a Purchase Requisition to a Purchase Order.
    """
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(),
        help_text='Supplier to place the order with.',
    )
    order_date = serializers.DateField(
        help_text='PO order date.',
    )
    expected_delivery_date = serializers.DateField(
        help_text='Expected delivery date.',
    )

    def validate(self, attrs):
        if attrs['expected_delivery_date'] < attrs['order_date']:
            raise serializers.ValidationError(
                {'expected_delivery_date':
                 'Expected delivery date cannot be before the order date.'}
            )
        return attrs
