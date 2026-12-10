from django.urls import path
from accounts.pages import PartATemplateView

from .views import LoginView, MeView, RefreshView, RegisterView

urlpatterns = [
    path("api/auth/register-company/", RegisterView.as_view()),
    path("api/auth/login/", LoginView.as_view()),
    path("api/auth/refresh/", RefreshView.as_view()),
    path("api/auth/me/", MeView.as_view()),
    path("login/", PartATemplateView.as_view(template_name="a/login.html")),
    path("register/", PartATemplateView.as_view(template_name="a/register.html")),
]
