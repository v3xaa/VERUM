from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from analytics.scoring import r_b
from companies.models import Company

from .models import TrainingAnswer, TrainingAttempt, TrainingEmail
from .services import get_mode_b_stats


class TrainingFixtureTests(TestCase):
    def test_twelve_letters_split_evenly(self):
        call_command("loaddata", "training_emails", verbosity=0)
        self.assertEqual(TrainingEmail.objects.filter(is_phishing=True).count(), 6)
        self.assertEqual(TrainingEmail.objects.filter(is_phishing=False).count(), 6)


class TrainingApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("loaddata", "training_emails", verbosity=0)

    def setUp(self):
        self.company = Company.objects.create(name="Північ")
        self.other = Company.objects.create(name="Південь")
        self.employee = self._user("employee@test.local", self.company)
        self.colleague = self._user("colleague@test.local", self.other)
        self.client = APIClient()
        self.client.force_authenticate(self.employee)

    def _user(self, email, company, role="employee"):
        return User.objects.create_user(
            username=email,
            email=email,
            password="not-used-here",
            role=role,
            company=company,
        )

    def test_attempt_hides_the_answer_and_awards_points(self):
        created = self.client.post("/api/training/attempts/")
        self.assertEqual(created.status_code, 201)
        emails = created.data["emails"]
        self.assertEqual(len(emails), 8)
        for email in emails:
            self.assertNotIn("is_phishing", email)
            self.assertNotIn("explanation", email)

        attempt_id = created.data["attempt_id"]
        first = TrainingEmail.objects.get(pk=emails[0]["id"])
        answer = self.client.post(
            f"/api/training/attempts/{attempt_id}/answers/",
            {"email_id": first.id, "is_phishing": first.is_phishing},
            format="json",
        )
        self.assertEqual(answer.status_code, 200)
        self.assertTrue(answer.data["is_correct"])
        self.assertEqual(answer.data["points_awarded"], 10)
        self.assertFalse(answer.data["attempt_finished"])
        self.assertIsNone(answer.data["summary"])
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.points, 10)

        again = self.client.post(
            f"/api/training/attempts/{attempt_id}/answers/",
            {"email_id": first.id, "is_phishing": first.is_phishing},
            format="json",
        )
        self.assertEqual(again.status_code, 400)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.points, 10)

    def test_foreign_attempt_is_hidden(self):
        created = self.client.post("/api/training/attempts/")
        attempt_id = created.data["attempt_id"]
        other = APIClient()
        other.force_authenticate(self.colleague)
        response = other.post(
            f"/api/training/attempts/{attempt_id}/answers/",
            {"email_id": created.data["emails"][0]["id"], "is_phishing": True},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        history = other.get("/api/training/attempts/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.data, [])

    def test_attempt_finishes_and_stats_ignore_open_ones(self):
        created = self.client.post("/api/training/attempts/")
        attempt_id = created.data["attempt_id"]
        self.assertNotIn(self.employee.id, get_mode_b_stats([self.employee.id]))

        last = None
        for email in created.data["emails"]:
            stored = TrainingEmail.objects.get(pk=email["id"])
            last = self.client.post(
                f"/api/training/attempts/{attempt_id}/answers/",
                {"email_id": stored.id, "is_phishing": stored.is_phishing},
                format="json",
            )
            self.assertEqual(last.status_code, 200)
        self.assertTrue(last.data["attempt_finished"])
        self.assertEqual(last.data["summary"], {"total": 8, "correct": 8})

        stats = get_mode_b_stats([self.employee.id, self.colleague.id])
        self.assertEqual(stats[self.employee.id], {"total": 8, "correct": 8})
        self.assertNotIn(self.colleague.id, stats)
        self.assertEqual(r_b(8, 8), 0)

        me = self.client.get("/api/training/me/")
        codes = [badge["code"] for badge in me.data["badges"]]
        self.assertIn("first_steps", codes)
        self.assertIn("perfect_round", codes)
        self.assertNotIn("sharp_eye", codes)

    def test_sharp_eye_needs_ten_accurate_answers(self):
        for _ in range(2):
            created = self.client.post("/api/training/attempts/")
            for email in created.data["emails"]:
                stored = TrainingEmail.objects.get(pk=email["id"])
                self.client.post(
                    f"/api/training/attempts/{created.data['attempt_id']}/answers/",
                    {"email_id": stored.id, "is_phishing": stored.is_phishing},
                    format="json",
                )
        me = self.client.get("/api/training/me/")
        self.assertGreaterEqual(me.data["answered"], 10)
        self.assertGreaterEqual(me.data["accuracy"], 0.8)
        codes = [badge["code"] for badge in me.data["badges"]]
        self.assertIn("sharp_eye", codes)

    def test_blocked_company_cannot_train(self):
        self.company.is_blocked = True
        self.company.save(update_fields=["is_blocked"])
        response = self.client.post("/api/training/attempts/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(TrainingAttempt.objects.count(), 0)
        self.assertEqual(TrainingAnswer.objects.count(), 0)

    def test_guest_cannot_open_the_inbox(self):
        guest = APIClient()
        response = guest.get("/api/training/me/")
        self.assertEqual(response.status_code, 401)
