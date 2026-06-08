from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User, CompanyMembership


class CompanyMembershipInline(admin.TabularInline):
    model = CompanyMembership
    extra = 0
    readonly_fields = ['joined_at']


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = [
        'username', 'email', 'first_name', 'last_name',
        'is_onboarded', 'is_active', 'date_joined',
    ]
    list_filter = ['is_active', 'is_staff', 'is_onboarded']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    inlines = [CompanyMembershipInline]
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Additional Info', {'fields': ('phone', 'is_onboarded')}),
    )


@admin.register(CompanyMembership)
class CompanyMembershipAdmin(admin.ModelAdmin):
    list_display = ['user', 'company', 'role', 'is_active', 'joined_at']
    list_filter = ['role', 'is_active', 'company']
    search_fields = ['user__username', 'user__email', 'company__name']
    raw_id_fields = ['user', 'company']
