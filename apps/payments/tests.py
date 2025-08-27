from django.test import TestCase
from rest_framework.test import APITestCase
from rest_framework import status
from django.urls import reverse
from django.contrib.auth import get_user_model
from decimal import Decimal
from unittest.mock import patch

from .models import Payment, PaymentAttempt
from apps.orders.models import Order

User = get_user_model()


class PaymentModelTestCase(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client1',
            email='client@example.com',
            password='testpass123',
            role='client'
        )
        
        self.order = Order.objects.create(
            client=self.client_user,
            service_type='cleaning',
            title='House cleaning',
            description='Clean my house',
            address='123 Main St',
            city='New York',
            estimated_duration=3,
            price=Decimal('75.00')
        )
    
    def test_payment_creation(self):
        payment = Payment.objects.create(
            order=self.order,
            user=self.client_user,
            amount=self.order.price,
            payment_method='card',
            status='success'
        )
        
        self.assertEqual(payment.order, self.order)
        self.assertEqual(payment.amount, Decimal('75.00'))
        self.assertEqual(payment.status, 'success')


class PaymentAPITestCase(APITestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client1',
            email='client@example.com',
            password='testpass123',
            role='client'
        )
        
        self.order = Order.objects.create(
            client=self.client_user,
            service_type='cleaning',
            title='House cleaning',
            description='Clean my house',
            address='123 Main St',
            city='New York',
            estimated_duration=3,
            price=Decimal('75.00'),
            status='pending'
        )
        
        self.payment_data = {
            'card_number': '4111111111111111',  # Valid test card
            'expiry_month': '12',
            'expiry_year': '2025',
            'cvv': '123',
            'cardholder_name': 'Test User',
            'payment_method': 'card'
        }
    
    def test_process_payment_success(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('process-order-payment', args=[self.order.id])
        
        # Mock successful payment
        with patch('apps.payments.views.PaymentGateway.process_payment') as mock_gateway:
            mock_gateway.return_value = {
                'success': True,
                'transaction_id': 'TXN_TEST_123',
                'status': 'success',
                'message': 'Payment processed successfully'
            }
            
            response = self.client.post(url, self.payment_data)
            
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertTrue(response.data['success'])
            self.assertEqual(Payment.objects.count(), 1)
            
            # Check if order status updated
            self.order.refresh_from_db()
            self.assertEqual(self.order.status, 'paid')
    
    def test_process_payment_failure(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('process-order-payment', args=[self.order.id])
        
        # Mock failed payment
        with patch('apps.payments.views.PaymentGateway.process_payment') as mock_gateway:
            mock_gateway.return_value = {
                'success': False,
                'transaction_id': 'TXN_TEST_456',
                'status': 'failed',
                'message': 'Insufficient funds',
                'error_code': 'ERR_1001'
            }
            
            response = self.client.post(url, self.payment_data)
            
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertFalse(response.data['success'])
            
            # Check if order status updated to canceled
            self.order.refresh_from_db()
            self.assertEqual(self.order.status, 'canceled')
    
    def test_invalid_card_number(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('process-order-payment', args=[self.order.id])
        
        invalid_data = self.payment_data.copy()
        invalid_data['card_number'] = '1234567890123456'  # Invalid card number
        
        response = self.client.post(url, invalid_data)
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data['success'])
        self.assertIn('errors', response.data)
    
    def test_payment_permission_denied(self):
        # Create another user
        other_user = User.objects.create_user(
            username='other',
            email='other@example.com',
            password='testpass123',
            role='client'
        )
        
        self.client.force_authenticate(user=other_user)
        url = reverse('process-order-payment', args=[self.order.id])
        
        response = self.client.post(url, self.payment_data)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(response.data['success'])