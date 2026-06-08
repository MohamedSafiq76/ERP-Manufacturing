import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.development')
django.setup()

from apps.accounts.models import User
from apps.company.models import Company
from apps.accounts.models import CompanyMembership

# Create initial company
company, _ = Company.objects.get_or_create(
    name='Demo Manufacturing Inc.',
    slug='demo-manufacturing',
)

# Create superuser
if not User.objects.filter(email='admin@erp.local').exists():
    user = User.objects.create_superuser(
        username='admin',
        email='admin@erp.local',
        password='adminpassword123',
        first_name='System',
        last_name='Admin'
    )
    
    # Associate user with company
    CompanyMembership.objects.get_or_create(
        user=user,
        company=company,
        role='admin',
        is_active=True
    )
    print("Created superuser admin@erp.local with password 'adminpassword123'")
else:
    print("Superuser already exists.")
