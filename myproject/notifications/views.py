from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import LoginNotification
from .serializers import (
    LoginNotificationSerializer,
    LoginSerializer,
    RegisterSerializer,
)
from .tasks import send_login_notification


class RegisterView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {
                "message": "User registered successfully",
                "username": user.username,
                "email": user.email,
                "token": token.key,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):

    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        now = timezone.now()
        countdown = settings.LOGIN_NOTIFICATION_COUNTDOWN
        scheduled_at = now + timedelta(seconds=countdown)
        formatted_time = timezone.localtime(now).strftime("%B %d, %Y at %I:%M %p %Z")
        message = (
            f"Hi {user.username},\n\n"
            f"We're letting you know that a login to your account was detected.\n\n"
            f"Login Details:\n"
            f"  - Account: {user.username} ({user.email})\n"
            f"  - Time: {formatted_time}\n\n"
            f"If this was you, you can safely ignore this message.\n"
            f"If you did not sign in, please reset your password and secure your account immediately.\n\n"
            f"Best regards,\n"
            f"Account Security Team"
        )

        with transaction.atomic():
            login(request, user)
            token, _ = Token.objects.get_or_create(user=user)
            notification = LoginNotification.objects.create(
                user=user,
                email=user.email,
                message=message,
                scheduled_at=scheduled_at,
            )
            transaction.on_commit(
                lambda: send_login_notification.apply_async(
                    args=[notification.id],
                    countdown=countdown,
                )
            )

        return Response(
            {
                "message": "Login successful",
                "notification": "Email scheduled after 1 hour",
                "token": token.key,
            },
            status=status.HTTP_200_OK,
        )


class LoginNotificationListView(generics.ListAPIView):

    permission_classes = [IsAuthenticated]
    serializer_class = LoginNotificationSerializer

    def get_queryset(self):
        return LoginNotification.objects.filter(user=self.request.user)
