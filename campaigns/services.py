from re import compile

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.http import Http404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.services import add_points
from .models import Campaign, CampaignTarget

DEMO_DOMAIN = "test.local"
PLACEHOLDER = compile(r"\{(first_name|position|link|report_link)\}")


def is_demo_recipient(user, company_id):
    allowed = settings.SIMULATION_ALLOWED_EMAIL_DOMAINS
    domain = user.email.rsplit("@", 1)[-1].lower()
    return (
        user.company_id == company_id
        and user.role == "employee"
        and user.is_demo
        and user.email == user.username
        and "@" in user.email
        and domain == DEMO_DOMAIN
        and domain in allowed
    )


def target_counts(statuses):
    statuses = list(statuses)
    clicked = statuses.count("clicked")
    reported = statuses.count("reported")
    ignored = statuses.count("sent")
    return {
        "targets_sent": clicked + reported + ignored,
        "clicked": clicked,
        "reported": reported,
        "ignored": ignored,
    }


@transaction.atomic
def send_demo(campaign):
    now = timezone.now()
    changed = Campaign.objects.filter(pk=campaign.pk, status="draft").update(
        status="sent", sent_at=now
    )
    if not changed:
        raise ValidationError("Кампанію вже запущено.")
    if not campaign.template.is_active:
        raise ValidationError("Шаблон більше не активний.")
    targets = list(campaign.targets.select_related("user"))
    if not targets or any(not is_demo_recipient(target.user, campaign.company_id) for target in targets):
        raise ValidationError("Виберіть лише вигадані акаунти на дозволеному тестовому домені.")

    for target in targets:
        values = {
            "first_name": target.user.first_name,
            "position": target.user.position,
            "link": "Переглянути навчальний приклад",
            "report_link": "Змоделювати повідомлення",
        }
        target.rendered_subject = PLACEHOLDER.sub(
            lambda match: values[match[1]], campaign.template.subject
        )[:200]
        target.rendered_body = PLACEHOLDER.sub(lambda match: values[match[1]], campaign.template.body)
        target.status = "sent"
        target.sent_at = now
    CampaignTarget.objects.bulk_update(
        targets, ["status", "sent_at", "rendered_subject", "rendered_body"]
    )
    campaign.refresh_from_db()


@transaction.atomic
def record_demo_action(token, action):
    now = timezone.now()
    candidates = CampaignTarget.objects.filter(
        token=token, user__is_demo=True, user__role="employee",
        user__email__iendswith="@test.local", user__username=F("user__email"),
        user__company_id=F("campaign__company_id"),
        campaign__company__is_blocked=False, campaign__status="sent",
        status__in=("sent", "clicked", "reported"),
    )
    if DEMO_DOMAIN not in settings.SIMULATION_ALLOWED_EMAIL_DOMAINS:
        raise Http404
    changed = candidates.filter(status="sent").update(
        status=action, **{f"{action}_at": now}
    )
    target = candidates.select_related("campaign__template", "user").first()
    if target is None:
        raise Http404
    if changed and action == "reported":
        add_points(target.user, 20)
    return target
