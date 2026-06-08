"""
DRF serializers for the Inventory Management module.

Provides CRUD serializers for warehouses, read-only serializers for
stock items and movements, plus write serializers for manual adjustments
and inter-warehouse transfers.
"""
from rest_framework import serializers

from apps.products.models import Product
from .models import StockMovement, StockItem, Warehouse


# ------------------------------------------------------------------
# Warehouse
# ------------------------------------------------------------------

class WarehouseSerializer(serializers.ModelSerializer):
    """Full CRUD serializer for warehouses."""

    class Meta:
        model = Warehouse
        fields = [
            'id',
            'code',
            'name',
            'address',
            'manager_name',
            'phone',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ------------------------------------------------------------------
# StockItem (read-only)
# ------------------------------------------------------------------

class StockItemSerializer(serializers.ModelSerializer):
    """
    Read-only serializer that exposes stock positions with the
    product name, warehouse code, and computed availability fields.
    """

    product_name = serializers.CharField(source='product.name', read_only=True)
    product_id = serializers.IntegerField(source='product.id', read_only=True)
    warehouse_code = serializers.CharField(source='warehouse.code', read_only=True)
    warehouse_id = serializers.IntegerField(source='warehouse.id', read_only=True)
    quantity_available = serializers.DecimalField(
        max_digits=12,
        decimal_places=4,
        read_only=True,
    )
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = StockItem
        fields = [
            'id',
            'product_id',
            'product_name',
            'warehouse_id',
            'warehouse_code',
            'quantity_on_hand',
            'quantity_reserved',
            'quantity_available',
            'is_low_stock',
            'created_at',
            'updated_at',
        ]
        read_only_fields = fields


# ------------------------------------------------------------------
# StockMovement (read-only audit trail)
# ------------------------------------------------------------------

class StockMovementSerializer(serializers.ModelSerializer):
    """Read-only serializer for the stock movement audit trail."""

    product_name = serializers.CharField(source='product.name', read_only=True)
    warehouse_code = serializers.CharField(source='warehouse.code', read_only=True)
    movement_type_display = serializers.CharField(
        source='get_movement_type_display',
        read_only=True,
    )

    class Meta:
        model = StockMovement
        fields = [
            'id',
            'product',
            'product_name',
            'warehouse',
            'warehouse_code',
            'movement_type',
            'movement_type_display',
            'quantity',
            'reference_type',
            'reference_id',
            'notes',
            'created_by',
            'created_at',
        ]
        read_only_fields = fields


# ------------------------------------------------------------------
# Write serializers for actions
# ------------------------------------------------------------------

class StockAdjustmentSerializer(serializers.Serializer):
    """
    Serializer for manual stock adjustments.

    The caller POSTs a product, warehouse, quantity (positive for
    adding stock, negative for removing) and optional notes.
    """

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.none(),  # set dynamically in __init__
        help_text='PK of the product to adjust.',
    )
    warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.none(),
        help_text='PK of the warehouse.',
    )
    quantity = serializers.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Positive to add stock, negative to remove.',
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default='',
        help_text='Optional adjustment notes.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            # Scope querysets to the user's company for tenant isolation
            from apps.company.models import Company
            membership = request.user.company_memberships.filter(is_active=True).first()
            if membership:
                company = membership.company
                self.fields['product'].queryset = Product.objects.filter(company=company)
                self.fields['warehouse'].queryset = Warehouse.objects.filter(company=company)
            else:
                self.fields['product'].queryset = Product.objects.none()
                self.fields['warehouse'].queryset = Warehouse.objects.none()
        else:
            self.fields['product'].queryset = Product.objects.none()
            self.fields['warehouse'].queryset = Warehouse.objects.none()

    def validate_quantity(self, value):
        """Ensure quantity is not zero."""
        if value == 0:
            raise serializers.ValidationError('Adjustment quantity must not be zero.')
        return value


class StockTransferSerializer(serializers.Serializer):
    """
    Serializer for inter-warehouse stock transfers.

    The caller specifies the product, source and destination warehouses,
    and the quantity to transfer.
    """

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.none(),
        help_text='PK of the product to transfer.',
    )
    from_warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.none(),
        help_text='PK of the source warehouse.',
    )
    to_warehouse = serializers.PrimaryKeyRelatedField(
        queryset=Warehouse.objects.none(),
        help_text='PK of the destination warehouse.',
    )
    quantity = serializers.DecimalField(
        max_digits=12,
        decimal_places=4,
        help_text='Quantity to transfer (must be positive).',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            membership = request.user.company_memberships.filter(is_active=True).first()
            if membership:
                company = membership.company
                self.fields['product'].queryset = Product.objects.filter(company=company)
                self.fields['from_warehouse'].queryset = Warehouse.objects.filter(company=company)
                self.fields['to_warehouse'].queryset = Warehouse.objects.filter(company=company)
            else:
                self.fields['product'].queryset = Product.objects.none()
                self.fields['from_warehouse'].queryset = Warehouse.objects.none()
                self.fields['to_warehouse'].queryset = Warehouse.objects.none()
        else:
            self.fields['product'].queryset = Product.objects.none()
            self.fields['from_warehouse'].queryset = Warehouse.objects.none()
            self.fields['to_warehouse'].queryset = Warehouse.objects.none()

    def validate_quantity(self, value):
        """Ensure transfer quantity is positive."""
        if value <= 0:
            raise serializers.ValidationError('Transfer quantity must be positive.')
        return value

    def validate(self, data):
        """Ensure source and destination warehouses are different."""
        if data['from_warehouse'].pk == data['to_warehouse'].pk:
            raise serializers.ValidationError(
                {'to_warehouse': 'Destination must be different from the source warehouse.'}
            )
        return data
