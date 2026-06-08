"""
Utility functions shared across apps.
"""
from django.utils import timezone


def generate_document_number(company, prefix, model_class, field_name='number'):
    """
    Generate a sequential document number like PR-00001, PO-00042.

    Args:
        company: The Company instance (tenant)
        prefix: String prefix (e.g., 'PR', 'PO', 'SO')
        model_class: The Django model class to query
        field_name: The name of the number field on the model

    Returns:
        str: Generated document number like 'PO-00001'
    """
    # Find the last document number for this company
    last_obj = (
        model_class.objects
        .filter(company=company)
        .order_by('-id')
        .first()
    )

    if last_obj:
        last_number = getattr(last_obj, field_name, '')
        try:
            # Extract numeric part after prefix and dash
            num = int(last_number.split('-')[-1])
            next_num = num + 1
        except (ValueError, IndexError):
            next_num = 1
    else:
        next_num = 1

    return f'{prefix}-{next_num:05d}'


def get_current_date():
    """Return the current date in the server's timezone."""
    return timezone.now().date()


def calculate_total(items, quantity_field='quantity', price_field='unit_price'):
    """
    Calculate total amount from a list of line items.

    Args:
        items: Queryset or list of line item objects
        quantity_field: Name of the quantity attribute
        price_field: Name of the unit price attribute

    Returns:
        Decimal: Total amount
    """
    from decimal import Decimal
    total = Decimal('0.00')
    for item in items:
        qty = getattr(item, quantity_field, Decimal('0'))
        price = getattr(item, price_field, Decimal('0'))
        total += qty * price
    return total
