"""
Company views — admin-only management of company profile.
"""
from rest_framework import generics, permissions
from rest_framework.response import Response
from core.permissions import IsCompanyAdmin
from .models import Company
from .serializers import CompanySerializer


class CompanyDetailView(generics.RetrieveUpdateAPIView):
    """
    GET  /api/v1/company/ — View company profile
    PATCH /api/v1/company/ — Update company profile (admin only)
    """
    serializer_class = CompanySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        membership = self.request.user.company_memberships.filter(
            is_active=True
        ).select_related('company').first()
        if membership is None:
            from rest_framework.exceptions import NotFound
            raise NotFound('No active company membership found.')
        return membership.company

    def get_permissions(self):
        if self.request.method in ('PUT', 'PATCH'):
            return [permissions.IsAuthenticated(), IsCompanyAdmin()]
        return [permissions.IsAuthenticated()]
