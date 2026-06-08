"""
User and CompanyMembership models for authentication and RBAC.
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


# Available roles for company members
ROLE_CHOICES = [
    ('admin', 'Administrator'),
    ('manager', 'Manager'),
    ('warehouse_staff', 'Warehouse Staff'),
    ('purchase_officer', 'Purchase Officer'),
    ('production_staff', 'Production Staff'),
    ('sales_staff', 'Sales Staff'),
    ('viewer', 'Viewer'),
]


class User(AbstractUser):
    """
    Custom user model extending Django's AbstractUser.
    Users can belong to multiple companies via CompanyMembership.
    """
    phone = models.CharField(max_length=20, blank=True)
    is_onboarded = models.BooleanField(
        default=False,
        help_text='Whether the user has completed initial onboarding.',
    )

    class Meta:
        ordering = ['-date_joined']

    def __str__(self):
        return f'{self.get_full_name() or self.username}'

    @property
    def active_membership(self):
        """Get the user's first active company membership."""
        return self.company_memberships.filter(is_active=True).first()

    @property
    def active_company(self):
        """Get the user's active company."""
        membership = self.active_membership
        return membership.company if membership else None

    @property
    def active_role(self):
        """Get the user's role in their active company."""
        membership = self.active_membership
        return membership.role if membership else None


class CompanyMembership(models.Model):
    """
    Links users to companies with a specific role.
    Supports multi-company membership (a user can belong to multiple companies).
    """
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='company_memberships',
    )
    company = models.ForeignKey(
        'company.Company',
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='viewer')
    is_active = models.BooleanField(default=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'company']
        ordering = ['-joined_at']

    def __str__(self):
        return f'{self.user} → {self.company} ({self.get_role_display()})'
