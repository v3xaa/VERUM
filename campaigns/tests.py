from uuid import uuid4

from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import User
from companies.models import Company
from companies.services import generate_demo_employees
from .models import Campaign, CampaignTarget, EmailTemplate


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class CampaignTests(APITestCase):
    def setUp(self):
        self.company = Company.objects.create(name="Вигадана компанія")
        self.admin = User.objects.create_user("owner", company=self.company, role="company_admin")
        self.employee = generate_demo_employees(self.company, 1)[0]
        self.template = EmailTemplate.objects.create(
            name="Симуляція", subject="Навчальний приклад", body="{first_name} {position} {link} {report_link}",
            red_flags="Поспіх\nНевідомий відправник",
        )
        self.client.force_authenticate(self.admin)

    def create_campaign(self, employee_ids=None):
        return self.client.post("/api/campaigns/", {
            "name": "Демо", "template_id": self.template.pk,
            "employee_ids": employee_ids if employee_ids is not None else [self.employee.pk],
        }, format="json")

    def send(self, campaign_id):
        return self.client.post(f"/api/campaigns/{campaign_id}/send/")

    def test_local_launch_rendering_and_repeat_send(self):
        campaign = self.create_campaign()
        self.assertEqual(campaign.status_code, 201)
        campaign_id = campaign.data["id"]
        self.assertEqual(campaign.data["status"], "draft")
        target = CampaignTarget.objects.get(campaign_id=campaign_id)
        self.assertEqual(target.status, "pending")
        self.assertEqual(self.client.get(f"/t/{target.token}/").status_code, 404)
        response = self.send(campaign_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["counts"]["ignored"], 1)
        self.assertIn(self.employee.first_name, response.data["targets"][0]["rendered_body"])
        self.assertNotIn(str(target.token), response.data["targets"][0]["rendered_body"])
        self.assertEqual(self.send(campaign_id).status_code, 400)
        self.assertEqual(len(mail.outbox), 0)

    def test_click_wins_and_repeat_is_idempotent(self):
        campaign_id = self.create_campaign().data["id"]
        target = self.send(campaign_id).data["targets"][0]
        self.client.force_authenticate(None)
        self.assertContains(self.client.get(target["click_url"]), "Невідомий відправник")
        state = CampaignTarget.objects.get(pk=target["id"])
        self.assertEqual(state.status, "clicked")
        self.assertIsNotNone(state.clicked_at)
        self.assertEqual(self.client.get(target["click_url"]).status_code, 200)
        self.assertEqual(self.client.get(target["report_url"]).status_code, 200)
        state.refresh_from_db()
        self.employee.refresh_from_db()
        self.assertEqual(state.status, "clicked")
        self.assertIsNone(state.reported_at)
        self.assertEqual(self.employee.points, 0)

    def test_report_wins_and_awards_once(self):
        campaign_id = self.create_campaign().data["id"]
        target = self.send(campaign_id).data["targets"][0]
        self.client.force_authenticate(None)
        for url in (target["report_url"], target["report_url"], target["click_url"]):
            self.assertEqual(self.client.get(url).status_code, 200)
        state = CampaignTarget.objects.get(pk=target["id"])
        self.employee.refresh_from_db()
        self.assertEqual(state.status, "reported")
        self.assertIsNotNone(state.reported_at)
        self.assertIsNone(state.clicked_at)
        self.assertEqual(self.employee.points, 20)
        self.assertEqual(self.client.get(f"/r/{uuid4()}/").status_code, 404)

    def test_disallowed_addresses_and_company_isolation(self):
        company = Company.objects.create(name="Інша")
        foreign = generate_demo_employees(company, 1)[0]
        real = User.objects.create_user("outside@example.com", email="outside@example.com", company=self.company)
        for employee in (foreign, real):
            self.assertEqual(self.create_campaign([employee.pk]).status_code, 400)
        self.assertEqual(self.create_campaign([self.employee.pk, self.employee.pk]).status_code, 400)
        campaign_id = self.create_campaign().data["id"]
        admin = User.objects.create_user("foreign-admin", company=company, role="company_admin")
        self.client.force_authenticate(admin)
        self.assertEqual(self.client.get("/api/campaigns/").data, [])
        self.assertEqual(self.client.get(f"/api/campaigns/{campaign_id}/").status_code, 404)
        self.assertEqual(self.send(campaign_id).status_code, 404)

    @override_settings(SIMULATION_ALLOWED_EMAIL_DOMAINS=[])
    def test_send_checks_domain_again_and_rolls_back(self):
        campaign = Campaign.objects.create(company=self.company, name="Демо", template=self.template)
        target = CampaignTarget.objects.create(campaign=campaign, user=self.employee)
        self.assertEqual(self.send(campaign.pk).status_code, 400)
        campaign.refresh_from_db()
        target.refresh_from_db()
        self.assertEqual((campaign.status, target.status), ("draft", "pending"))
        self.assertEqual(len(mail.outbox), 0)
