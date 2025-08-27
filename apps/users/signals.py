from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
import logging

User = get_user_model()
logger = logging.getLogger('apps.users')


@receiver(post_save, sender=User)
def user_created(sender, instance, created, **kwargs):
    """Log user creation and send welcome notification"""
    if created:
        logger.info(f"New user created: {instance.username} ({instance.role})")
        # Here you could add welcome email functionality