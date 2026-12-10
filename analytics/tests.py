from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from accounts.models import User
from campaigns.models import Campaign, CampaignTarget, EmailTemplate
from companies.models import Company
from .scoring import combine, level, r_a, r_b


class ScoreTests(SimpleTestCase):
    def test_mode_scores_and_exclusion_of_pending(self):
        self.assertEqual(r_a(["clicked", "sent", "reported", "pending"]), 140 / 3)
        self.assertIsNone(r_a(["pending"]))
        self.assertIsNone(r_a([]))
        self.assertEqual(r_b(4, 3), 25)
        self.assertIsNone(r_b(0, 0))

    def test_combination_and_risk_thresholds(self):
        self.assertEqual(combine(100, 25), 77.5)
        self.assertEqual(combine(40, None), 40)
        self.assertEqual(combine(None, 25), 25)
        self.assertIsNone(combine(None, None))
        for score, expected in ((None, "no_data"), (29.99, "low"), (30, "medium"),
                                (69.99, "medium"), (70, "high")):
            with self.subTest(score=score):
                self.assertEqual(level(score), expected)


class AnalyticsTests(APITestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Свої")
        self.other = Company.objects.create(name="Інші")
        admin = User.objects.create_user("admin", company=self.company, role="company_admin")
        self.employee = User.objects.create_user("employee", company=self.company, points=80)
        self.no_data = User.objects.create_user("no-data", company=self.company)
        self.foreign = User.objects.create_user("foreign", company=self.other)
        self.template = EmailTemplate.objects.create(name="Демо", subject="Демо")
        self.client.force_authenticate(admin)

    def target(self, company, user, status):
        campaign = Campaign.objects.create(company=company, template=self.template, name="Тест", status="sent")
        CampaignTarget.objects.create(campaign=campaign, user=user, status=status)

    def test_empty_modes_and_no_data_coverage(self):
        overview = self.client.get("/api/analytics/overview/").data
        self.assertEqual(overview["company_risk"], {
            "score": None, "level": "no_data", "coverage": {"with_data": 0, "total": 2},
        })
        self.assertIsNone(overview["training"]["avg_accuracy"])
        self.assertEqual(overview["campaigns"]["targets_sent"], 0)

    @patch("training.services.get_mode_b_stats")
    def test_overview_uses_only_company_targets_and_contract_service(self, mode_b):
        self.target(self.company, self.employee, "clicked")
        self.target(self.company, self.no_data, "pending")
        self.target(self.other, self.foreign, "reported")
        self.target(self.other, self.employee, "reported")
        self.target(self.company, self.foreign, "reported")
        mode_b.return_value = {
            self.employee.pk: {"total": 4, "correct": 3},
            self.foreign.pk: {"total": 10, "correct": 0},
        }
        overview = self.client.get("/api/analytics/overview/").data
        mode_b.assert_called_once_with([self.employee.pk, self.no_data.pk])
        self.assertEqual(overview, {
            "company_risk": {"score": 77.5, "level": "high", "coverage": {"with_data": 1, "total": 2}},
            "campaigns": {"targets_sent": 1, "clicked": 1, "reported": 0, "ignored": 0, "click_rate": 1},
            "training": {"employees_with_attempts": 1, "avg_accuracy": 0.75},
        })
        employees = self.client.get("/api/analytics/employees/").data
        self.assertEqual(employees[0], {
            "id": self.employee.pk, "name": "employee", "position": "", "r_a": 100,
            "r_b": 25, "risk_score": 77.5, "level": "high", "points": 80,
        })
        self.assertEqual([row["id"] for row in employees], [self.employee.pk, self.no_data.pk])
