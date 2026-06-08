"""
DRF Serializers for the Product Catalog & BOMs module.

Provides separate list/detail serializers for Product to optimise payload
size on list endpoints while including nested data on detail views.
BillOfMaterial supports writable nested BOMItems.
"""
from rest_framework import serializers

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
class CategorySerializer(serializers.ModelSerializer):
    """Full CRUD serializer for product categories."""
    parent_name = serializers.CharField(
        source='parent.name', read_only=True, default=None,
    )

    class Meta:
        model = Category
        fields = [
            'id', 'name', 'parent', 'parent_name',
            'description', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ---------------------------------------------------------------------------
# Unit of Measure
# ---------------------------------------------------------------------------
class UnitOfMeasureSerializer(serializers.ModelSerializer):
    """Full CRUD serializer for units of measure."""

    class Meta:
        model = UnitOfMeasure
        fields = [
            'id', 'name', 'abbreviation',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


# ---------------------------------------------------------------------------
# BOM Item
# ---------------------------------------------------------------------------
class BOMItemSerializer(serializers.ModelSerializer):
    """
    Read serializer for BOM items — includes denormalised material name
    and UoM abbreviation for convenient display.
    """
    material_name = serializers.CharField(
        source='material.name', read_only=True,
    )
    material_sku = serializers.CharField(
        source='material.sku', read_only=True,
    )
    uom_abbreviation = serializers.CharField(
        source='unit_of_measure.abbreviation', read_only=True,
    )

    class Meta:
        model = BOMItem
        fields = [
            'id', 'material', 'material_name', 'material_sku',
            'quantity', 'unit_of_measure', 'uom_abbreviation', 'notes',
        ]
        read_only_fields = ['id']


class BOMItemWriteSerializer(serializers.ModelSerializer):
    """
    Write serializer for BOM items — used when creating/updating items
    inside a BillOfMaterial via the nested BOM serializer.
    Accepts `id` (optional, for updates), `material`, `quantity`,
    `unit_of_measure`, and `notes`.
    """
    id = serializers.IntegerField(required=False)

    class Meta:
        model = BOMItem
        fields = ['id', 'material', 'quantity', 'unit_of_measure', 'notes']


# ---------------------------------------------------------------------------
# Bill of Material
# ---------------------------------------------------------------------------
class BillOfMaterialSerializer(serializers.ModelSerializer):
    """
    Full serializer for BOMs with nested BOMItems.
    Supports create and update of BOM items in a single request.
    """
    items = BOMItemWriteSerializer(many=True, required=False)
    product_name = serializers.CharField(
        source='product.name', read_only=True,
    )
    product_sku = serializers.CharField(
        source='product.sku', read_only=True,
    )

    class Meta:
        model = BillOfMaterial
        fields = [
            'id', 'product', 'product_name', 'product_sku',
            'version', 'is_active', 'notes',
            'items', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    # ------------------------------------------------------------------
    # Read representation uses the richer BOMItemSerializer
    # ------------------------------------------------------------------
    def to_representation(self, instance):
        """Swap in the read serializer for BOM items on output."""
        rep = super().to_representation(instance)
        rep['items'] = BOMItemSerializer(
            instance.items.select_related('material', 'unit_of_measure'),
            many=True,
        ).data
        return rep

    # ------------------------------------------------------------------
    # Create with nested items
    # ------------------------------------------------------------------
    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        bom = BillOfMaterial.objects.create(**validated_data)
        for item_data in items_data:
            item_data.pop('id', None)  # Ignore any id on create
            BOMItem.objects.create(bom=bom, **item_data)
        return bom

    # ------------------------------------------------------------------
    # Update with nested items (full replacement strategy)
    # ------------------------------------------------------------------
    def update(self, instance, validated_data):
        items_data = validated_data.pop('items', None)

        # Update scalar BOM fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # If items were provided, reconcile them
        if items_data is not None:
            existing_items = {item.id: item for item in instance.items.all()}
            incoming_ids = set()

            for item_data in items_data:
                item_id = item_data.pop('id', None)

                if item_id and item_id in existing_items:
                    # Update existing item
                    item = existing_items[item_id]
                    for attr, value in item_data.items():
                        setattr(item, attr, value)
                    item.save()
                    incoming_ids.add(item_id)
                else:
                    # Create new item
                    new_item = BOMItem.objects.create(
                        bom=instance, **item_data,
                    )
                    incoming_ids.add(new_item.id)

            # Delete items that were not included in the payload
            items_to_delete = set(existing_items.keys()) - incoming_ids
            if items_to_delete:
                instance.items.filter(id__in=items_to_delete).delete()

        return instance


# ---------------------------------------------------------------------------
# BOM Detail (read-only, for embedding inside ProductDetailSerializer)
# ---------------------------------------------------------------------------
class BillOfMaterialReadSerializer(serializers.ModelSerializer):
    """Lightweight read-only BOM serializer embedded in product detail."""
    items = BOMItemSerializer(many=True, read_only=True)

    class Meta:
        model = BillOfMaterial
        fields = [
            'id', 'version', 'is_active', 'notes', 'items',
            'created_at', 'updated_at',
        ]


# ---------------------------------------------------------------------------
# Product — List (lightweight)
# ---------------------------------------------------------------------------
class ProductListSerializer(serializers.ModelSerializer):
    """
    Lightweight product serializer used on list endpoints.
    Returns only the most essential fields plus the category name.
    """
    category_name = serializers.CharField(
        source='category.name', read_only=True, default=None,
    )
    uom_abbreviation = serializers.CharField(
        source='unit_of_measure.abbreviation', read_only=True,
    )

    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'product_type',
            'category', 'category_name',
            'unit_of_measure', 'uom_abbreviation',
            'cost_price', 'selling_price',
            'is_active',
        ]
        read_only_fields = ['id']


# ---------------------------------------------------------------------------
# Product — Detail (full with nested data)
# ---------------------------------------------------------------------------
class ProductDetailSerializer(serializers.ModelSerializer):
    """
    Full product serializer used on retrieve/create/update endpoints.
    Includes nested category, unit-of-measure, and BOM (read-only).
    """
    category_detail = CategorySerializer(source='category', read_only=True)
    uom_detail = UnitOfMeasureSerializer(
        source='unit_of_measure', read_only=True,
    )
    bom = BillOfMaterialReadSerializer(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'sku', 'name', 'description',
            'category', 'category_detail',
            'product_type',
            'unit_of_measure', 'uom_detail',
            'cost_price', 'selling_price',
            'reorder_level', 'is_active',
            'bom',
            'created_at', 'updated_at', 'created_by',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by']
