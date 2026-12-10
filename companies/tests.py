from rest_framework.test import APITestCase

from accounts.models import User
from .models import Company


class EmployeeTests(APITestCase):
    def setUp(self):
        company = Company.objects.create(name="Компанія A")
        other = Company.objects.create(name="Компанія B")
        self.admin = User.objects.create_user("owner", company=company, role="company_admin")
        self.foreign = User.objects.create_user("foreign", company=other)
        self.client.force_authenticate(self.admin)

    def test_create_update_delete_and_password_validation(self):
        payload = {"first_name": "Олеся", "last_name": "Тестова", "email": "employee@test.local",
                   "position": "Аналітик", "password": "123"}
        self.assertEqual(self.client.post("/api/employees/", payload).status_code, 400)
        payload["password"] = "Synthetic-employee!73"
        response = self.client.post("/api/employees/", payload)
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(pk=response.data["id"])
        self.assertNotIn("password", response.data)
        self.assertTrue(user.check_password(payload["password"]))
        self.assertEqual(user.username, user.email)
        self.assertEqual(user.company, self.admin.company)
        self.assertEqual(self.client.post("/api/employees/", payload).status_code, 400)
        url = f"/api/employees/{user.pk}/"
        self.assertEqual(self.client.patch(url, {"email": "new@test.local"}).status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.username, "new@test.local")
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(User.objects.filter(pk=user.pk).exists())

    def test_other_company_and_admin_accounts_are_out_of_scope(self):
        self.assertEqual(self.client.get("/api/employees/").data, [])
        for user in (self.foreign, self.admin):
            url = f"/api/employees/{user.pk}/"
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.patch(url, {"position": "Інженер"}).status_code, 404)
            self.assertEqual(self.client.delete(url).status_code, 404)

    def test_generate_demo_enforces_limits_and_creates_local_accounts(self):
        url = "/api/employees/generate-demo/"
        for invalid in (0, 21, 0.5, "bad"):
            self.assertEqual(self.client.post(url, {"count": invalid}).status_code, 400)
        response = self.client.post(url, {"count": 20})
        self.assertEqual(response.status_code, 201)
        users = User.objects.filter(company=self.admin.company, role="employee")
        self.assertEqual(users.count(), 20)
        for user in users:
            self.assertEqual(user.username, user.email)
            self.assertTrue(user.email.endswith("@test.local"))
            self.assertTrue(user.is_demo)
            self.assertFalse(user.has_usable_password())
        url = f"/api/employees/{users.first().pk}/"
        self.assertEqual(self.client.patch(url, {"email": "external@example.org"}).status_code, 400)
