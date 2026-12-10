from django.db import transaction
from django.urls import reverse
from rest_framework import serializers

from accounts.models import User
from .models import Campaign, CampaignTarget, EmailTemplate
from .services import is_demo_recipient, target_counts


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailTemplate
        fields = ("id", "name", "subject", "body", "red_flags")


class CampaignSerializer(serializers.ModelSerializer):
    template_id = serializers.PrimaryKeyRelatedField(
        source="template", queryset=EmailTemplate.objects.filter(is_active=True)
    )
    employee_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), allow_empty=False, write_only=True
    )

    class Meta:
        model = Campaign
        fields = ("id", "name", "template_id", "employee_ids", "status", "created_at", "sent_at")
        read_only_fields = ("status", "created_at", "sent_at")

    def validate_employee_ids(self, ids):
        company_id = self.context["request"].user.company_id
        users = list(User.objects.filter(pk__in=ids, company_id=company_id, role="employee"))
        if len(users) != len(ids) or any(not is_demo_recipient(user, company_id) for user in users):
            raise serializers.ValidationError("Виберіть різні демо-акаунти своєї компанії.")
        return users

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        employees = validated_data.pop("employee_ids")
        campaign = Campaign.objects.create(company=user.company, created_by=user, **validated_data)
        CampaignTarget.objects.bulk_create(
            CampaignTarget(campaign=campaign, user=employee) for employee in employees
        )
        return campaign


class TargetSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="user.get_full_name")
    click_url = serializers.SerializerMethodField()
    report_url = serializers.SerializerMethodField()

    class Meta:
        model = CampaignTarget
        fields = (
            "id", "user_id", "name", "status", "rendered_subject", "rendered_body",
            "sent_at", "clicked_at", "reported_at", "click_url", "report_url",
        )

    def get_click_url(self, target):
        if target.status != "pending":
            return reverse("part-a-demo-click", args=[target.token])

    def get_report_url(self, target):
        if target.status != "pending":
            return reverse("part-a-demo-report", args=[target.token])


class CampaignDetailSerializer(CampaignSerializer):
    targets = TargetSerializer(many=True, read_only=True)
    counts = serializers.SerializerMethodField()

    class Meta(CampaignSerializer.Meta):
        fields = CampaignSerializer.Meta.fields + ("targets", "counts")

    def get_counts(self, campaign):
        return target_counts(target.status for target in campaign.targets.all())
