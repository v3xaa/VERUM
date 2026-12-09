from django.db import models


class Company(models.Model):
    name = models.CharField(max_length=150, unique=True)
    is_blocked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name