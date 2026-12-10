from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from companies.models import Company
from .models import User
from .permissions import IsCompanyAdmin, IsEmployee, IsPlatformAdmin

PASSWORD = "Synthetic-delta9!Suite"
TEST_SECRET = "verum-automated-test-secret-with-at-least-thirty-two-bytes"


@override_settings(SIMPLE_JWT={"SIGNING_KEY": TEST_SECRET})
class AuthTests(APITestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Перша")
        self.user = User.objects.create_user(
            username="admin-one", email="admin@test.local", password=PASSWORD,
            company=self.company, role="company_admin",
        )

    def login(self, password=PASSWORD):
        return self.client.post("/api/auth/login/", {"username": self.user.username, "password": password})

    def test_registration_is_atomic_and_returns_contract_user(self):
        payload = {"company_name": "Друга", "email": "owner@test.local", "password": "123"}
        self.assertEqual(self.client.post("/api/auth/register-company/", payload).status_code, 400)
        self.assertFalse(Company.objects.filter(name="Друга").exists())
        payload["password"] = PASSWORD
        response = self.client.post("/api/auth/register-company/", payload)
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username=payload["email"])
        self.assertEqual(response.data, {
            "id": user.id, "username": payload["email"], "role": "company_admin",
            "company_id": user.company_id, "company_name": "Друга", "points": 0,
        })
        self.assertTrue(user.check_password(PASSWORD))
        payload["company_name"] = "Третя"
        self.assertEqual(self.client.post("/api/auth/register-company/", payload).status_code, 400)
        self.assertFalse(Company.objects.filter(name="Третя").exists())

    def test_login_refresh_me_and_wrong_password(self):
        self.assertEqual(self.login("неправильний").status_code, 401)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        login = self.login()
        self.assertEqual(login.status_code, 200)
        self.assertEqual(set(login.data), {"access", "refresh", "user"})
        refresh = self.client.post("/api/auth/refresh/", {"refresh": login.data["refresh"]})
        self.assertEqual(refresh.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + refresh.data["access"])
        self.assertEqual(self.client.get("/api/auth/me/").data, login.data["user"])

    def test_blocked_company_denies_login_refresh_and_existing_access(self):
        tokens = self.login().data
        self.company.is_blocked = True
        self.company.save(update_fields=["is_blocked"])
        self.assertEqual(self.login().status_code, 401)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertEqual(self.client.get("/api/employees/").status_code, 401)

    def test_platform_user_without_company(self):
        user = User.objects.create_superuser("platform", "platform@test.local", PASSWORD, role="platform_admin")
        response = self.client.post("/api/auth/login/", {"username": user.username, "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["user"]["company_name"])
        self.assertIsNone(response.data["user"]["company_id"])

    def test_part_a_pages_render(self):
        paths = (
            "login", "register", "dashboard", "employees", "campaigns",
            "campaigns/new", "campaigns/1", "analytics",
        )
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(f"/{path}/").status_code, 200)


class RoleTests(APITestCase):
    def test_corporate_routes_and_role_permissions(self):
        company = Company.objects.create(name="Компанія")
        users = [
            User.objects.create_user("owner", company=company, role="company_admin"),
            User.objects.create_user("employee", company=company),
            User.objects.create_user("platform", role="platform_admin", is_staff=True, is_superuser=True),
            User.objects.create_user("unprivileged", role="platform_admin", is_staff=True),
        ]
        urls = ("/api/employees/", "/api/templates/", "/api/campaigns/", "/api/analytics/overview/",
                "/api/analytics/employees/")
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 401)
        classes = (IsCompanyAdmin, IsEmployee, IsPlatformAdmin)
        for index, user in enumerate(users):
            self.client.force_authenticate(user)
            for url in urls:
                with self.subTest(user=user.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200 if index == 0 else 403)
            request = type("Request", (), {"user": user})()
            self.assertEqual([cls().has_permission(request, None) for cls in classes],
                             [index == 0, index == 1, index == 2])


class SeedDemoTests(TestCase):
    @patch("accounts.management.commands.seed_demo.getpass", return_value=PASSWORD)
    def test_seed_creates_local_accounts_and_is_idempotent(self, read_password):
        from campaigns.models import EmailTemplate

        for _ in range(2):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(read_password.call_count, 3)
        self.assertEqual(Company.objects.count(), 1)
        self.assertEqual(User.objects.count(), 8)
        self.assertEqual(EmailTemplate.objects.count(), 3)
        self.assertTrue(all(not user.has_usable_password() for user in User.objects.filter(is_demo=True)))
        self.assertTrue(User.objects.get(role="platform_admin").is_superuser)
