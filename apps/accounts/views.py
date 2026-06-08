"""
Account views — registration, profile, user management.
"""
from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from core.permissions import IsCompanyAdmin
from .models import CompanyMembership
from .serializers import (
    CustomTokenObtainPairSerializer,
    CompanyRegistrationSerializer,
    UserProfileSerializer,
    CompanyMembershipSerializer,
    InviteUserSerializer,
)

User = get_user_model()


class CustomTokenObtainPairView(TokenObtainPairView):
    """
    POST /api/v1/accounts/login/
    Returns JWT access + refresh tokens with embedded role/company claims.
    """
    serializer_class = CustomTokenObtainPairSerializer


class CompanyRegistrationView(generics.CreateAPIView):
    """
    POST /api/v1/accounts/register/
    Register a new company and its admin user.
    Public endpoint — no authentication required.
    """
    serializer_class = CompanyRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        return Response(
            {
                'message': 'Company registered successfully.',
                'company': {
                    'id': result['company'].id,
                    'name': result['company'].name,
                    'slug': result['company'].slug,
                },
                'user': {
                    'id': result['user'].id,
                    'username': result['user'].username,
                    'email': result['user'].email,
                },
            },
            status=status.HTTP_201_CREATED,
        )


class UserProfileView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/v1/accounts/profile/ — View current user profile
    PATCH /api/v1/accounts/profile/ — Update profile (name, phone, etc.)
    """
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class CompanyMemberListView(generics.ListAPIView):
    """
    GET /api/v1/accounts/users/ — List all members of the current company.
    Admin only.
    """
    serializer_class = CompanyMembershipSerializer
    permission_classes = [permissions.IsAuthenticated, IsCompanyAdmin]

    def get_queryset(self):
        membership = self.request.user.company_memberships.filter(
            is_active=True
        ).first()
        if membership is None:
            return CompanyMembership.objects.none()
        return CompanyMembership.objects.filter(
            company=membership.company
        ).select_related('user', 'company')


class InviteUserView(generics.CreateAPIView):
    """
    POST /api/v1/accounts/users/invite/ — Invite a new user to the company.
    Admin only.
    """
    serializer_class = InviteUserSerializer
    permission_classes = [permissions.IsAuthenticated, IsCompanyAdmin]

    def get_serializer_context(self):
        context = super().get_serializer_context()
        membership = self.request.user.company_memberships.filter(
            is_active=True
        ).first()
        context['company'] = membership.company if membership else None
        return context

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        return Response(
            {
                'message': 'User invited successfully.',
                'user': {
                    'id': result['user'].id,
                    'username': result['user'].username,
                    'email': result['user'].email,
                },
                'role': result['membership'].get_role_display(),
            },
            status=status.HTTP_201_CREATED,
        )


class UpdateMemberRoleView(generics.UpdateAPIView):
    """
    PATCH /api/v1/accounts/users/<id>/ — Update a member's role.
    Admin only.
    """
    serializer_class = CompanyMembershipSerializer
    permission_classes = [permissions.IsAuthenticated, IsCompanyAdmin]
    lookup_field = 'pk'

    def get_queryset(self):
        membership = self.request.user.company_memberships.filter(
            is_active=True
        ).first()
        if membership is None:
            return CompanyMembership.objects.none()
        return CompanyMembership.objects.filter(company=membership.company)
