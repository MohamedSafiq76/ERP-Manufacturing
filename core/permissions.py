"""
Shared DRF permission classes for role-based access control.
"""
from rest_framework.permissions import BasePermission


# Role constants
ADMIN = 'admin'
MANAGER = 'manager'
WAREHOUSE_STAFF = 'warehouse_staff'
PURCHASE_OFFICER = 'purchase_officer'
PRODUCTION_STAFF = 'production_staff'
SALES_STAFF = 'sales_staff'
VIEWER = 'viewer'


def _get_user_role(user):
    """Get the user's role in their active company."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMIN
    membership = user.company_memberships.filter(is_active=True).first()
    if membership:
        return membership.role
    return None


class IsCompanyAdmin(BasePermission):
    """Only company administrators."""
    def has_permission(self, request, view):
        return _get_user_role(request.user) == ADMIN


class IsCompanyAdminOrManager(BasePermission):
    """Company administrators or managers."""
    def has_permission(self, request, view):
        return _get_user_role(request.user) in [ADMIN, MANAGER]


class ModulePermission(BasePermission):
    """
    Generic permission that checks user role against a module access matrix.

    Usage in views:
        class ProductViewSet(ModelViewSet):
            permission_classes = [IsAuthenticated, ModulePermission]
            module_name = 'products'
    """

    # Module → list of roles with access
    MODULE_ACCESS = {
        'company':       [ADMIN],
        'accounts':      [ADMIN],
        'products':      [ADMIN, MANAGER, PRODUCTION_STAFF, WAREHOUSE_STAFF, VIEWER],
        'inventory':     [ADMIN, MANAGER, WAREHOUSE_STAFF],
        'procurement':   [ADMIN, MANAGER, PURCHASE_OFFICER],
        'manufacturing': [ADMIN, MANAGER, PRODUCTION_STAFF],
        'sales':         [ADMIN, MANAGER, SALES_STAFF],
        'dashboard':     [ADMIN, MANAGER],
    }

    # Read-only roles: can only GET, HEAD, OPTIONS
    READ_ONLY_ROLES = {
        'products': [WAREHOUSE_STAFF, VIEWER],
    }

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if user.is_superuser:
            return True

        module_name = getattr(view, 'module_name', None)
        if module_name is None:
            return True  # No module restriction

        role = _get_user_role(user)
        if role is None:
            return False

        allowed_roles = self.MODULE_ACCESS.get(module_name, [])
        if role not in allowed_roles:
            return False

        # Check read-only restrictions
        read_only_roles = self.READ_ONLY_ROLES.get(module_name, [])
        if role in read_only_roles and request.method not in ('GET', 'HEAD', 'OPTIONS'):
            return False

        return True
