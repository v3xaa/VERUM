from rest_framework.permissions import BasePermission


class IsCompanyAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user

        return bool(
            user.is_authenticated
            and user.role == "company_admin"
            and user.company_id
            and not user.company.is_blocked
        )


class IsEmployee(BasePermission):
    def has_permission(self, request, view):
        user = request.user

        return bool(
            user.is_authenticated
            and user.role == "employee"
            and user.company_id
            and not user.company.is_blocked
        )


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        user = request.user

        return bool(
            user.is_authenticated
            and user.role == "platform_admin"
            and user.is_staff
            and user.is_superuser
        )