from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = [
        ("employee", "Employee"),
        ("company_admin", "Company Admin"),
        ("platform_admin", "Platform Admin"),
    ]

    email = models.EmailField(blank=False)

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default="employee",
    )

    company = models.ForeignKey(
        "companies.Company",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="members",
    )

    position = models.CharField(max_length=100, blank=True)
    points = models.PositiveIntegerField(default=0)
    is_demo = models.BooleanField(default=False)