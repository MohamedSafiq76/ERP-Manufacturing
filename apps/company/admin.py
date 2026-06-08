from django.contrib import admin
from .models import Company


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug', 'industry', 'email', 'is_active', 'created_at']
    list_filter = ['is_active', 'industry', 'country']
    search_fields = ['name', 'email', 'registration_number']
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ['created_at', 'updated_at']
