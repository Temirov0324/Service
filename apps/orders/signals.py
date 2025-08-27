from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from .models import Order
import logging

logger = logging.getLogger('apps.orders')


@receiver(post_save, sender=Order)
def order_created(sender, instance, created, **kwargs):
    """Log order creation and handle post-creation tasks"""
    if created:
        logger.info(f"New order created: #{instance.id} - {instance.service_type} by {instance.client.username}")


@receiver(pre_save, sender=Order)
def order_status_changed(sender, instance, **kwargs):
    """Log order status changes"""
    if instance.pk:
        try:
            old_instance = Order.objects.get(pk=instance.pk)
            if old_instance.status != instance.status:
                logger.info(f"Order #{instance.id} status changed: {old_instance.status} -> {instance.status}")
        except Order.DoesNotExist:
            pass