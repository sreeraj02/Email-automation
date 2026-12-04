from django.conf import settings
from django.db import models


class LoginNotification(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="login_notifications",
    )
    email = models.EmailField()
    message = models.TextField()
    scheduled_at = models.DateTimeField()
    is_sent = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        status = "sent" if self.is_sent else "pending"
        return f"LoginNotification({self.user}, {self.email}, {status})"
