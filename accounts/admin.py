from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class VerumUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("VERUM", {"fields": ("role", "company", "position", "points", "is_demo")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("VERUM", {"fields": ("email", "role", "company", "position", "is_demo")}),
    )
