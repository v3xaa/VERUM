from getpass import getpass
from pathlib import Path

from django.apps import apps
from django.contrib.auth.password_validation import validate_password
from django.core import serializers
from django.core.exceptions import ValidationError
from django.core.management import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from companies.models import Company

DEMO_COMPANY = "VERUM · вигадана компанія"
TRAINING_ADDRESS = "training-employee@test.local"
FIXTURES = (
    ("campaigns", "part_a_templates.json"),
    ("academy", "academy.json"),
    ("training", "training_emails.json"),
)


class Command(BaseCommand):
    help = "Створює вигадані акаунти й додає відсутні навчальні дані."

    def handle(self, *args, **options):
        company = Company.objects.filter(name=DEMO_COMPANY).first()
        if company and company.is_blocked:
            raise CommandError("Спочатку розблокуйте демо-компанію в Django Admin.")
        accounts = [
            self.prepare_user("company-admin@test.local", "company_admin", company, needs_password=True),
            self.prepare_user("platform-admin@test.local", "platform_admin", None, needs_password=True),
            self.prepare_user(TRAINING_ADDRESS, "employee", company, needs_password=True, is_demo=True),
        ]
        for index, name in enumerate(("Олеся", "Леся", "Данило", "Назар", "Лев"), start=1):
            accounts.append(self.prepare_user(
                f"seed-employee-{index}@test.local", "employee", company,
                first_name=name, is_demo=True,
            ))

        with transaction.atomic():
            company, _ = Company.objects.get_or_create(name=DEMO_COMPANY)
            for user in accounts:
                if user.pk is None:
                    if user.role != "platform_admin":
                        user.company = company
                    user.save()
                elif user.username == TRAINING_ADDRESS and not user.is_demo:
                    # Upgrade the existing seed account without touching its password or results.
                    user.is_demo = True
                    user.save(update_fields=["is_demo"])
            self.load_missing_fixtures()

        self.stdout.write(self.style.SUCCESS("Вигадані акаунти та навчальні дані готові."))
        self.stdout.write(f"Акаунти для входу: company-admin@test.local, platform-admin@test.local, {TRAINING_ADDRESS}.")

    def load_missing_fixtures(self):
        for app_label, filename in FIXTURES:
            fixture = Path(apps.get_app_config(app_label).path, "fixtures", filename)
            with fixture.open(encoding="utf-8") as source:
                for entry in serializers.deserialize("json", source):
                    obj = entry.object
                    if not type(obj).objects.filter(pk=obj.pk).exists():
                        obj.save_base(raw=True, force_insert=True)

    def prepare_user(self, address, role, company, *, needs_password=False, first_name="", is_demo=False):
        user = User.objects.filter(username__iexact=address).first()
        if user:
            if (
                user.username != address
                or user.email != address
                or user.role != role
                or user.company_id != (company.pk if company else None)
                or (user.is_demo != is_demo and address != TRAINING_ADDRESS)
                or user.is_staff != (role == "platform_admin")
                or user.is_superuser != (role == "platform_admin")
                or not user.is_active
                or user.has_usable_password() != needs_password
            ):
                raise CommandError(f"Акаунт {address} уже існує з іншими параметрами.")
            return user
        user = User(
            username=address, email=address, role=role, company=company,
            first_name=first_name, position="Навчальна роль" if first_name else "",
            is_demo=is_demo, is_staff=role == "platform_admin", is_superuser=role == "platform_admin",
        )
        if needs_password:
            try:
                password = getpass(f"Локальний пароль для {address}: ")
                validate_password(password, user)
            except ValidationError as error:
                raise CommandError(" ".join(error.messages)) from error
            user.set_password(password)
        else:
            user.set_unusable_password()
        return user
