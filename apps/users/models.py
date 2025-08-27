from django.contrib.auth.models import AbstractUser
from django.db import models
from django.core.exceptions import ValidationError


class CustomUser(AbstractUser):
    ROLE_CHOICES = [
        ('client', 'Client'),
        ('worker', 'Worker'),
        ('admin', 'Admin'),
    ]
    
    GENDER_CHOICES = [
        ('male', 'Male'),
        ('female', 'Female'),
    ]
    
    SPECIALTY_CHOICES = [
        ('cleaning', 'Cleaning Services'),
        ('plumbing', 'Plumbing'),
        ('electrical', 'Electrical Work'),
        ('painting', 'Painting'),
        ('carpentry', 'Carpentry'),
        ('gardening', 'Gardening'),
        ('appliance_repair', 'Appliance Repair'),
        ('handyman', 'General Handyman'),
    ]
    
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='client')
    specialty = models.CharField(
        max_length=20, 
        choices=SPECIALTY_CHOICES, 
        null=True, 
        blank=True,
        help_text="Required for workers"
    )
    gender = models.CharField(
        max_length=10, 
        choices=GENDER_CHOICES, 
        null=True, 
        blank=True,
        help_text="Required for workers"
    )
    phone_number = models.CharField(max_length=15, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']
    
    class Meta:
        db_table = 'custom_users'
        indexes = [
            models.Index(fields=['role']),
            models.Index(fields=['specialty']),
            models.Index(fields=['created_at']),
        ]
    
    def clean(self):
        """Validate that workers have specialty and gender"""
        if self.role == 'worker':
            if not self.specialty:
                raise ValidationError({'specialty': 'Specialty is required for workers.'})
            if not self.gender:
                raise ValidationError({'gender': 'Gender is required for workers.'})
    
    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.username} ({self.role})"