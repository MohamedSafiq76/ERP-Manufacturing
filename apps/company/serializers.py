"""
Company serializers.
"""
from rest_framework import serializers
from .models import Company


class CompanySerializer(serializers.ModelSerializer):
    """Full company detail serializer."""
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Company
        fields = [
            'id', 'name', 'slug', 'registration_number', 'industry',
            'address', 'city', 'state', 'country', 'postal_code',
            'phone', 'email', 'website', 'is_active',
            'member_count', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'slug', 'created_at', 'updated_at', 'member_count']

    def get_member_count(self, obj):
        return obj.memberships.filter(is_active=True).count()


class CompanyListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for company listings."""

    class Meta:
        model = Company
        fields = ['id', 'name', 'slug', 'industry', 'is_active']
        read_only_fields = ['id', 'slug']
