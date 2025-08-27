from django.db import models
from django.contrib.auth import get_user_model
from decimal import Decimal

User = get_user_model()


class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('canceled', 'Canceled'),
        ('accepted', 'Accepted'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
    ]
    
    SERVICE_TYPES = [
        ('cleaning', 'House Cleaning'),
        ('plumbing', 'Plumbing Services'),
        ('electrical', 'Electrical Work'),
        ('painting', 'Painting Services'),
        ('carpentry', 'Carpentry Work'),
        ('gardening', 'Gardening Services'),
        ('appliance_repair', 'Appliance Repair'),
        ('handyman', 'General Handyman'),
    ]
    
    client = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='client_orders'
    )
    worker = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='worker_orders'
    )
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPES)
    title = models.CharField(max_length=200)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    
    # Location and timing
    address = models.TextField()
    city = models.CharField(max_length=100)
    preferred_date = models.DateField(null=True, blank=True)
    preferred_time = models.TimeField(null=True, blank=True)
    estimated_duration = models.PositiveIntegerField(help_text="Estimated duration in hours")
    
    # Preferences
    preferred_gender = models.CharField(
        max_length=10, 
        choices=User.GENDER_CHOICES, 
        null=True, 
        blank=True
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Additional fields
    notes = models.TextField(blank=True)
    urgency = models.CharField(
        max_length=10,
        choices=[
            ('low', 'Low'),
            ('medium', 'Medium'),
            ('high', 'High'),
            ('urgent', 'Urgent'),
        ],
        default='medium'
    )
    
    class Meta:
        db_table = 'orders'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['client']),
            models.Index(fields=['worker']),
            models.Index(fields=['service_type']),
            models.Index(fields=['status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['preferred_date']),
        ]
    
    def __str__(self):
        return f"Order #{self.id} - {self.service_type} by {self.client.username}"
    
    def calculate_dynamic_price(self):
        """Calculate dynamic price based on service type, duration, and urgency"""
        base_prices = {
            'cleaning': Decimal('25.00'),
            'plumbing': Decimal('40.00'),
            'electrical': Decimal('45.00'),
            'painting': Decimal('30.00'),
            'carpentry': Decimal('35.00'),
            'gardening': Decimal('20.00'),
            'appliance_repair': Decimal('50.00'),
            'handyman': Decimal('30.00'),
        }
        
        base_price = base_prices.get(self.service_type, Decimal('30.00'))
        duration_multiplier = Decimal(str(self.estimated_duration))
        
        # Urgency multipliers
        urgency_multipliers = {
            'low': Decimal('0.9'),
            'medium': Decimal('1.0'),
            'high': Decimal('1.2'),
            'urgent': Decimal('1.5'),
        }
        
        urgency_multiplier = urgency_multipliers.get(self.urgency, Decimal('1.0'))
        
        total_price = base_price * duration_multiplier * urgency_multiplier
        return round(total_price, 2)
    
    def save(self, *args, **kwargs):
        if not self.price:
            self.price = self.calculate_dynamic_price()
        super().save(*args, **kwargs)


class OrderMessage(models.Model):
    """Messages between client and worker for a specific order"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'order_messages'
        ordering = ['created_at']
    
    def __str__(self):
        return f"Message from {self.sender.username} for Order #{self.order.id}"


class OrderRating(models.Model):
    """Rating system for completed orders"""
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='rating')
    rated_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='given_ratings')
    rated_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_ratings')
    rating = models.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])  # 1-5 stars
    review = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'order_ratings'
        unique_together = ['order', 'rated_by']
    
    def __str__(self):
        return f"{self.rating} stars for Order #{self.order.id}"