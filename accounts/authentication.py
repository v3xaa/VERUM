from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication


def check_company(user):
    if user.company_id and user.company.is_blocked:
        raise AuthenticationFailed("Компанію заблоковано.")
    return user


class CompanyJWTAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        return check_company(super().get_user(validated_token))
