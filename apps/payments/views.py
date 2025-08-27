import logging
import random
import hashlib
from datetime import datetime
from decimal import Decimal
from rest_framework import status, generics, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.db import transaction
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from drf_spectacular.utils import extend_schema

from .models import Payment, PaymentAttempt, Refund
from .serializers import (
    PaymentCreateSerializer, PaymentSerializer, PaymentListSerializer,
    RefundCreateSerializer, RefundSerializer
)
from apps.orders.models import Order
from apps.users.permissions import IsAdminUser

logger = logging.getLogger('apps.payments')
channel_layer = get_channel_layer()


class PaymentGateway:
    """Fake payment gateway simulator"""
    
    @staticmethod
    def process_payment(payment_data):
        """Simulate payment processing with 70% success rate"""
        # Simulate processing time
        import time
        time.sleep(random.uniform(1, 3))
        
        # 70% success rate as requested
        is_successful = random.random() < 0.70
        
        transaction_id = f"TXN_{datetime.now().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"
        
        if is_successful:
            return {
                'success': True,
                'transaction_id': transaction_id,
                'status': 'success',
                'message': 'Payment processed successfully',
                'gateway': payment_data.get('payment_method', 'card'),
                'amount': str(payment_data['amount']),
                'timestamp': datetime.now().isoformat()
            }
        else:
            error_reasons = [
                'Insufficient funds',
                'Card declined by bank',
                'Invalid card details',
                'Transaction timeout',
                'Network error'
            ]
            
            return {
                'success': False,
                'transaction_id': transaction_id,
                'status': 'failed',
                'message': random.choice(error_reasons),
                'error_code': f'ERR_{random.randint(1001, 1999)}',
                'gateway': payment_data.get('payment_method', 'card'),
                'amount': str(payment_data['amount']),
                'timestamp': datetime.now().isoformat()
            }


