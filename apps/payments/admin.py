from django.contrib import admin
from .models import Payment, PaymentAttempt, Refund


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'order', 'user', 'amount', 'payment_method', 
        'status', 'transaction_id', 'created_at'
    ]
    list_filter = [
        'status', 'payment_method', 'created_at', 'processed_at'
    ]
    search_fields = ['transaction_id', 'user__username', 'order__title']
    readonly_fields = [
        'id', 'created_at', 'updated_at', 'processed_at',
        'card_number_hash', 'gateway_response'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('order', 'user', 'amount', 'payment_method', 'status')
        }),
        ('Transaction Details', {
            'fields': ('transaction_id', 'gateway_response')
        }),
        ('Card Information', {
            'fields': ('card_last_four', 'card_number_hash'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'processed_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'payment', 'attempt_number', 'status', 
        'error_code', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['payment__transaction_id', 'error_code']
    readonly_fields = ['created_at', 'gateway_response']


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'payment', 'amount', 'status', 
        'requested_by', 'created_at'
    ]
    list_filter = ['status', 'created_at']
    search_fields = ['payment__transaction_id', 'refund_transaction_id']
    readonly_fields = ['created_at', 'processed_at', 'gateway_response']