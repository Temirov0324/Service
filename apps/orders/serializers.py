from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Order, OrderMessage, OrderRating

User = get_user_model()


class OrderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = [
            'service_type', 'title', 'description', 'address', 'city',
            'preferred_date', 'preferred_time', 'estimated_duration',
            'preferred_gender', 'notes', 'urgency'
        ]
    
    def validate_estimated_duration(self, value):
        if value <= 0:
            raise serializers.ValidationError("Duration must be positive.")
        if value > 24:
            raise serializers.ValidationError("Duration cannot exceed 24 hours.")
        return value
    
    def create(self, validated_data):
        validated_data['client'] = self.context['request'].user
        order = Order.objects.create(**validated_data)
        return order


class UserBasicSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'specialty', 'gender']


class OrderListSerializer(serializers.ModelSerializer):
    client = UserBasicSerializer(read_only=True)
    worker = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id', 'service_type', 'title', 'price', 'status', 'urgency',
            'client', 'worker', 'preferred_date', 'created_at', 'city'
        ]


class OrderDetailSerializer(serializers.ModelSerializer):
    client = UserBasicSerializer(read_only=True)
    worker = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id', 'service_type', 'title', 'description', 'price', 'status',
            'client', 'worker', 'address', 'city', 'preferred_date',
            'preferred_time', 'estimated_duration', 'preferred_gender',
            'notes', 'urgency', 'created_at', 'updated_at', 'accepted_at',
            'completed_at'
        ]


class OrderStatusUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ['status']
    
    def validate_status(self, value):
        valid_transitions = {
            'pending': ['paid', 'canceled'],
            'paid': ['accepted', 'canceled'],
            'accepted': ['in_progress', 'canceled'],
            'in_progress': ['completed', 'canceled'],
            'completed': [],
            'canceled': []
        }
        
        current_status = self.instance.status if self.instance else 'pending'
        
        if value not in valid_transitions.get(current_status, []):
            raise serializers.ValidationError(
                f"Cannot change status from {current_status} to {value}"
            )
        
        return value


class OrderAcceptSerializer(serializers.Serializer):
    """Serializer for worker accepting an order"""
    def validate(self, attrs):
        order = self.instance
        user = self.context['request'].user
        
        if order.status != 'paid':
            raise serializers.ValidationError("Only paid orders can be accepted.")
        
        if user.role != 'worker':
            raise serializers.ValidationError("Only workers can accept orders.")
        
        # Check if worker matches order preferences
        if order.preferred_gender and order.preferred_gender != user.gender:
            raise serializers.ValidationError("Gender preference not matched.")
        
        if order.service_type != user.specialty:
            raise serializers.ValidationError("Specialty mismatch.")
        
        return attrs


class OrderMessageSerializer(serializers.ModelSerializer):
    sender = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = OrderMessage
        fields = ['id', 'message', 'sender', 'is_read', 'created_at']
        read_only_fields = ['sender', 'created_at']


class OrderMessageCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderMessage
        fields = ['message']
    
    def create(self, validated_data):
        validated_data['sender'] = self.context['request'].user
        validated_data['order'] = self.context['order']
        return super().create(validated_data)


class OrderRatingSerializer(serializers.ModelSerializer):
    rated_by = UserBasicSerializer(read_only=True)
    rated_user = UserBasicSerializer(read_only=True)
    
    class Meta:
        model = OrderRating
        fields = ['id', 'rating', 'review', 'rated_by', 'rated_user', 'created_at']
        read_only_fields = ['rated_by', 'rated_user', 'created_at']


class OrderRatingCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderRating
        fields = ['rating', 'review']
    
    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value
    
    def create(self, validated_data):
        order = self.context['order']
        user = self.context['request'].user
        
        # Determine who to rate
        if user == order.client:
            rated_user = order.worker
        elif user == order.worker:
            rated_user = order.client
        else:
            raise serializers.ValidationError("You can only rate orders you're involved in.")
        
        validated_data['order'] = order
        validated_data['rated_by'] = user
        validated_data['rated_user'] = rated_user
        
        return super().create(validated_data)