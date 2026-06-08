"""
Account serializers — registration, login, user management.
"""
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.company.models import Company
from apps.company.serializers import CompanyListSerializer
from .models import CompanyMembership, ROLE_CHOICES

User = get_user_model()


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds role and company info to JWT claims."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        membership = user.company_memberships.filter(is_active=True).first()
        if membership:
            token['role'] = membership.role
            token['company_id'] = membership.company_id
            token['company_name'] = membership.company.name
        token['full_name'] = user.get_full_name()
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        membership = self.user.company_memberships.filter(is_active=True).first()
        data['user'] = {
            'id': self.user.id,
            'username': self.user.username,
            'email': self.user.email,
            'full_name': self.user.get_full_name(),
            'role': membership.role if membership else None,
            'company': membership.company.name if membership else None,
        }
        return data


class CompanyRegistrationSerializer(serializers.Serializer):
    """
    Registers a new company AND the admin user in one transaction.
    Used at: POST /api/v1/accounts/register/
    """
    # Company fields
    company_name = serializers.CharField(max_length=255)
    company_email = serializers.EmailField(required=False)
    company_phone = serializers.CharField(max_length=20, required=False)
    company_address = serializers.CharField(required=False)
    industry = serializers.CharField(max_length=100, required=False, default='Manufacturing')

    # User fields
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, default='')
    phone = serializers.CharField(max_length=20, required=False, default='')

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('Username already taken.')
        return value

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('Email already registered.')
        return value

    def create(self, validated_data):
        # Create the company
        company = Company.objects.create(
            name=validated_data['company_name'],
            email=validated_data.get('company_email', ''),
            phone=validated_data.get('company_phone', ''),
            address=validated_data.get('company_address', ''),
            industry=validated_data.get('industry', 'Manufacturing'),
        )

        # Create the admin user
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data.get('last_name', ''),
            phone=validated_data.get('phone', ''),
            is_onboarded=True,
        )

        # Link user to company as admin
        CompanyMembership.objects.create(
            user=user,
            company=company,
            role='admin',
            is_active=True,
        )

        return {'user': user, 'company': company}


class UserProfileSerializer(serializers.ModelSerializer):
    """Current user's profile with company info."""
    company = serializers.SerializerMethodField()
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name',
            'phone', 'is_onboarded', 'company', 'role', 'date_joined',
        ]
        read_only_fields = ['id', 'username', 'date_joined']

    def get_company(self, obj):
        membership = obj.company_memberships.filter(is_active=True).first()
        if membership:
            return CompanyListSerializer(membership.company).data
        return None

    def get_role(self, obj):
        membership = obj.company_memberships.filter(is_active=True).first()
        if membership:
            return {
                'key': membership.role,
                'label': membership.get_role_display(),
            }
        return None


class CompanyMembershipSerializer(serializers.ModelSerializer):
    """Serializer for listing/managing company members."""
    user_detail = serializers.SerializerMethodField()

    class Meta:
        model = CompanyMembership
        fields = ['id', 'user', 'role', 'is_active', 'joined_at', 'user_detail']
        read_only_fields = ['id', 'joined_at', 'user_detail']

    def get_user_detail(self, obj):
        return {
            'id': obj.user.id,
            'username': obj.user.username,
            'email': obj.user.email,
            'full_name': obj.user.get_full_name(),
        }


class InviteUserSerializer(serializers.Serializer):
    """Invite a new user to the company."""
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150, required=False, default='')
    role = serializers.ChoiceField(choices=ROLE_CHOICES)

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError('Username already taken.')
        return value

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('Email already registered.')
        return value

    def create(self, validated_data):
        company = self.context['company']
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data['first_name'],
            last_name=validated_data.get('last_name', ''),
        )
        membership = CompanyMembership.objects.create(
            user=user,
            company=company,
            role=validated_data['role'],
            is_active=True,
        )
        return {'user': user, 'membership': membership}
