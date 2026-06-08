"""
Abstract base models for tenant-scoped data.
All business models should inherit from BaseModel to get automatic
tenant isolation, timestamps, and audit fields.
"""
from django.conf import settings
from django.db import models


class BaseModel(models.Model):
    """
    Abstract base model providing:
    - Tenant isolation via company FK
    - Created/updated timestamps
    - Audit trail (created_by)
    """
    company = models.ForeignKey(
        'company.Company',
        on_delete=models.CASCADE,
        related_name='%(app_label)s_%(class)s_set',
        help_text='The company (tenant) this record belongs to.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(app_label)s_%(class)s_created',
        help_text='User who created this record.',
    )

    class Meta:
        abstract = True
        ordering = ['-created_at']

    def __str__(self):
        if hasattr(self, 'name'):
            return self.name
        return f'{self.__class__.__name__} #{self.pk}'
