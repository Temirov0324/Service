from django.urls import path
from . import views

urlpatterns = [
    # Authentication endpoints
    path('register/', views.UserRegistrationView.as_view(), name='user-register'),
    path('login/', views.login_view, name='user-login'),
    
    # Profile management
    path('profile/', views.UserProfileView.as_view(), name='user-profile'),
    
    # Admin endpoints
    path('', views.UserListView.as_view(), name='user-list'),
    path('<int:user_id>/role/', views.update_user_role, name='update-user-role'),
    
    # Worker endpoints
    path('workers/', views.get_workers, name='get-workers'),
]