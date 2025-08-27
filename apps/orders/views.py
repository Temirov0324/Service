import logging
from datetime import datetime
from rest_framework import generics, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.shortcuts import get_object_or_404
from django.db.models import Q
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from drf_spectacular.utils import extend_schema, OpenApiParameter

from .models import Order, OrderMessage, OrderRating
from .serializers import (
    OrderCreateSerializer, OrderListSerializer, OrderDetailSerializer,
    OrderStatusUpdateSerializer, OrderAcceptSerializer,
    OrderMessageSerializer, OrderMessageCreateSerializer,
    OrderRatingSerializer, OrderRatingCreateSerializer
)
from apps.users.permissions import IsClient, IsWorker

logger = logging.getLogger('apps.orders')
channel_layer = get_channel_layer()


class OrderCreateView(generics.CreateAPIView):
    serializer_class = OrderCreateSerializer
    permission_classes = [IsClient]
    
    @extend_schema(
        summary="Create New Order",
        description="Create a new service order (clients only)",
        tags=["Orders"]
    )
    def post(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            if serializer.is_valid():
                order = serializer.save()
                
                # Send WebSocket notification to matching workers
                self.notify_workers(order)
                
                logger.info(f"New order created: #{order.id} by {request.user.username}")
                
                return Response({
                    'success': True,
                    'message': 'Order created successfully',
                    'order': OrderDetailSerializer(order).data
                }, status=status.HTTP_201_CREATED)
            
            return Response({
                'success': False,
                'message': 'Invalid data',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
            
        except Exception as e:
            logger.error(f"Order creation error: {str(e)}")
            return Response({
                'success': False,
                'message': 'Internal server error'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def notify_workers(self, order):
        """Send WebSocket notification to matching workers"""
        try:
            # Build worker group name based on specialty
            worker_group = f"specialty_{order.service_type}"
            
            # If gender preference specified, add to group name
            if order.preferred_gender:
                worker_group += f"_gender_{order.preferred_gender}"
            
            notification = {
                'type': 'new_order',
                'data': {
                    'order_id': order.id,
                    'service_type': order.service_type,
                    'title': order.title,
                    'price': str(order.price),
                    'city': order.city,
                    'urgency': order.urgency,
                    'client_info': {
                        'username': order.client.username,
                        'email': order.client.email
                    },
                    'preferred_date': order.preferred_date.isoformat() if order.preferred_date else None,
                    'preferred_time': order.preferred_time.isoformat() if order.preferred_time else None,
                }
            }
            
            async_to_sync(channel_layer.group_send)(worker_group, notification)
            
        except Exception as e:
            logger.error(f"WebSocket notification error: {str(e)}")


class OrderListView(generics.ListAPIView):
    serializer_class = OrderListSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['status', 'service_type', 'urgency']
    search_fields = ['title', 'description', 'city']
    ordering_fields = ['created_at', 'price', 'preferred_date']
    ordering = ['-created_at']
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role == 'admin':
            return Order.objects.all()
        elif user.role == 'client':
            return Order.objects.filter(client=user)
        elif user.role == 'worker':
            # Show orders that match worker's specialty and are available or assigned to them
            return Order.objects.filter(
                Q(service_type=user.specialty) & 
                (Q(status='paid') | Q(worker=user))
            )
        
        return Order.objects.none()
    
    @extend_schema(
        summary="List Orders",
        description="Get paginated list of orders based on user role",
        tags=["Orders"],
        parameters=[
            OpenApiParameter('status', str, description='Filter by order status'),
            OpenApiParameter('service_type', str, description='Filter by service type'),
            OpenApiParameter('urgency', str, description='Filter by urgency level'),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderDetailSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        
        if user.role == 'admin':
            return Order.objects.all()
        elif user.role == 'client':
            return Order.objects.filter(client=user)
        elif user.role == 'worker':
            return Order.objects.filter(
                Q(service_type=user.specialty) | Q(worker=user)
            )
        
        return Order.objects.none()
    
    @extend_schema(
        summary="Get Order Details",
        description="Get detailed information about a specific order",
        tags=["Orders"]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(
    summary="Accept Order",
    description="Worker accepts a paid order",
    tags=["Orders"]
)
@api_view(['POST'])
@permission_classes([IsWorker])
def accept_order(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id)
        
        # Check if order can be accepted by this worker
        serializer = OrderAcceptSerializer(order, context={'request': request})
        if not serializer.is_valid():
            return Response({
                'success': False,
                'message': 'Cannot accept this order',
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Update order
        order.worker = request.user
        order.status = 'accepted'
        order.accepted_at = datetime.now()
        order.save()
        
        # Send WebSocket notification to client
        try:
            client_group = f"user_{order.client.id}"
            notification = {
                'type': 'order_accepted',
                'data': {
                    'order_id': order.id,
                    'message': f'Your order has been accepted by {request.user.username}',
                    'worker_info': {
                        'username': request.user.username,
                        'email': request.user.email,
                        'specialty': request.user.specialty,
                        'gender': request.user.gender
                    }
                }
            }
            async_to_sync(channel_layer.group_send)(client_group, notification)
        except Exception as e:
            logger.error(f"WebSocket notification error: {str(e)}")
        
        logger.info(f"Order #{order.id} accepted by {request.user.username}")
        
        return Response({
            'success': True,
            'message': 'Order accepted successfully',
            'order': OrderDetailSerializer(order).data
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        logger.error(f"Accept order error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@extend_schema(
    summary="Update Order Status",
    description="Update order status (workers and clients)",
    tags=["Orders"]
)
@api_view(['PATCH'])
@permission_classes([permissions.IsAuthenticated])
def update_order_status(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id)
        
        # Check permissions
        if request.user.role == 'client' and order.client != request.user:
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        if request.user.role == 'worker' and order.worker != request.user:
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = OrderStatusUpdateSerializer(order, data=request.data, partial=True)
        if serializer.is_valid():
            new_status = serializer.validated_data['status']
            
            # Set completion time if completed
            if new_status == 'completed':
                order.completed_at = datetime.now()
            
            serializer.save()
            
            # Send WebSocket notification
            try:
                target_user = order.worker if request.user == order.client else order.client
                target_group = f"user_{target_user.id}"
                
                notification = {
                    'type': 'order_status_updated',
                    'data': {
                        'order_id': order.id,
                        'new_status': new_status,
                        'updated_by': request.user.username,
                        'message': f'Order status changed to {new_status}'
                    }
                }
                async_to_sync(channel_layer.group_send)(target_group, notification)
            except Exception as e:
                logger.error(f"WebSocket notification error: {str(e)}")
            
            logger.info(f"Order #{order.id} status updated to {new_status}")
            
            return Response({
                'success': True,
                'message': 'Order status updated successfully',
                'order': OrderDetailSerializer(order).data
            }, status=status.HTTP_200_OK)
        
        return Response({
            'success': False,
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Update order status error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Order Messages
class OrderMessageListView(generics.ListAPIView):
    serializer_class = OrderMessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        order_id = self.kwargs['order_id']
        order = get_object_or_404(Order, id=order_id)
        
        # Check if user is involved in this order
        if self.request.user not in [order.client, order.worker] and self.request.user.role != 'admin':
            return OrderMessage.objects.none()
        
        return OrderMessage.objects.filter(order=order)
    
    @extend_schema(
        summary="Get Order Messages",
        description="Get all messages for a specific order",
        tags=["Order Messages"]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


@extend_schema(
    summary="Send Order Message",
    description="Send a message for a specific order",
    tags=["Order Messages"]
)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def send_order_message(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id)
        
        # Check if user is involved in this order
        if request.user not in [order.client, order.worker]:
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = OrderMessageCreateSerializer(
            data=request.data,
            context={'request': request, 'order': order}
        )
        
        if serializer.is_valid():
            message = serializer.save()
            
            # Send WebSocket notification
            try:
                target_user = order.worker if request.user == order.client else order.client
                target_group = f"user_{target_user.id}"
                
                notification = {
                    'type': 'new_message',
                    'data': {
                        'order_id': order.id,
                        'message_id': message.id,
                        'sender': request.user.username,
                        'message': message.message,
                        'created_at': message.created_at.isoformat()
                    }
                }
                async_to_sync(channel_layer.group_send)(target_group, notification)
            except Exception as e:
                logger.error(f"WebSocket notification error: {str(e)}")
            
            return Response({
                'success': True,
                'message': 'Message sent successfully',
                'data': OrderMessageSerializer(message).data
            }, status=status.HTTP_201_CREATED)
        
        return Response({
            'success': False,
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Send message error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# Order Ratings
@extend_schema(
    summary="Rate Order",
    description="Rate a completed order",
    tags=["Order Ratings"]
)
@api_view(['POST'])
@permission_classes([permissions.IsAuthenticated])
def rate_order(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id)
        
        if order.status != 'completed':
            return Response({
                'success': False,
                'message': 'Can only rate completed orders'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # Check if user is involved in this order
        if request.user not in [order.client, order.worker]:
            return Response({
                'success': False,
                'message': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Check if already rated
        if OrderRating.objects.filter(order=order, rated_by=request.user).exists():
            return Response({
                'success': False,
                'message': 'You have already rated this order'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        serializer = OrderRatingCreateSerializer(
            data=request.data,
            context={'request': request, 'order': order}
        )
        
        if serializer.is_valid():
            rating = serializer.save()
            
            logger.info(f"Order #{order.id} rated by {request.user.username}")
            
            return Response({
                'success': True,
                'message': 'Rating submitted successfully',
                'rating': OrderRatingSerializer(rating).data
            }, status=status.HTTP_201_CREATED)
        
        return Response({
            'success': False,
            'message': 'Invalid data',
            'errors': serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)
        
    except Exception as e:
        logger.error(f"Rate order error: {str(e)}")
        return Response({
            'success': False,
            'message': 'Internal server error'
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)