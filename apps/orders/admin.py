from django.contrib import admin
from .models import Order, OrderMessage, OrderRating


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'service_type', 'client', 'worker', 'status', 
        'price', 'city', 'urgency', 'created_at'
    ]
    list_filter = [
        'status', 'service_type', 'urgency', 'preferred_gender',
        'created_at'
    ]
    search_fields = ['title', 'description', 'client__username', 'worker__username']
    readonly_fields = ['created_at', 'updated_at', 'accepted_at', 'completed_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('client', 'worker', 'service_type', 'title', 'description', 'status')
        }),
        ('Location & Timing', {
            'fields': ('address', 'city', 'preferred_date', 'preferred_time', 'estimated_duration')
        }),
        ('Preferences', {
            'fields': ('preferred_gender', 'urgency', 'notes')
        }),
        ('Pricing', {
            'fields': ('price',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'accepted_at', 'completed_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(OrderMessage)
class OrderMessageAdmin(admin.ModelAdmin):
    list_display = ['id', 'order', 'sender', 'is_read', 'created_at']
    list_filter = ['is_read', 'created_at']
    search_fields = ['message', 'sender__username']
    readonly_fields = ['created_at']


@admin.register(OrderRating)
class OrderRatingAdmin(admin.ModelAdmin):
    list_display = ['id', 'order', 'rated_by', 'rated_user', 'rating', 'created_at']
    list_filter = ['rating', 'created_at']
    search_fields = ['review', 'rated_by__username', 'rated_user__username']
    readonly_fields = ['created_at']