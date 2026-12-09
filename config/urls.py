from django.contrib import admin
from django.urls import path, include


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("companies.urls")),
    path("", include("campaigns.urls")),
    path("", include("analytics.urls")),
    path("", include("academy.urls")),
    path("", include("training.urls")),
    path("", include("url_checker.urls")),
]