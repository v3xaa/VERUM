from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import BaseCommand, CommandError, call_command
from django.db import transaction

from accounts.models import User
from companies.models import Company

DEMO_COMPANY = "VERUM · вигадана компанія"


class Command(BaseCommand):
    help = "Створює локальні вигадані акаунти та завантажує навчальні шаблони Part A."

    def handle(self, *args, **options):
        company = Company.objects.filter(name=DEMO_COMPANY).first()
        if company and company.is_blocked:
            raise CommandError("Спочатку розблокуйте демо-компанію в Django Admin.")
        accounts = [
            self.prepare_user("company-admin@test.local", "company_admin", company, needs_password=True),
            self.prepare_user("platform-admin@test.local", "platform_admin", None, needs_password=True),
            self.prepare_user("training-employee@test.local", "employee", company, needs_password=True),
        ]
        for index in range(1, 6):
            accounts.append(self.prepare_user(
                f"seed-employee-{index}@test.local", "employee", company,
                first_name=("Олеся", "Леся", "Данило", "Назар", "Лев")[index - 1],
                is_demo=True,
            ))

        with transaction.atomic():
            company, _ = Company.objects.get_or_create(name=DEMO_COMPANY)
            for user in accounts:
                if user.pk is None:
                    if user.role != "platform_admin":
                        user.company = company
                    user.save()
            call_command("loaddata", "part_a_templates", verbosity=0)

        self.stdout.write(self.style.SUCCESS("Вигадані акаунти та шаблони готові."))
        self.stdout.write("Акаунти для входу: company-admin@test.local, platform-admin@test.local, training-employee@test.local.")

    def prepare_user(self, address, role, company, *, needs_password=False, first_name="", is_demo=False):
        user = User.objects.filter(username__iexact=address).first()
        if user:
            if (
                user.username != address
                or user.email != address
                or user.role != role
                or user.company_id != (company.pk if company else None)
                or user.is_demo != is_demo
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
