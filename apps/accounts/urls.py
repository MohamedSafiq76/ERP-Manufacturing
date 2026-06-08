from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView
from . import views

app_name = 'accounts'

urlpatterns = [
    # Authentication
    path('register/', views.CompanyRegistrationView.as_view(), name='register'),
    path('login/', views.CustomTokenObtainPairView.as_view(), name='login'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token-refresh'),

    # Profile
    path('profile/', views.UserProfileView.as_view(), name='profile'),

    # User management (admin only)
    path('users/', views.CompanyMemberListView.as_view(), name='user-list'),
    path('users/invite/', views.InviteUserView.as_view(), name='user-invite'),
    path('users/<int:pk>/', views.UpdateMemberRoleView.as_view(), name='user-update'),
]
