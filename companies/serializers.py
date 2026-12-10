from django.db import IntegrityError, transaction
from rest_framework import serializers

from accounts.models import User
from accounts.serializers import check_password


class EmployeeSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(write_only=True, required=False, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("id", "first_name", "last_name", "email", "position", "password", "is_demo")
        read_only_fields = ("is_demo",)

    def validate(self, attrs):
        current = self.instance
        email = attrs.get("email", current.email if current else "")
        users = User.objects.filter(username__iexact=email)
        if current:
            users = users.exclude(pk=current.pk)
        if users.exists():
            raise serializers.ValidationError({"email": "Адреса вже використовується."})
        if current is None and "password" not in attrs:
            raise serializers.ValidationError({"password": "Вкажіть пароль."})
        if "password" in attrs:
            candidate = User(
                username=email, email=email,
                first_name=attrs.get("first_name", current.first_name if current else ""),
                last_name=attrs.get("last_name", current.last_name if current else ""),
            )
            check_password(attrs["password"], candidate)
        return attrs

    def save_employee(self, user, attrs):
        password = attrs.pop("password", None)
        updated_fields = set(attrs)
        for field, value in attrs.items():
            setattr(user, field, value)
        if user.username != user.email:
            user.username = user.email
            updated_fields.add("username")
        if password is not None:
            user.set_password(password)
            updated_fields.add("password")
        try:
            with transaction.atomic():
                if user.pk is None:
                    user.save()
                elif updated_fields:
                    user.save(update_fields=updated_fields)
        except IntegrityError:
            raise serializers.ValidationError({"email": "Адреса вже використовується."})
        return user

    def create(self, validated_data):
        return self.save_employee(
            User(company=self.context["request"].user.company, role="employee"), validated_data
        )

    def update(self, instance, validated_data):
        if instance.is_demo and (
            "password" in validated_data
            or validated_data.get("email", instance.email) != instance.email
        ):
            raise serializers.ValidationError("Адреса й пароль демо-акаунта фіксовані.")
        return self.save_employee(instance, validated_data)


class GenerateDemoSerializer(serializers.Serializer):
    count = serializers.IntegerField(min_value=1, max_value=20)
