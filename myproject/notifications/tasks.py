import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from .models import LoginNotification

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_login_notification(self, notification_id: int) -> str:
    
    try:
        notification = LoginNotification.objects.get(id=notification_id)
    except LoginNotification.DoesNotExist:
        logger.warning("LoginNotification %s does not exist; skipping.", notification_id)
        return f"notification {notification_id} not found"

    if notification.is_sent:
        logger.info("LoginNotification %s already sent; skipping duplicate.", notification_id)
        return f"notification {notification_id} already sent"

    if not notification.email:
        error = "Recipient email address is empty."
        logger.error("LoginNotification %s failed: %s", notification_id, error)
        notification.error_message = error
        notification.save(update_fields=["error_message"])
        return f"notification {notification_id} missing email"

    try:
        send_mail(
            subject="Login Confirmation: Recent Sign-In to Your Account",
            message=notification.message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.email],
            fail_silently=False,
        )
    except Exception as exc:
        logger.exception("Failed to send LoginNotification %s", notification_id)
        notification.error_message = str(exc)
        notification.save(update_fields=["error_message"])
        raise self.retry(exc=exc)

    notification.is_sent = True
    notification.error_message = ""
    notification.save(update_fields=["is_sent", "error_message"])
    logger.info("Successfully sent LoginNotification %s to %s", notification_id, notification.email)
    return f"notification {notification_id} sent"
