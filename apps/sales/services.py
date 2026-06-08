"""
Sales service layer — business logic for sales order confirmation,
shipment creation, invoice generation, and payment marking.

All multi-model mutations are wrapped in transaction.atomic() to ensure
database consistency.
"""
from decimal import Decimal

from django.db import transaction

from core.utils import generate_document_number

from .models import (
    Invoice,
    InvoiceItem,
    SalesOrder,
    SalesOrderItem,
    Shipment,
    ShipmentItem,
)


# ──────────────────────────────────────────────────────────────────────────────
# Confirm Sales Order
# ──────────────────────────────────────────────────────────────────────────────

def confirm_sales_order(sales_order, user=None):
    """
    Confirm a draft sales order.

    Steps:
        1. Validate the order is still in 'draft' status.
        2. Reserve stock for each line item via inventory.services.reserve_stock.
        3. Recalculate the order's total_amount from its line items.
        4. Transition status to 'confirmed'.

    Args:
        sales_order: SalesOrder instance to confirm.
        user: Optional user performing the action (for audit).

    Returns:
        The updated SalesOrder instance.

    Raises:
        ValueError: If the order is not in 'draft' status.
    """
    if sales_order.status != 'draft':
        raise ValueError(
            f'Cannot confirm order {sales_order.so_number}: '
            f'current status is "{sales_order.get_status_display()}", expected "Draft".'
        )

    with transaction.atomic():
        # Reserve stock for every line item
        from apps.inventory.services import reserve_stock

        for item in sales_order.items.select_related('product'):
            reserve_stock(
                company=sales_order.company,
                product=item.product,
                warehouse=sales_order.warehouse,
                quantity=item.quantity,
            )

        # Recalculate total
        sales_order.recalculate_total()

        # Transition status
        sales_order.status = 'confirmed'
        sales_order.save(update_fields=['status'])

    return sales_order


# ──────────────────────────────────────────────────────────────────────────────
# Create Shipment
# ──────────────────────────────────────────────────────────────────────────────

def create_shipment(
    sales_order,
    warehouse,
    shipped_date,
    items_data,
    tracking_number='',
    user=None,
):
    """
    Create a shipment for a confirmed sales order.

    Args:
        sales_order: SalesOrder instance (must be confirmed / partially_shipped).
        warehouse: inventory.Warehouse instance to ship from.
        shipped_date: Date of shipment.
        items_data: list of dicts, each with:
            - sales_order_item_id (int)
            - quantity_shipped (Decimal or numeric)
        tracking_number: Optional carrier tracking number.
        user: Optional user performing the action.

    Returns:
        The newly created Shipment instance.

    Raises:
        ValueError: If the order status doesn't allow shipping, or quantities
            exceed remaining.
    """
    if sales_order.status not in ('confirmed', 'partially_shipped'):
        raise ValueError(
            f'Cannot ship order {sales_order.so_number}: '
            f'current status is "{sales_order.get_status_display()}".'
        )

    if not items_data:
        raise ValueError('items_data must contain at least one item.')

    with transaction.atomic():
        # 1. Auto-generate shipment number
        shipment_number = generate_document_number(
            company=sales_order.company,
            prefix='SH',
            model_class=Shipment,
            field_name='shipment_number',
        )

        # 2. Create the shipment header
        shipment = Shipment.objects.create(
            company=sales_order.company,
            shipment_number=shipment_number,
            sales_order=sales_order,
            warehouse=warehouse,
            shipped_date=shipped_date,
            tracking_number=tracking_number,
            created_by=user,
        )

        # Import inventory services (lazy to avoid circular imports)
        from apps.inventory.services import adjust_stock, release_stock

        # 3 & 4. Process each shipment line
        for line in items_data:
            so_item = SalesOrderItem.objects.select_for_update().get(
                pk=line['sales_order_item_id'],
                sales_order=sales_order,
            )
            qty = Decimal(str(line['quantity_shipped']))

            # Validate quantity doesn't exceed remaining
            remaining = so_item.quantity - so_item.quantity_shipped
            if qty > remaining:
                raise ValueError(
                    f'Cannot ship {qty} of {so_item.product}: '
                    f'only {remaining} remaining on SO item #{so_item.pk}.'
                )

            # Create shipment item
            ShipmentItem.objects.create(
                shipment=shipment,
                sales_order_item=so_item,
                quantity_shipped=qty,
            )

            # Deduct from warehouse stock (negative adjustment)
            adjust_stock(
                company=sales_order.company,
                warehouse=warehouse,
                product=so_item.product,
                quantity=-qty,
                movement_type='sales_shipment',
                reference_type='Shipment',
                reference_id=shipment.id,
                user=user,
            )

            # Release the reserved stock for this quantity
            release_stock(
                company=sales_order.company,
                product=so_item.product,
                warehouse=sales_order.warehouse,
                quantity=qty,
            )

            # 5. Update the SO item shipped qty
            so_item.quantity_shipped += qty
            so_item.save(update_fields=['quantity_shipped'])

        # 6. Update SO status based on fulfilment
        all_items = sales_order.items.all()
        all_shipped = all(item.is_fully_shipped for item in all_items)
        if all_shipped:
            sales_order.status = 'shipped'
        else:
            sales_order.status = 'partially_shipped'
        sales_order.save(update_fields=['status'])

    return shipment


