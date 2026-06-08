"""
Dashboard views — centralized analytics and KPI endpoints.
"""
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum, Count, Q, F
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import IsCompanyAdminOrManager


class DashboardSummaryView(APIView):
    """
    GET /api/v1/dashboard/summary/
    Returns a comprehensive summary of key business metrics.
    Access: Admin and Manager roles only.
    """
    permission_classes = [permissions.IsAuthenticated, IsCompanyAdminOrManager]

    def get(self, request):
        membership = request.user.company_memberships.filter(
            is_active=True
        ).first()

        if not membership:
            return Response(
                {'error': 'No active company membership found.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        company = membership.company
        today = timezone.now().date()
        month_start = today.replace(day=1)

        data = {
            'inventory': self._get_inventory_metrics(company),
            'procurement': self._get_procurement_metrics(company, month_start),
            'manufacturing': self._get_manufacturing_metrics(company, month_start),
            'sales': self._get_sales_metrics(company, month_start),
            'recent_activities': self._get_recent_activities(company),
        }

        return Response(data)

    def _get_inventory_metrics(self, company):
        """Inventory overview: total products, low stock, stock value."""
        from apps.products.models import Product
        from apps.inventory.models import StockItem

        total_products = Product.objects.filter(
            company=company, is_active=True
        ).count()

        stock_items = StockItem.objects.filter(company=company)

        # Low stock: items where available qty <= product's reorder level
        low_stock_items = stock_items.filter(
            quantity_on_hand__lte=F('product__reorder_level'),
            product__reorder_level__gt=0,
        )

        # Total stock value
        total_stock_value = stock_items.aggregate(
            total=Sum(
                F('quantity_on_hand') * F('product__cost_price'),
            )
        )['total'] or Decimal('0.00')

        # Stock by warehouse
        stock_by_warehouse = (
            stock_items
            .values('warehouse__name', 'warehouse__code')
            .annotate(
                item_count=Count('id'),
                total_quantity=Sum('quantity_on_hand'),
            )
            .order_by('warehouse__name')
        )

        return {
            'total_products': total_products,
            'low_stock_alerts': low_stock_items.count(),
            'total_stock_value': float(total_stock_value),
            'stock_by_warehouse': list(stock_by_warehouse),
        }

    def _get_procurement_metrics(self, company, month_start):
        """Procurement overview: pending PRs, open POs, deliveries."""
        from apps.procurement.models import (
            PurchaseRequisition, PurchaseOrder,
        )

        pending_requisitions = PurchaseRequisition.objects.filter(
            company=company,
            status__in=['draft', 'submitted'],
        ).count()

        open_purchase_orders = PurchaseOrder.objects.filter(
            company=company,
            status__in=['draft', 'sent', 'partially_received'],
        ).count()

        pending_deliveries = PurchaseOrder.objects.filter(
            company=company,
            status__in=['sent', 'partially_received'],
        ).count()

        total_purchase_value = PurchaseOrder.objects.filter(
            company=company,
            order_date__gte=month_start,
            status__in=['sent', 'partially_received', 'received'],
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        return {
            'pending_requisitions': pending_requisitions,
            'open_purchase_orders': open_purchase_orders,
            'pending_deliveries': pending_deliveries,
            'total_purchase_value_this_month': float(total_purchase_value),
        }

    def _get_manufacturing_metrics(self, company, month_start):
        """Manufacturing overview: active orders, completed, efficiency."""
        from apps.manufacturing.models import ProductionOrder

        active_orders = ProductionOrder.objects.filter(
            company=company,
            status__in=['confirmed', 'in_progress'],
        ).count()

        completed_this_month = ProductionOrder.objects.filter(
            company=company,
            status='completed',
            actual_end_date__gte=month_start,
        ).count()

        # Production efficiency: avg(quantity_produced / quantity_planned * 100)
        completed_orders = ProductionOrder.objects.filter(
            company=company,
            status='completed',
            quantity_planned__gt=0,
        )
        if completed_orders.exists():
            total_planned = completed_orders.aggregate(
                total=Sum('quantity_planned')
            )['total'] or Decimal('1')
            total_produced = completed_orders.aggregate(
                total=Sum('quantity_produced')
            )['total'] or Decimal('0')
            efficiency = float(
                (total_produced / total_planned) * 100
            ) if total_planned else 0
        else:
            efficiency = 0

        return {
            'active_production_orders': active_orders,
            'completed_this_month': completed_this_month,
            'production_efficiency': round(efficiency, 1),
        }

    def _get_sales_metrics(self, company, month_start):
        """Sales overview: open orders, revenue, invoices."""
        from apps.sales.models import SalesOrder, Invoice

        open_orders = SalesOrder.objects.filter(
            company=company,
            status__in=['draft', 'confirmed', 'partially_shipped'],
        ).count()

        revenue_this_month = Invoice.objects.filter(
            company=company,
            invoice_date__gte=month_start,
            status__in=['sent', 'paid'],
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')

        pending_invoices = Invoice.objects.filter(
            company=company,
            status__in=['draft', 'sent'],
        ).count()

        overdue_invoices = Invoice.objects.filter(
            company=company,
            status='sent',
            due_date__lt=timezone.now().date(),
        ).count()

        return {
            'open_sales_orders': open_orders,
            'revenue_this_month': float(revenue_this_month),
            'pending_invoices': pending_invoices,
            'overdue_invoices': overdue_invoices,
        }

    def _get_recent_activities(self, company):
        """Get recent activities across all modules."""
        from apps.procurement.models import PurchaseOrder
        from apps.manufacturing.models import ProductionOrder
        from apps.sales.models import SalesOrder
        from apps.inventory.models import StockMovement

        activities = []

        # Recent POs
        recent_pos = PurchaseOrder.objects.filter(
            company=company
        ).order_by('-created_at')[:5]
        for po in recent_pos:
            activities.append({
                'type': 'purchase_order',
                'reference': po.po_number,
                'description': f'Purchase Order {po.po_number} - {po.get_status_display()}',
                'status': po.status,
                'date': po.created_at.isoformat(),
            })

        # Recent Production Orders
        recent_mos = ProductionOrder.objects.filter(
            company=company
        ).order_by('-created_at')[:5]
        for mo in recent_mos:
            activities.append({
                'type': 'production_order',
                'reference': mo.order_number,
                'description': f'Production Order {mo.order_number} - {mo.get_status_display()}',
                'status': mo.status,
                'date': mo.created_at.isoformat(),
            })

        # Recent Sales Orders
        recent_sos = SalesOrder.objects.filter(
            company=company
        ).order_by('-created_at')[:5]
        for so in recent_sos:
            activities.append({
                'type': 'sales_order',
                'reference': so.so_number,
                'description': f'Sales Order {so.so_number} - {so.get_status_display()}',
                'status': so.status,
                'date': so.created_at.isoformat(),
            })

        # Sort all by date descending and return top 10
        activities.sort(key=lambda x: x['date'], reverse=True)
        return activities[:10]
