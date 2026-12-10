from django.urls import path
from accounts.pages import PartATemplateView

from .views import EmployeeAnalyticsView, OverviewView

urlpatterns = [
    path("api/analytics/overview/", OverviewView.as_view()),
    path("api/analytics/employees/", EmployeeAnalyticsView.as_view()),
    path("analytics/", PartATemplateView.as_view(template_name="a/analytics.html")),
]