@extend_schema(
    summary="Process Order Payment",
    description="Process payment for an order using fake payment gateway",
    tags=["Payments"]
)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def process_order_payment(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id)
        
        # Check if user can pay for this order
        if order.client != request.user and request.user.role != 'admin':
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Check order status
        if order.status != 'pending':
            return Response({
                'success': False,
                'message': f'Cannot pay for order with status: {order.status}'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if payment already exists
        if hasattr(order, 'payment'):
            return Response({
                'success': False,
                'message': 'Payment already exists for this order'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate payment data
        serializer = PaymentCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Invalid payment data',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        with transaction.atomic():
            # Create payment record
            card_number = serializer.validated_data['card_number']
            card_hash = hashlib.sha256(card_number.encode()).hexdigest()
            card_last_four = card_number[-4:]
            
            payment = Payment.objects.create(
                order=order,
                user=request.user,
                amount=order.price,
                payment_method=serializer.validated_data['payment_method'],
                status='processing',
                card_number_hash=card_hash,
                card_last_four=card_last_four
            )
            
            # Create payment attempt record
            attempt = PaymentAttempt.objects.create(
                payment=payment,
                attempt_number=1,
                status='processing'
            )
            
            # Process payment through fake gateway
            gateway_data = {
                'payment_method': payment.payment_method,
                'amount': payment.amount,
                'card_number': card_number,
                'cardholder_name': serializer.validated_data['cardholder_name']
            }
            
            gateway_response = PaymentGateway.process_payment(gateway_data)
            
            # Update payment and attempt based on gateway response
            if gateway_response['success']:
                payment.status = 'success'
                payment.transaction_id = gateway_response['transaction_id']
                payment.processed_at = datetime.now()
                payment.gateway_response = gateway_response
                payment.save()
                
                attempt.status = 'success'
                attempt.gateway_response = gateway_response
                attempt.save()
                
                # Update order status
                order.status = 'paid'
                order.save()
                
                # Send WebSocket notification to matching workers
                try:
                    worker_group = f"specialty_{order.service_type}"
                    if order.preferred_gender:
                        worker_group += f"_gender_{order.preferred_gender}"
                    
                    notification = {
                        'type': 'new_paid_order',
                        'data': {
                            'order_id': order.id,
                            'service_type': order.service_type,
                            'title': order.title,
                            'price': str(order.price),
                            'city': order.city,
                            'urgency': order.urgency,
                            'client_info': {
                                'username': order.client.username
                            }
                        }
                    }
                    
                    async_to_sync(channel_layer.group_send)(worker_group, notification)
                    
                    # Also notify client
                    client_group = f"user_{order.client.id}"
                    client_notification = {
                        'type': 'payment_success',
                        'data': {
                            'order_id': order.id,
                            'payment_id': str(payment.id),
                            'message': 'Payment successful! Your order is now available for workers.'
                        }
                    }
                    async_to_sync(channel_layer.group_send)(client_group, client_notification)
                    
                except Exception as e:
                    logger.error(f"WebSocket notification error: {str(e)}")
                
                logger.info(f"Payment successful: {payment.id} for Order #{order.id}")
                
                return Response({
                    'success': True,
                    'message': 'Payment processed successfully',
                    'payment': PaymentSerializer(payment).data,
                    'order_status': order.status
                }, status=status.HTTP_200_OK)
                
            else:
                payment.status = 'failed'
                payment.gateway_response = gateway_response
                payment.save()
                
                attempt.status = 'failed'
                attempt.error_code = gateway_response.get('error_code')
                attempt.error_message = gateway_response.get('message')
                attempt.gateway_response = gateway_response
                attempt.save()
                
                # Update order status
                order.status = 'canceled'
                order.save()
                
                logger.warning(f"Payment failed: {payment.id} for Order #{order.id} - {gateway_response.get('message')}")
                
                return Response({
                    'success': False,
                    'message': f"Payment failed: {gateway_response.get('message')}",
                    'payment': PaymentSerializer(payment).data,
                    'error_code': gateway_response.get('error_code')
                }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Payment processing error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class PaymentListView(generics.ListAPIView):
    serializer_class = PaymentListSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role == 'admin':
            return Payment.objects.all()
        else:
            return Payment.objects.filter(user=user)
    
    @extend_schema(
        summary="List User Payments",
        description="Get paginated list of user's payments",
        tags=["Payments"]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class PaymentDetailView(generics.RetrieveAPIView):
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role == 'admin':
            return Payment.objects.all()
        else:
            return Payment.objects.filter(user=user)
    
    @extend_schema(
        summary="Get Payment Details",
        description="Get detailed information about a specific payment",
        tags=["Payments"]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(
    summary="Retry Failed Payment",
    description="Retry a failed payment with same or new card details",
    tags=["Payments"]
)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def retry_payment(request, payment_id):
    try:
        payment = get_object_or_404(Payment, id=payment_id, user=request.user)
        
        if payment.status != 'failed':
            return Response({
                'success': False,
                'message': 'Can only retry failed payments'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Validate new payment data
        serializer = PaymentCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Invalid payment data',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        with transaction.atomic():
            # Update payment with new card details
            card_number = serializer.validated_data['card_number']
            card_hash = hashlib.sha256(card_number.encode()).hexdigest()
            card_last_four = card_number[-4:]
            
            payment.card_number_hash = card_hash
            payment.card_last_four = card_last_four
            payment.status = 'processing'
            payment.save()
            
            # Create new payment attempt
            attempt_number = payment.attempts.count() + 1
            attempt = PaymentAttempt.objects.create(
                payment=payment,
                attempt_number=attempt_number,
                status='processing'
            )
            
            # Process payment through fake gateway
            gateway_data = {
                'payment_method': payment.payment_method,
                'amount': payment.amount,
                'card_number': card_number,
                'cardholder_name': serializer.validated_data['cardholder_name']
            }
            
            gateway_response = PaymentGateway.process_payment(gateway_data)
            
            # Update payment and attempt based on gateway response
            if gateway_response['success']:
                payment.status = 'success'
                payment.transaction_id = gateway_response['transaction_id']
                payment.processed_at = datetime.now()
                payment.gateway_response = gateway_response
                payment.save()
                
                attempt.status = 'success'
                attempt.gateway_response = gateway_response
                attempt.save()
                
                # Update order status
                payment.order.status = 'paid'
                payment.order.save()
                
                logger.info(f"Payment retry successful: {payment.id}")
                
                return Response({
                    'success': True,
                    'message': 'Payment processed successfully',
                    'payment': PaymentSerializer(payment).data
                }, status=status.HTTP_200_OK)
                
            else:
                payment.status = 'failed'
                payment.gateway_response = gateway_response
                payment.save()
                
                attempt.status = 'failed'
                attempt.error_code = gateway_response.get('error_code')
                attempt.error_message = gateway_response.get('message')
                attempt.gateway_response = gateway_response
                attempt.save()
                
                logger.warning(f"Payment retry failed: {payment.id} - {gateway_response.get('message')}")
                
                return Response({
                    'success': False,
                    'message': f"Payment failed: {gateway_response.get('message')}",
                    'payment': PaymentSerializer(payment).data,
                    'error_code': gateway_response.get('error_code')
                }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Payment retry error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Refund endpoints
@extend_schema(
    summary="Request Refund",
    description="Request a refund for a successful payment",
    tags=["Refunds"]
)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def request_refund(request, payment_id):
    try:
        payment = get_object_or_404(Payment, id=payment_id)
        
        # Check permissions
        if payment.user != request.user and request.user.role != 'admin':
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Check if payment is eligible for refund
        if payment.status != 'success':
            return Response({
                'success': False,
                'message': 'Can only refund successful payments'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = RefundCreateSerializer(
            data=request.data,
            context={'payment': payment, 'request': request}
        )
        
        if serializer.is_valid():
            refund = serializer.save()
            
            # Auto-approve refunds for simulation (in real world, this would need approval)
            refund.status = 'completed'
            refund.refund_transaction_id = f"REF_{datetime.now().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"
            refund.processed_at = datetime.now()
            refund.save()
            
            logger.info(f"Refund processed: {refund.id} for Payment {payment.id}")
            
            return Response({
                'success': True,
                'message': 'Refund processed successfully',
                'refund': RefundSerializer(refund).data
            }, status=status.HTTP_201_CREATED)
        
        return Response({
            'success': False,
            'message': 'Invalid refund data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Refund request error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)