# ──────────────────────────────────────────────────────────────────────────────
# Generate Invoice
# ──────────────────────────────────────────────────────────────────────────────

def generate_invoice(
    sales_order,
    invoice_date,
    due_date,
    tax_rate=Decimal('0'),
    user=None,
):
    """
    Generate an invoice from a sales order.

    Steps:
        1. Auto-generate invoice_number (prefix 'INV').
        2. Create Invoice with line items mirroring the SO items.
        3. Calculate subtotal, tax_amount, and total_amount.
        4. Transition the sales order to 'invoiced'.

    Args:
        sales_order: SalesOrder instance.
        invoice_date: Date to issue the invoice.
        due_date: Payment due date.
        tax_rate: Tax percentage (e.g. Decimal('18.00') for 18%).
        user: Optional user performing the action.

    Returns:
        The newly created Invoice instance.

    Raises:
        ValueError: If the order cannot be invoiced.
    """
    valid_statuses = ('confirmed', 'partially_shipped', 'shipped')
    if sales_order.status not in valid_statuses:
        raise ValueError(
            f'Cannot invoice order {sales_order.so_number}: '
            f'current status is "{sales_order.get_status_display()}".'
        )

    with transaction.atomic():
        # 1. Auto-generate invoice number
        invoice_number = generate_document_number(
            company=sales_order.company,
            prefix='INV',
            model_class=Invoice,
            field_name='invoice_number',
        )

        # 2. Calculate subtotal from SO items
        subtotal = Decimal('0.00')
        so_items = sales_order.items.select_related('product').all()

        # 3. Tax calculations
        tax_rate = Decimal(str(tax_rate))
        for item in so_items:
            subtotal += item.line_total

        tax_amount = (subtotal * tax_rate / Decimal('100')).quantize(
            Decimal('0.01')
        )
        total_amount = subtotal + tax_amount

        # Create the invoice header
        invoice = Invoice.objects.create(
            company=sales_order.company,
            invoice_number=invoice_number,
            sales_order=sales_order,
            customer=sales_order.customer,
            invoice_date=invoice_date,
            due_date=due_date,
            subtotal=subtotal,
            tax_rate=tax_rate,
            tax_amount=tax_amount,
            total_amount=total_amount,
            created_by=user,
        )

        # Create invoice line items from SO items
        invoice_items = []
        for so_item in so_items:
            invoice_items.append(
                InvoiceItem(
                    invoice=invoice,
                    product=so_item.product,
                    description=str(so_item.product),
                    quantity=so_item.quantity,
                    unit_price=so_item.unit_price,
                )
            )
        InvoiceItem.objects.bulk_create(invoice_items)

        # 4. Transition SO status to 'invoiced'
        sales_order.status = 'invoiced'
        sales_order.save(update_fields=['status'])

    return invoice


# ──────────────────────────────────────────────────────────────────────────────
# Mark Invoice Paid
# ──────────────────────────────────────────────────────────────────────────────

def mark_invoice_paid(invoice):
    """
    Mark an invoice as paid.

    Args:
        invoice: Invoice instance to mark.

    Returns:
        The updated Invoice instance.

    Raises:
        ValueError: If the invoice is already paid or cancelled.
    """
    if invoice.status in ('paid', 'cancelled'):
        raise ValueError(
            f'Cannot mark invoice {invoice.invoice_number} as paid: '
            f'current status is "{invoice.get_status_display()}".'
        )

    invoice.status = 'paid'
    invoice.save(update_fields=['status'])
    return invoice
