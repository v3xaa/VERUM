from random import choice
from uuid import uuid4

from accounts.models import User


def generate_demo_employees(company, count):
    employees = []
    for _ in range(count):
        address = f"demo-{uuid4().hex}@test.local"
        employee = User(
            username=address, email=address, company=company, is_demo=True,
            first_name=choice(("Олеся", "Леся", "Данило", "Назар")),
            last_name=choice(("Вигаданий", "Тестовий", "Навчальний")),
            position=choice(("Аналітик", "Дизайнер", "Інженер")),
        )
        employee.set_unusable_password()
        employees.append(employee)
    return User.objects.bulk_create(employees)
