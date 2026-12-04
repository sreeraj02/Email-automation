from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import LoginNotification
from .tasks import send_login_notification

User = get_user_model()


class LoginNotificationAPITests(APITestCase):
    def setUp(self):
        self.register_url = reverse("register")
        self.login_url = reverse("login")
        self.list_url = reverse("login-notifications")
        self.user_a = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="StrongPassword123!",
        )
        self.user_b = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="StrongPassword123!",
        )

    def test_register_creates_user_and_token(self):
        response = self.client.post(
            self.register_url,
            {
                "username": "charlie",
                "email": "charlie@example.com",
                "password": "StrongPassword123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", response.data)
        self.assertTrue(User.objects.filter(username="charlie", email="charlie@example.com").exists())

    @override_settings(LOGIN_NOTIFICATION_COUNTDOWN=3600)
    @patch("notifications.views.send_login_notification.apply_async")
    def test_login_schedules_notification_immediately(self, mock_apply_async):
        before = timezone.now()
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.login_url,
                {"username": "alice", "password": "StrongPassword123!"},
                format="json",
            )
        after = timezone.now()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["message"], "Login successful")
        self.assertEqual(response.data["notification"], "Email scheduled after 1 hour")
        self.assertIn("token", response.data)

        notification = LoginNotification.objects.get(user=self.user_a)
        self.assertEqual(notification.email, "alice@example.com")
        self.assertFalse(notification.is_sent)
        self.assertGreaterEqual(notification.scheduled_at, before + timedelta(seconds=3599))
        self.assertLessEqual(notification.scheduled_at, after + timedelta(seconds=3601))

        mock_apply_async.assert_called_once_with(args=[notification.id], countdown=3600)

    def test_login_invalid_credentials_rejected(self):
        response = self.client.post(
            self.login_url,
            {"username": "alice", "password": "WrongPassword!"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(LoginNotification.objects.count(), 0)

    def test_notifications_list_requires_auth_and_isolates_users(self):
        unauth_response = self.client.get(self.list_url)
        self.assertIn(
            unauth_response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        LoginNotification.objects.create(
            user=self.user_a,
            email=self.user_a.email,
            message="Alice login notice",
            scheduled_at=timezone.now() + timedelta(hours=1),
        )
        LoginNotification.objects.create(
            user=self.user_b,
            email=self.user_b.email,
            message="Bob login notice",
            scheduled_at=timezone.now() + timedelta(hours=1),
        )

        self.client.force_authenticate(user=self.user_a)
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["email"], "alice@example.com")
        self.assertEqual(response.data[0]["message"], "Alice login notice")
        self.assertFalse(response.data[0]["is_sent"])


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SendLoginNotificationTaskTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="StrongPassword123!",
        )
        self.notification = LoginNotification.objects.create(
            user=self.user,
            email=self.user.email,
            message="You logged in 1 hour ago.",
            scheduled_at=timezone.now() + timedelta(hours=1),
        )

    def test_task_sends_email_once_and_prevents_duplicates(self):
        result = send_login_notification(self.notification.id)
        self.assertEqual(result, f"notification {self.notification.id} sent")

        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_sent)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["alice@example.com"])
        self.assertEqual(mail.outbox[0].body, "You logged in 1 hour ago.")

        second_result = send_login_notification(self.notification.id)
        self.assertEqual(second_result, f"notification {self.notification.id} already sent")
        self.assertEqual(len(mail.outbox), 1)

    @patch("notifications.tasks.send_mail", side_effect=RuntimeError("SMTP down"))
    def test_task_records_error_and_retries_on_failure(self, mock_send_mail):
        with self.assertLogs("notifications.tasks", level="ERROR"):
            with self.assertRaises(RuntimeError):
                send_login_notification.apply(args=[self.notification.id]).get()

        self.assertEqual(mock_send_mail.call_count, 4)
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_sent)
        self.assertIn("SMTP down", self.notification.error_message)

    def test_task_handles_missing_notification(self):
        result = send_login_notification(999999)
        self.assertEqual(result, "notification 999999 not found")
