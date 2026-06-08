"""
Procurement filter sets for django-filter integration.
"""
import django_filters

from .models import PurchaseOrder, PurchaseRequisition, Supplier


class SupplierFilter(django_filters.FilterSet):
    """Filter suppliers by name (contains) and active status."""
    name = django_filters.CharFilter(lookup_expr='icontains')
    is_active = django_filters.BooleanFilter()

    class Meta:
        model = Supplier
        fields = ['name', 'is_active']


class PurchaseRequisitionFilter(django_filters.FilterSet):
    """
    Filter purchase requisitions by status, department, requester,
    and created-date range.
    """
    status = django_filters.CharFilter()
    department = django_filters.CharFilter(lookup_expr='icontains')
    requested_by = django_filters.NumberFilter()
    date_from = django_filters.DateFilter(
        field_name='created_at', lookup_expr='date__gte',
    )
    date_to = django_filters.DateFilter(
        field_name='created_at', lookup_expr='date__lte',
    )

    class Meta:
        model = PurchaseRequisition
        fields = ['status', 'department', 'requested_by', 'date_from', 'date_to']


class PurchaseOrderFilter(django_filters.FilterSet):
    """
    Filter purchase orders by status, supplier, and order-date range.
    """
    status = django_filters.CharFilter()
    supplier = django_filters.NumberFilter()
    date_from = django_filters.DateFilter(
        field_name='order_date', lookup_expr='gte',
    )
    date_to = django_filters.DateFilter(
        field_name='order_date', lookup_expr='lte',
    )

    class Meta:
        model = PurchaseOrder
        fields = ['status', 'supplier', 'date_from', 'date_to']
