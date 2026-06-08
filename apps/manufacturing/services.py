"""
Manufacturing service layer — encapsulates all production business logic.

All multi-model mutations are wrapped in atomic transactions.
Views should call these functions rather than manipulating models directly.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.utils import generate_document_number
from .models import ProductionOrder, MaterialConsumption, ProductionOutput


# ---------------------------------------------------------------------------
# Create Production Order
# ---------------------------------------------------------------------------

@transaction.atomic
def create_production_order(
    company,
    product,
    bom,
    warehouse,
    quantity_planned,
    planned_start_date,
    planned_end_date,
    user=None,
):
    """
    Create a production order with a frozen BOM snapshot.

    Steps:
      1. Validate the BOM belongs to the product and is active.
      2. Snapshot the BOM items as a JSON list.
      3. Generate a sequential order number (MO-00001, MO-00002, …).
      4. Create the ProductionOrder.
      5. Pre-populate MaterialConsumption rows from the snapshot.

    Args:
        company: Company instance (tenant).
        product: Product instance — the finished good.
        bom: BillOfMaterial instance.
        warehouse: Warehouse instance — source/target warehouse.
        quantity_planned: Decimal — how many units to produce.
        planned_start_date: date — target start.
        planned_end_date: date — target completion.
        user: User instance (optional) — audit trail.

    Returns:
        ProductionOrder instance.

    Raises:
        ValidationError: if BOM is invalid or does not belong to the product.
    """
    # 1. Validate BOM belongs to the given product
    if bom.product_id != product.id:
        raise ValidationError(
            'The selected Bill of Materials does not belong to this product.'
        )

    # Validate BOM is active (if the model has an is_active flag)
    if hasattr(bom, 'is_active') and not bom.is_active:
        raise ValidationError(
            'The selected Bill of Materials is not active.'
        )

    # Validate planned dates
    if planned_end_date < planned_start_date:
        raise ValidationError(
            'Planned end date cannot be before planned start date.'
        )

    # 2. Snapshot BOM items as JSON
    bom_items = bom.items.select_related('material').all()
    snapshot = []
    for item in bom_items:
        snapshot.append({
            'material_id': item.material_id,
            'material_name': item.material.name,
            'material_sku': getattr(item.material, 'sku', ''),
            'quantity': str(item.quantity),
            'uom': getattr(item, 'uom', '') or str(getattr(item.material, 'uom', '')),
        })

    # 3. Auto-generate order number
    order_number = generate_document_number(
        company=company,
        prefix='MO',
        model_class=ProductionOrder,
        field_name='order_number',
    )

    # 4. Create the production order
    production_order = ProductionOrder.objects.create(
        company=company,
        order_number=order_number,
        product=product,
        bom=bom,
        bom_snapshot=snapshot,
        warehouse=warehouse,
        quantity_planned=quantity_planned,
        quantity_produced=Decimal('0'),
        status='draft',
        planned_start_date=planned_start_date,
        planned_end_date=planned_end_date,
        created_by=user,
    )

    # 5. Pre-populate MaterialConsumption rows from snapshot
    consumption_records = []
    for item_data in snapshot:
        consumption_records.append(
            MaterialConsumption(
                company=company,
                production_order=production_order,
                product_id=item_data['material_id'],
                quantity_planned=Decimal(item_data['quantity']) * quantity_planned,
                quantity_consumed=Decimal('0'),
                created_by=user,
            )
        )
    MaterialConsumption.objects.bulk_create(consumption_records)

    return production_order


# ---------------------------------------------------------------------------
# Start Production
# ---------------------------------------------------------------------------

@transaction.atomic
def start_production(production_order):
    """
    Transition a confirmed production order to in-progress.

    Validations:
      1. Status must be 'confirmed'.
      2. Sufficient raw material stock in the warehouse for all planned
         consumption items.

    Side effects:
      - Sets status to 'in_progress'.
      - Sets actual_start_date to today.

    Raises:
        ValidationError: if status is wrong or stock is insufficient.
    """
    if production_order.status != 'confirmed':
        raise ValidationError(
            f'Cannot start production. Current status is '
            f'"{production_order.get_status_display()}", but must be "Confirmed".'
        )

    # Check stock availability for every planned material
    from apps.inventory.models import StockItem

    insufficient = []
    consumptions = production_order.consumptions.select_related('product').all()

    for consumption in consumptions:
        try:
            stock = StockItem.objects.get(
                company=production_order.company,
                warehouse=production_order.warehouse,
                product=consumption.product,
            )
            available = stock.quantity_available
        except StockItem.DoesNotExist:
            available = Decimal('0')

        if available < consumption.quantity_planned:
            insufficient.append(
                f'{consumption.product.name}: need {consumption.quantity_planned}, '
                f'available {available}'
            )

    if insufficient:
        raise ValidationError(
            'Insufficient stock for the following materials:\n'
            + '\n'.join(insufficient)
        )

    production_order.status = 'in_progress'
    production_order.actual_start_date = timezone.now().date()
    production_order.save(update_fields=['status', 'actual_start_date', 'updated_at'])


# ---------------------------------------------------------------------------
# Consume Material
# ---------------------------------------------------------------------------

@transaction.atomic
def consume_material(production_order, material_product, quantity, user=None):
    """
    Record consumption of a raw material during production.

    Steps:
      1. Validate the production order is 'in_progress'.
      2. Find the MaterialConsumption record for this material.
      3. Update quantity_consumed and consumed_at timestamp.
      4. Deduct stock via inventory.services.adjust_stock.

    Args:
        production_order: ProductionOrder instance.
        material_product: Product instance — the raw material.
        quantity: Decimal — amount consumed.
        user: User instance (optional) — audit trail.

    Raises:
        ValidationError: if status is wrong or material not found in the order.
    """
    if production_order.status != 'in_progress':
        raise ValidationError(
            'Material can only be consumed when production is in progress.'
        )

    if quantity <= 0:
        raise ValidationError('Consumption quantity must be greater than zero.')

    # Find the consumption record for this material
    try:
        consumption = production_order.consumptions.get(
            product=material_product,
        )
    except MaterialConsumption.DoesNotExist:
        raise ValidationError(
            f'{material_product.name} is not a planned material for this '
            f'production order.'
        )

    # Update consumption record
    consumption.quantity_consumed += Decimal(str(quantity))
    consumption.consumed_at = timezone.now()
    consumption.save(update_fields=['quantity_consumed', 'consumed_at', 'updated_at'])

    # Deduct stock from warehouse
    from apps.inventory.services import adjust_stock

    adjust_stock(
        company=production_order.company,
        warehouse=production_order.warehouse,
        product=material_product,
        quantity=-abs(quantity),  # negative = deduction
        movement_type='production_in',
        reference_type='ProductionOrder',
        reference_id=production_order.id,
        user=user,
    )


# ---------------------------------------------------------------------------
# Record Output
# ---------------------------------------------------------------------------

@transaction.atomic
def record_output(production_order, quantity_produced, user=None, notes=''):
    """
    Record finished goods produced against a production order.

    Steps:
      1. Validate the production order is 'in_progress'.
      2. Create a ProductionOutput record.
      3. Increment production_order.quantity_produced.
      4. Add stock to the warehouse via inventory.services.adjust_stock.

    Args:
        production_order: ProductionOrder instance.
        quantity_produced: Decimal — units produced in this batch.
        user: User instance (optional) — audit trail.
        notes: str — optional notes about this output batch.

    Returns:
        ProductionOutput instance.

    Raises:
        ValidationError: if status is wrong or quantity is invalid.
    """
    if production_order.status != 'in_progress':
        raise ValidationError(
            'Output can only be recorded when production is in progress.'
        )

    if quantity_produced <= 0:
        raise ValidationError('Output quantity must be greater than zero.')

    # Create output record
    output = ProductionOutput.objects.create(
        company=production_order.company,
        production_order=production_order,
        quantity_produced=quantity_produced,
        notes=notes,
        created_by=user,
    )

    # Update cumulative produced quantity on the order
    production_order.quantity_produced += Decimal(str(quantity_produced))
    production_order.save(update_fields=['quantity_produced', 'updated_at'])

    # Add finished goods to warehouse stock
    from apps.inventory.services import adjust_stock

    adjust_stock(
        company=production_order.company,
        warehouse=production_order.warehouse,
        product=production_order.product,
        quantity=abs(quantity_produced),  # positive = addition
        movement_type='production_out',
        reference_type='ProductionOrder',
        reference_id=production_order.id,
        user=user,
    )

    return output


# ---------------------------------------------------------------------------
# Complete Production
# ---------------------------------------------------------------------------

@transaction.atomic
def complete_production(production_order):
    """
    Mark a production order as completed.

    Validations:
      1. Status must be 'in_progress'.

    Side effects:
      - Sets status to 'completed'.
      - Sets actual_end_date to today.

    Raises:
        ValidationError: if status is wrong.
    """
    if production_order.status != 'in_progress':
        raise ValidationError(
            f'Cannot complete production. Current status is '
            f'"{production_order.get_status_display()}", but must be "In Progress".'
        )

    production_order.status = 'completed'
    production_order.actual_end_date = timezone.now().date()
    production_order.save(update_fields=['status', 'actual_end_date', 'updated_at'])
