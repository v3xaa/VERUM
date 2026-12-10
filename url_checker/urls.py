from django.urls import path

from . import page_views, views


urlpatterns = [
    path("url-checker/", page_views.url_checker_page, name="url-checker"),
    path("api/url-check/", views.UrlCheckView.as_view(), name="api-url-check"),
]
