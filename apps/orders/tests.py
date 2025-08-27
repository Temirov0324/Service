from django.test import TestCase
from rest_framework.test import APITestCase
from rest_framework import status
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import Order
from decimal import Decimal

User = get_user_model()


class OrderModelTestCase(TestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client1',
            email='client@example.com',
            password='testpass123',
            role='client'
        )
        
        self.worker_user = User.objects.create_user(
            username='worker1',
            email='worker@example.com',
            password='testpass123',
            role='worker',
            specialty='plumbing',
            gender='male'
        )
    
    def test_order_creation(self):
        order = Order.objects.create(
            client=self.client_user,
            service_type='plumbing',
            title='Fix kitchen sink',
            description='Leaky faucet needs fixing',
            address='123 Main St',
            city='New York',
            estimated_duration=2
        )
        
        self.assertEqual(order.client, self.client_user)
        self.assertEqual(order.status, 'pending')
        self.assertGreater(order.price, 0)
    
    def test_dynamic_price_calculation(self):
        order = Order(
            client=self.client_user,
            service_type='plumbing',
            title='Emergency repair',
            estimated_duration=3,
            urgency='urgent'
        )
        
        calculated_price = order.calculate_dynamic_price()
        expected_price = Decimal('40.00') * 3 * Decimal('1.5')  # base * duration * urgency
        
        self.assertEqual(calculated_price, expected_price)


class OrderAPITestCase(APITestCase):
    def setUp(self):
        self.client_user = User.objects.create_user(
            username='client1',
            email='client@example.com',
            password='testpass123',
            role='client'
        )
        
        self.worker_user = User.objects.create_user(
            username='worker1',
            email='worker@example.com',
            password='testpass123',
            role='worker',
            specialty='plumbing',
            gender='male'
        )
        
        self.order_data = {
            'service_type': 'plumbing',
            'title': 'Fix bathroom sink',
            'description': 'Sink is clogged',
            'address': '456 Oak Ave',
            'city': 'Boston',
            'estimated_duration': 2,
            'urgency': 'medium'
        }
    
    def test_client_can_create_order(self):
        self.client.force_authenticate(user=self.client_user)
        url = reverse('order-create')
        response = self.client.post(url, self.order_data)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data['success'])
        self.assertEqual(Order.objects.count(), 1)
    
    def test_worker_cannot_create_order(self):
        self.client.force_authenticate(user=self.worker_user)
        url = reverse('order-create')
        response = self.client.post(url, self.order_data)
        
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
    
    def test_worker_can_accept_matching_order(self):
        # Create order
        order = Order.objects.create(
            client=self.client_user,
            service_type='plumbing',
            status='paid',
            **self.order_data
        )
        
        self.client.force_authenticate(user=self.worker_user)
        url = reverse('order-accept', args=[order.id])
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['success'])
        
        order.refresh_from_db()
        self.assertEqual(order.status, 'accepted')
        self.assertEqual(order.worker, self.worker_user)