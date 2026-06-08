"""
Django-filter FilterSets for the Product Catalog & BOMs module.
"""
import django_filters

from .models import Product


class ProductFilter(django_filters.FilterSet):
    """
    FilterSet for Product list views.

    Supports filtering by:
    - product_type (exact match)
    - category (FK id)
    - is_active (boolean)
    - min_price / max_price (range filter on selling_price)
    - search (name or SKU icontains, handled separately in the view)
    """
    product_type = django_filters.ChoiceFilter(
        choices=Product.ProductType.choices,
        help_text='Filter by product type (raw_material, semi_finished, finished_good).',
    )
    category = django_filters.NumberFilter(
        field_name='category__id',
        help_text='Filter by category ID.',
    )
    is_active = django_filters.BooleanFilter(
        help_text='Filter by active status.',
    )
    min_price = django_filters.NumberFilter(
        field_name='selling_price',
        lookup_expr='gte',
        help_text='Minimum selling price (inclusive).',
    )
    max_price = django_filters.NumberFilter(
        field_name='selling_price',
        lookup_expr='lte',
        help_text='Maximum selling price (inclusive).',
    )

    class Meta:
        model = Product
        fields = ['product_type', 'category', 'is_active', 'min_price', 'max_price']
