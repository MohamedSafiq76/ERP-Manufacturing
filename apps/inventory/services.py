"""
Inventory service layer.

All stock-altering operations go through these functions so that
StockItem quantities and StockMovement records are always kept in sync
inside a single atomic transaction.
"""
from decimal import Decimal

from django.db import transaction

from .models import StockItem, StockMovement


# ------------------------------------------------------------------
# adjust_stock — the core building-block
# ------------------------------------------------------------------

@transaction.atomic
def adjust_stock(
    company,
    product,
    warehouse,
    quantity,
    movement_type,
    reference_type='',
    reference_id=None,
    notes='',
    user=None,
):
    """
    Adjust stock for a product in a warehouse.

    Creates a ``StockMovement`` record and updates (or creates) the
    corresponding ``StockItem.quantity_on_hand``.

    Args:
        company:        Company instance (tenant).
        product:        Product instance.
        warehouse:      Warehouse instance.
        quantity:        Decimal – positive for IN, negative for OUT.
        movement_type:  One of the StockMovement.MOVEMENT_TYPE_CHOICES keys.
        reference_type: Optional label for the source document type.
        reference_id:   Optional PK of the source document.
        notes:          Optional free-text notes.
        user:           The user performing the operation (for audit).

    Returns:
        StockMovement: The newly created movement record.

    Raises:
        ValueError: If quantity is zero.
    """
    quantity = Decimal(str(quantity))
    if quantity == 0:
        raise ValueError('Stock adjustment quantity must not be zero.')

    # Get or create the StockItem (using select_for_update to avoid races)
    stock_item, _created = StockItem.objects.select_for_update().get_or_create(
        company=company,
        product=product,
        warehouse=warehouse,
        defaults={
            'quantity_on_hand': Decimal('0'),
            'quantity_reserved': Decimal('0'),
            'created_by': user,
        },
    )

    # Prevent negative on-hand for non-adjustment types
    new_on_hand = stock_item.quantity_on_hand + quantity
    if new_on_hand < 0 and movement_type != 'adjustment':
        raise ValueError(
            f'Insufficient stock. Current on-hand: {stock_item.quantity_on_hand}, '
            f'requested adjustment: {quantity}.'
        )

    stock_item.quantity_on_hand = new_on_hand
    stock_item.save(update_fields=['quantity_on_hand', 'updated_at'])

    # Create the audit movement
    movement = StockMovement.objects.create(
        company=company,
        product=product,
        warehouse=warehouse,
        movement_type=movement_type,
        quantity=quantity,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        created_by=user,
    )

    return movement


# ------------------------------------------------------------------
# reserve_stock / release_stock
# ------------------------------------------------------------------

@transaction.atomic
def reserve_stock(company, product, warehouse, quantity):
    """
    Reserve stock for a sales order.

    Increases ``StockItem.quantity_reserved``.  Raises ``ValueError``
    if the available quantity (on_hand − reserved) is less than the
    requested amount.

    Args:
        company:   Company instance.
        product:   Product instance.
        warehouse: Warehouse instance.
        quantity:  Decimal amount to reserve (must be > 0).

    Raises:
        ValueError: If quantity <= 0 or insufficient available stock.
        StockItem.DoesNotExist: If no stock record exists.
    """
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise ValueError('Reserve quantity must be positive.')

    try:
        stock_item = (
            StockItem.objects
            .select_for_update()
            .get(company=company, product=product, warehouse=warehouse)
        )
    except StockItem.DoesNotExist:
        raise ValueError(
            f'No stock record found for product "{product}" '
            f'in warehouse "{warehouse}".'
        )

    if stock_item.quantity_available < quantity:
        raise ValueError(
            f'Insufficient available stock to reserve. '
            f'Available: {stock_item.quantity_available}, requested: {quantity}.'
        )

    stock_item.quantity_reserved += quantity
    stock_item.save(update_fields=['quantity_reserved', 'updated_at'])


@transaction.atomic
def release_stock(company, product, warehouse, quantity):
    """
    Release previously reserved stock.

    Decreases ``StockItem.quantity_reserved``.

    Args:
        company:   Company instance.
        product:   Product instance.
        warehouse: Warehouse instance.
        quantity:  Decimal amount to release (must be > 0).

    Raises:
        ValueError: If quantity <= 0 or exceeds current reservation.
        StockItem.DoesNotExist: If no stock record exists.
    """
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise ValueError('Release quantity must be positive.')

    try:
        stock_item = (
            StockItem.objects
            .select_for_update()
            .get(company=company, product=product, warehouse=warehouse)
        )
    except StockItem.DoesNotExist:
        raise ValueError(
            f'No stock record found for product "{product}" '
            f'in warehouse "{warehouse}".'
        )

    if stock_item.quantity_reserved < quantity:
        raise ValueError(
            f'Cannot release more than what is reserved. '
            f'Reserved: {stock_item.quantity_reserved}, requested: {quantity}.'
        )

    stock_item.quantity_reserved -= quantity
    stock_item.save(update_fields=['quantity_reserved', 'updated_at'])


# ------------------------------------------------------------------
# transfer_stock
# ------------------------------------------------------------------

@transaction.atomic
def transfer_stock(company, product, from_warehouse, to_warehouse, quantity, user=None):
    """
    Transfer stock between two warehouses.

    Creates two ``StockMovement`` records (one OUT, one IN) and updates
    the corresponding ``StockItem`` rows.

    Args:
        company:        Company instance.
        product:        Product instance.
        from_warehouse: Source Warehouse instance.
        to_warehouse:   Destination Warehouse instance.
        quantity:       Decimal amount to transfer (must be > 0).
        user:           The user performing the transfer.

    Returns:
        tuple[StockMovement, StockMovement]: (outbound_movement, inbound_movement)

    Raises:
        ValueError: If warehouses are the same, quantity <= 0,
                    or insufficient stock at source.
    """
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise ValueError('Transfer quantity must be positive.')

    if from_warehouse.pk == to_warehouse.pk:
        raise ValueError('Source and destination warehouses must be different.')

    # Deduct from source warehouse
    out_movement = adjust_stock(
        company=company,
        product=product,
        warehouse=from_warehouse,
        quantity=-quantity,
        movement_type='transfer',
        reference_type='WarehouseTransfer',
        notes=f'Transfer OUT to {to_warehouse.code}',
        user=user,
    )

    # Add to destination warehouse
    in_movement = adjust_stock(
        company=company,
        product=product,
        warehouse=to_warehouse,
        quantity=quantity,
        movement_type='transfer',
        reference_type='WarehouseTransfer',
        notes=f'Transfer IN from {from_warehouse.code}',
        user=user,
    )

    return out_movement, in_movement
