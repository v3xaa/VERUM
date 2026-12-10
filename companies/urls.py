from django.urls import path
from accounts.pages import PartATemplateView

from .views import EmployeeDetailView, EmployeeListView, GenerateDemoView

urlpatterns = [
    path("api/employees/", EmployeeListView.as_view()),
    path("api/employees/generate-demo/", GenerateDemoView.as_view()),
    path("api/employees/<int:pk>/", EmployeeDetailView.as_view()),
    path("employees/", PartATemplateView.as_view(template_name="a/employees.html")),
    path("dashboard/", PartATemplateView.as_view(template_name="a/dashboard.html")),
]
