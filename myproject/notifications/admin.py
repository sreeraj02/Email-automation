from django.contrib import admin

from .models import LoginNotification


@admin.register(LoginNotification)
class LoginNotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "email", "scheduled_at", "is_sent", "created_at")
    list_filter = ("is_sent", "created_at")
    search_fields = ("user__username", "email")
    readonly_fields = ("created_at",)
