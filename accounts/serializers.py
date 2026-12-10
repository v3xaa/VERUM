from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from companies.models import Company
from .authentication import CompanyJWTAuthentication, check_company
from .models import User


def check_password(password, user):
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({"password": error.messages})


class UserSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", default=None)

    class Meta:
        model = User
        fields = ("id", "username", "role", "company_id", "company_name", "points")


class LoginSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        data = super().validate(attrs)
        check_company(self.user)
        data["user"] = UserSerializer(self.user).data
        return data


class RefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        CompanyJWTAuthentication().get_user(RefreshToken(attrs["refresh"]))
        return super().validate(attrs)


class RegisterSerializer(serializers.Serializer):
    company_name = serializers.CharField(max_length=150)
    username = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def create(self, validated_data):
        name = validated_data["company_name"]
        email = validated_data["email"]
        username = validated_data.get("username", email)
        user = User(username=username, email=email, role="company_admin")
        try:
            user.full_clean(exclude=["password"])
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.message_dict)
        check_password(validated_data["password"], user)
        try:
            with transaction.atomic():
                user.company = Company.objects.create(name=name)
                user.set_password(validated_data["password"])
                user.save()
        except IntegrityError:
            raise serializers.ValidationError("Компанія або ім’я користувача вже існує.")
        return user
