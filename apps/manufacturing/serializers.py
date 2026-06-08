"""
Manufacturing serializers — separate serializers for list, detail, create,
and action endpoints to keep payloads lean and secure.
"""
from rest_framework import serializers

from apps.products.models import Product, BillOfMaterial
from apps.inventory.models import Warehouse

from .models import MaterialConsumption, ProductionOrder, ProductionOutput


# ---------------------------------------------------------------------------
# Nested / Read-only Serializers
# ---------------------------------------------------------------------------

class MaterialConsumptionSerializer(serializers.ModelSerializer):
    """Read-only serializer for material consumption records."""

    product_name = serializers.CharField(source='product.name', read_only=True)
    product_sku = serializers.CharField(source='product.sku', read_only=True, default='')

    class Meta:
        model = MaterialConsumption
        fields = [
            'id',
            'product',
            'product_name',
            'product_sku',
            'quantity_planned',
            'quantity_consumed',
            'consumed_at',
        ]
        read_only_fields = fields


class ProductionOutputSerializer(serializers.ModelSerializer):
    """Read-only serializer for production output records."""

    class Meta:
        model = ProductionOutput
        fields = [
            'id',
            'quantity_produced',
            'produced_at',
            'notes',
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Production Order — List (lightweight)
# ---------------------------------------------------------------------------

class ProductionOrderListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer used for list views.
    Includes key summary fields without nested relations.
    """

    product_name = serializers.CharField(source='product.name', read_only=True)
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )

    class Meta:
        model = ProductionOrder
        fields = [
            'id',
            'order_number',
            'product',
            'product_name',
            'quantity_planned',
            'quantity_produced',
            'status',
            'status_display',
            'planned_start_date',
            'planned_end_date',
            'actual_start_date',
            'actual_end_date',
            'created_at',
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Production Order — Detail (full)
# ---------------------------------------------------------------------------

class ProductionOrderDetailSerializer(serializers.ModelSerializer):
    """
    Full serializer for single-object retrieval.
    Includes nested consumptions, outputs, and the frozen BOM snapshot.
    """

    product_name = serializers.CharField(source='product.name', read_only=True)
    product_sku = serializers.CharField(
        source='product.sku', read_only=True, default='',
    )
    bom_name = serializers.CharField(source='bom.name', read_only=True, default='')
    warehouse_name = serializers.CharField(
        source='warehouse.name', read_only=True,
    )
    status_display = serializers.CharField(
        source='get_status_display', read_only=True,
    )
    consumptions = MaterialConsumptionSerializer(many=True, read_only=True)
    outputs = ProductionOutputSerializer(many=True, read_only=True)

    class Meta:
        model = ProductionOrder
        fields = [
            'id',
            'order_number',
            'product',
            'product_name',
            'product_sku',
            'bom',
            'bom_name',
            'bom_snapshot',
            'warehouse',
            'warehouse_name',
            'quantity_planned',
            'quantity_produced',
            'status',
            'status_display',
            'planned_start_date',
            'planned_end_date',
            'actual_start_date',
            'actual_end_date',
            'notes',
            'consumptions',
            'outputs',
            'created_at',
            'updated_at',
            'created_by',
        ]
        read_only_fields = fields


# ---------------------------------------------------------------------------
# Production Order — Create
# ---------------------------------------------------------------------------

class ProductionOrderCreateSerializer(serializers.Serializer):
    """
    Write serializer for creating a new production order.
    Delegates to services.create_production_order for business logic.
    """

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.none(),  # set dynamically in __init__
        help_text='ID of the finished-good product to manufacture.',
    )
    bom = serializers.PrimaryKeyRelatedField(
        queryset=BillOfMaterial.objects.none(),
        help_text='ID of the Bill of Materials to use.',
    )
    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.none(),
        help_text='ID of the source/target warehouse.',
    )
    quantity_planned = serializers.DecimalField(
        max_digits=12, decimal_places=4,
        help_text='Number of units to produce.',
    )
    planned_start_date = serializers.DateField(
        help_text='Planned start date (YYYY-MM-DD).',
    )
    planned_end_date = serializers.DateField(
        help_text='Planned end date (YYYY-MM-DD).',
    )
    notes = serializers.CharField(
        required=False, allow_blank=True, default='',
        help_text='Optional internal notes.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['product'].queryset = Product.objects.all()
        self.fields['bom'].queryset = BillOfMaterial.objects.all()
        self.fields['warehouse'].queryset = Warehouse.objects.all()

    def validate_quantity_planned(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Planned quantity must be greater than zero.'
            )
        return value

    def validate(self, attrs):
        if attrs['planned_end_date'] < attrs['planned_start_date']:
            raise serializers.ValidationError({
                'planned_end_date': 'End date cannot be before start date.',
            })
        return attrs


# ---------------------------------------------------------------------------
# Action Serializers
# ---------------------------------------------------------------------------

class ConsumeMaterialSerializer(serializers.Serializer):
    """Input serializer for the consume-material action."""

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.none(),
        help_text='ID of the raw material product to consume.',
    )
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=4,
        help_text='Quantity to consume.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['product'].queryset = Product.objects.all()

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Quantity must be greater than zero.'
            )
        return value


class RecordOutputSerializer(serializers.Serializer):
    """Input serializer for the record-output action."""

    quantity_produced = serializers.DecimalField(
        max_digits=12, decimal_places=4,
        help_text='Quantity of finished goods produced.',
    )
    notes = serializers.CharField(
        required=False, allow_blank=True, default='',
        help_text='Optional notes about this production batch.',
    )

    def validate_quantity_produced(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                'Produced quantity must be greater than zero.'
            )
        return value
