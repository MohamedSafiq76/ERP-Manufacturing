"""
View mixins for tenant-scoped operations.
These mixins ensure data isolation between tenants (companies).
"""
from rest_framework.exceptions import PermissionDenied


class TenantViewMixin:
    """
    Mixin for DRF ViewSets that automatically:
    1. Filters querysets to the current user's company
    2. Sets company and created_by on object creation

    Usage:
        class ProductViewSet(TenantViewMixin, ModelViewSet):
            queryset = Product.objects.all()
            serializer_class = ProductSerializer
    """

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user

        if not user.is_authenticated:
            return qs.none()

        # Superusers can see all data (for admin panel)
        if user.is_superuser:
            return qs

        # Get the user's active company from membership
        membership = getattr(user, '_active_membership', None)
        if membership is None:
            membership = user.company_memberships.filter(is_active=True).first()

        if membership is None:
            return qs.none()

        return qs.filter(company=membership.company)

    def perform_create(self, serializer):
        user = self.request.user
        membership = user.company_memberships.filter(is_active=True).first()

        if membership is None:
            raise PermissionDenied(
                'You are not a member of any company. '
                'Please join or create a company first.'
            )

        serializer.save(
            company=membership.company,
            created_by=user,
        )

    def perform_update(self, serializer):
        serializer.save()

    def get_company(self):
        """Helper to get the current user's active company."""
        user = self.request.user
        membership = user.company_memberships.filter(is_active=True).first()
        if membership is None:
            raise PermissionDenied('No active company membership found.')
        return membership.company
