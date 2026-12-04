from django.urls import path

from .views import LoginNotificationListView, LoginView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path(
        "login-notifications/",
        LoginNotificationListView.as_view(),
        name="login-notifications",
    ),
]
