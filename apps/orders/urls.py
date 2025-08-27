from django.urls import path
from . import views

urlpatterns = [
    # Order management
    path('', views.OrderListView.as_view(), name='order-list'),
    path('create/', views.OrderCreateView.as_view(), name='order-create'),
    path('<int:pk>/', views.OrderDetailView.as_view(), name='order-detail'),
    path('<int:order_id>/accept/', views.accept_order, name='order-accept'),
    path('<int:order_id>/status/', views.update_order_status, name='order-status-update'),
    
    # Order messages
    path('<int:order_id>/messages/', views.OrderMessageListView.as_view(), name='order-messages'),
    path('<int:order_id>/messages/send/', views.send_order_message, name='send-order-message'),
    
    # Order ratings
    path('<int:order_id>/rate/', views.rate_order, name='rate-order'),
]