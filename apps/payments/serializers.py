from rest_framework import serializers
from django.core.validators import RegexValidator
from .models import Payment, PaymentAttempt, Refund
from apps.orders.models import Order
import hashlib


class PaymentCreateSerializer(serializers.Serializer):
    """Serializer for creating a payment"""
    card_number = serializers.CharField(
        validators=[RegexValidator(
            regex=r'^\d{16}$',
            message='Card number must be 16 digits'
        )],
        write_only=True
    )
    expiry_month = serializers.CharField(
        validators=[RegexValidator(
            regex=r'^(0[1-9]|1[0-2])$',
            message='Month must be 01-12'
        )],
        write_only=True
    )
    expiry_year = serializers.CharField(
        validators=[RegexValidator(
            regex=r'^20\d{2}$',
            message='Year must be in format 20XX'
        )],
        write_only=True
    )
    cvv = serializers.CharField(
        validators=[RegexValidator(
            regex=r'^\d{3,4}$',
            message='CVV must be 3 or 4 digits'
        )],
        write_only=True
    )
    cardholder_name = serializers.CharField(max_length=100, write_only=True)
    payment_method = serializers.ChoiceField(
        choices=['payme', 'click', 'card'],
        default='card'
    )
    
    def validate_card_number(self, value):
        """Basic Luhn algorithm validation"""
        def luhn_check(card_number):
            total = 0
            reverse_digits = card_number[::-1]
            
            for i, digit in enumerate(reverse_digits):
                n = int(digit)
                if i % 2 == 1:
                    n *= 2
                    if n > 9:
                        n = n // 10 + n % 10
                total += n
            
            return total % 10 == 0
        
        if not luhn_check(value):
            raise serializers.ValidationError("Invalid card number")
        
        return value
    
    def validate(self, attrs):
        # Check if expiry date is valid
        month = int(attrs['expiry_month'])
        year = int(attrs['expiry_year'])
        
        from datetime import datetime
        current_date = datetime.now()
        
        if year < current_date.year or (year == current_date.year and month < current_date.month):
            raise serializers.ValidationError("Card has expired")
        
        return attrs


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for payment details"""
    order_id = serializers.IntegerField(source='order.id', read_only=True)
    user_username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'order_id', 'user_username', 'amount', 
            'payment_method', 'status', 'transaction_id',
            'card_last_four', 'created_at', 'processed_at'
        ]
        read_only_fields = ['id', 'created_at', 'processed_at']


class PaymentListSerializer(serializers.ModelSerializer):
    """Simplified serializer for payment lists"""
    order_title = serializers.CharField(source='order.title', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'order_title', 'amount', 'payment_method', 
            'status', 'created_at'
        ]


class RefundCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating refund requests"""
    class Meta:
        model = Refund
        fields = ['amount', 'reason']
    
    def validate_amount(self, value):
        payment = self.context['payment']
        
        # Check if refund amount doesn't exceed payment amount
        total_refunded = sum(r.amount for r in payment.refunds.filter(status='completed'))
        
        if value + total_refunded > payment.amount:
            raise serializers.ValidationError("Refund amount exceeds available balance")
        
        return value
    
    def create(self, validated_data):
        validated_data['payment'] = self.context['payment']
        validated_data['requested_by'] = self.context['request'].user
        return super().create(validated_data)


class RefundSerializer(serializers.ModelSerializer):
    """Serializer for refund details"""
    requested_by_username = serializers.CharField(source='requested_by.username', read_only=True)
    payment_id = serializers.UUIDField(source='payment.id', read_only=True)
    
    class Meta:
        model = Refund
        fields = [
            'id', 'payment_id', 'amount', 'reason', 'status',
            'requested_by_username', 'refund_transaction_id',
            'created_at', 'processed_at'
        ]