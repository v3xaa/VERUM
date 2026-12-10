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
        generated = User.objects.filter(is_demo=True, username__startswith="seed-employee-")
        self.assertEqual(generated.count(), 5)
        self.assertTrue(all(not user.has_usable_password() for user in generated))
        training_employee = User.objects.get(username="training-employee@test.local")
        self.assertTrue(training_employee.is_demo)
        self.assertTrue(training_employee.check_password(PASSWORD))
        self.assertTrue(User.objects.get(role="platform_admin").is_superuser)

    @patch("accounts.management.commands.seed_demo.getpass", return_value=PASSWORD)
    def test_seed_loads_all_fixtures_and_preserves_existing_demo_data(self, read_password):
        from academy.models import Article, Question, Quiz
        from campaigns.models import EmailTemplate
        from training.models import TrainingAttempt, TrainingEmail

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(
            [model.objects.count() for model in (Article, Quiz, Question, TrainingEmail, EmailTemplate)],
            [6, 2, 12, 12, 3],
        )
        employee = User.objects.get(username="training-employee@test.local")
        original_password_hash = employee.password
        employee.is_demo = False
        employee.points = 30
        employee.save(update_fields=["is_demo", "points"])
        attempt = TrainingAttempt.objects.create(user=employee, total=8, correct=3)
        article = Article.objects.first()
        Article.objects.filter(pk=article.pk).update(title="Оновлений навчальний матеріал")
        missing_email = TrainingEmail.objects.first()
        TrainingEmail.objects.filter(pk=missing_email.pk).delete()
        template = EmailTemplate.objects.first()
        EmailTemplate.objects.filter(pk=template.pk).update(is_active=False)

        call_command("seed_demo", stdout=StringIO())

        self.assertEqual(read_password.call_count, 3)
        employee.refresh_from_db()
        attempt.refresh_from_db()
        article.refresh_from_db()
        template.refresh_from_db()
        self.assertTrue(employee.is_demo)
        self.assertEqual(employee.password, original_password_hash)
        self.assertEqual(employee.points, 30)
        self.assertEqual((attempt.total, attempt.correct), (8, 3))
        self.assertEqual(article.title, "Оновлений навчальний матеріал")
        self.assertFalse(template.is_active)
        self.assertEqual(TrainingEmail.objects.count(), 12)


class FrontendIntegrationTests(TestCase):
    def test_part_a_and_part_b_share_one_api_script(self):
        for path in ("/login/", "/dashboard/", "/training/", "/my-results/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'src="/static/js/api.js"', count=1)
                self.assertContains(response, 'src="/static/js/b/nav.js"', count=1)


@override_settings(SIMPLE_JWT={"SIGNING_KEY": TEST_SECRET})
class DemoWorkflowTests(APITestCase):
    @patch("accounts.management.commands.seed_demo.getpass", return_value=PASSWORD)
    def test_both_modes_contribute_to_same_seed_employee(self, read_password):
        from training.models import TrainingEmail

        call_command("seed_demo", stdout=StringIO())
        employee = User.objects.get(username="training-employee@test.local")

        def login(username):
            response = self.client.post(
                "/api/auth/login/", {"username": username, "password": PASSWORD}, format="json"
            )
            self.assertEqual(response.status_code, 200)
            self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])

        def result():
            response = self.client.get("/api/analytics/employees/")
            self.assertEqual(response.status_code, 200)
            return next(row for row in response.data if row["id"] == employee.pk)

        login("company-admin@test.local")
        template = self.client.get("/api/templates/").data[0]
        campaign = self.client.post(
            "/api/campaigns/",
            {"name": "Демонстрація", "template_id": template["id"], "employee_ids": [employee.pk]},
            format="json",
        )
        self.assertEqual(campaign.status_code, 201)
        launch = self.client.post(f"/api/campaigns/{campaign.data['id']}/send/")
        self.assertEqual(launch.status_code, 200)
        self.client.credentials()
        self.assertEqual(self.client.get(launch.data["targets"][0]["click_url"]).status_code, 200)

        login("company-admin@test.local")
        before = result()
        self.assertEqual((before["r_a"], before["r_b"], before["risk_score"]), (100, None, 100))

        login(employee.username)
        attempt = self.client.post("/api/training/attempts/", {}, format="json")
        self.assertEqual(attempt.status_code, 201)
        self.assertEqual(len(attempt.data["emails"]), 8)
        for index, example in enumerate(attempt.data["emails"]):
            correct = TrainingEmail.objects.get(pk=example["id"]).is_phishing
            answer = self.client.post(
                f"/api/training/attempts/{attempt.data['attempt_id']}/answers/",
                {"email_id": example["id"], "is_phishing": correct if index < 6 else not correct},
                format="json",
            )
            self.assertEqual(answer.status_code, 200)
        self.assertEqual(answer.data["summary"], {"total": 8, "correct": 6})
        self.assertEqual(self.client.get("/api/training/me/").data["points"], 60)

        login("company-admin@test.local")
        after = result()
        self.assertEqual((after["r_a"], after["r_b"], after["risk_score"], after["level"]),
                         (100, 25, 77.5, "high"))
