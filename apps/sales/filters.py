"""
Sales filters — django-filter FilterSets for Customer, SalesOrder, and Invoice.
"""
import django_filters

from .models import Customer, Invoice, SalesOrder


class CustomerFilter(django_filters.FilterSet):
    """Filter customers by name, code, city, and active status."""
    name = django_filters.CharFilter(lookup_expr='icontains')
    code = django_filters.CharFilter(lookup_expr='icontains')
    city = django_filters.CharFilter(lookup_expr='icontains')

    class Meta:
        model = Customer
        fields = ['name', 'code', 'city', 'is_active']


class SalesOrderFilter(django_filters.FilterSet):
    """Filter sales orders by customer, status, and date range."""
    customer = django_filters.NumberFilter(field_name='customer_id')
    customer_name = django_filters.CharFilter(
        field_name='customer__name', lookup_expr='icontains',
    )
    status = django_filters.ChoiceFilter(choices=SalesOrder.STATUS_CHOICES)
    order_date_from = django_filters.DateFilter(
        field_name='order_date', lookup_expr='gte',
    )
    order_date_to = django_filters.DateFilter(
        field_name='order_date', lookup_expr='lte',
    )
    delivery_date_from = django_filters.DateFilter(
        field_name='delivery_date', lookup_expr='gte',
    )
    delivery_date_to = django_filters.DateFilter(
        field_name='delivery_date', lookup_expr='lte',
    )

    class Meta:
        model = SalesOrder
        fields = [
            'customer', 'customer_name', 'status',
            'order_date_from', 'order_date_to',
            'delivery_date_from', 'delivery_date_to',
        ]


class InvoiceFilter(django_filters.FilterSet):
    """Filter invoices by customer, status, and date range."""
    customer = django_filters.NumberFilter(field_name='customer_id')
    customer_name = django_filters.CharFilter(
        field_name='customer__name', lookup_expr='icontains',
    )
    status = django_filters.ChoiceFilter(choices=Invoice.STATUS_CHOICES)
    invoice_date_from = django_filters.DateFilter(
        field_name='invoice_date', lookup_expr='gte',
    )
    invoice_date_to = django_filters.DateFilter(
        field_name='invoice_date', lookup_expr='lte',
    )
    due_date_from = django_filters.DateFilter(
        field_name='due_date', lookup_expr='gte',
    )
    due_date_to = django_filters.DateFilter(
        field_name='due_date', lookup_expr='lte',
    )
    overdue = django_filters.BooleanFilter(
        method='filter_overdue',
        label='Overdue only',
    )

    class Meta:
        model = Invoice
        fields = [
            'customer', 'customer_name', 'status',
            'invoice_date_from', 'invoice_date_to',
            'due_date_from', 'due_date_to', 'overdue',
        ]

    def filter_overdue(self, queryset, name, value):
        """Filter to only overdue invoices (status == 'overdue')."""
        if value:
            return queryset.filter(status='overdue')
        return queryset
