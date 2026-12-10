from collections import defaultdict
from statistics import mean

from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCompanyAdmin
from campaigns.models import CampaignTarget
from campaigns.services import target_counts
from training import services as training_services
from .scoring import combine, level, r_a, r_b


def company_results(company_id):
    users = list(User.objects.filter(company_id=company_id, role="employee").order_by("id"))
    statuses = defaultdict(list)
    for user_id, status in CampaignTarget.objects.filter(
        campaign__company_id=company_id, user__company_id=company_id, user__role="employee",
        status__in=("sent", "clicked", "reported"),
    ).values_list("user_id", "status"):
        statuses[user_id].append(status)
    stats = training_services.get_mode_b_stats([user.id for user in users])
    employees = []
    accuracies = []
    for user in users:
        training = stats.get(user.id, {"total": 0, "correct": 0})
        ra = r_a(statuses.get(user.id, []))
        rb = r_b(training["total"], training["correct"])
        score = combine(ra, rb)
        if training["total"]:
            accuracies.append(training["correct"] / training["total"])
        employees.append({
            "id": user.id,
            "name": user.get_full_name() or user.username,
            "position": user.position,
            "r_a": ra,
            "r_b": rb,
            "risk_score": score,
            "level": level(score),
            "points": user.points,
        })
    counts = target_counts(status for values in statuses.values() for status in values)
    return employees, counts, accuracies


class OverviewView(APIView):
    permission_classes = (IsCompanyAdmin,)

    def get(self, request):
        employees, counts, accuracies = company_results(request.user.company_id)
        scores = [row["risk_score"] for row in employees if row["risk_score"] is not None]
        score = mean(scores) if scores else None
        counts["click_rate"] = counts["clicked"] / counts["targets_sent"] if counts["targets_sent"] else 0
        return Response({
            "company_risk": {
                "score": score, "level": level(score),
                "coverage": {"with_data": len(scores), "total": len(employees)},
            },
            "campaigns": counts,
            "training": {
                "employees_with_attempts": len(accuracies),
                "avg_accuracy": mean(accuracies) if accuracies else None,
            },
        })


class EmployeeAnalyticsView(APIView):
    permission_classes = (IsCompanyAdmin,)

    def get(self, request):
        employees, _, _ = company_results(request.user.company_id)
        return Response(employees)
