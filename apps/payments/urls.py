from django.urls import path
from . import views

urlpatterns = [
    # Payment processing
    path('order/<int:order_id>/pay/', views.process_order_payment, name='process-order-payment'),
    path('<uuid:payment_id>/retry/', views.retry_payment, name='retry-payment'),
    
    # Payment management
    path('', views.PaymentListView.as_view(), name='payment-list'),
    path('<uuid:pk>/', views.PaymentDetailView.as_view(), name='payment-detail'),
    
    # Refunds
    path('<uuid:payment_id>/refund/', views.request_refund, name='request-refund'),
]