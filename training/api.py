from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsEmployee

from .models import TrainingAttempt, TrainingEmail
from .services import (
    AlreadyAnswered,
    EmailNotInAttempt,
    me_payload,
    public_email,
    start_attempt,
    submit_answer,
)


def _same_site(request) -> bool:
    site = request.META.get("HTTP_SEC_FETCH_SITE")
    return not site or site in ("same-origin", "none")


@method_decorator(csrf_exempt, name="dispatch")
class AttemptListCreate(APIView):
    permission_classes = [IsEmployee]

    def get(self, request):
        attempts = TrainingAttempt.objects.filter(user=request.user)
        return Response(
            [
                {
                    "id": attempt.id,
                    "started_at": attempt.started_at,
                    "finished_at": attempt.finished_at,
                    "total": attempt.total,
                    "correct": attempt.correct,
                }
                for attempt in attempts
            ]
        )

    def post(self, request):
        if not _same_site(request):
            return Response({"detail": "Запит відхилено."}, status=403)
        if not TrainingEmail.objects.exists():
            return Response({"detail": "Тренувальних листів ще немає."}, status=400)
        attempt, emails = start_attempt(request.user)
        return Response(
            {
                "attempt_id": attempt.id,
                "emails": [public_email(email) for email in emails],
            },
            status=201,
        )


@method_decorator(csrf_exempt, name="dispatch")
class AttemptAnswers(APIView):
    permission_classes = [IsEmployee]

    def post(self, request, attempt_id):
        if not _same_site(request):
            return Response({"detail": "Запит відхилено."}, status=403)
        attempt = TrainingAttempt.objects.filter(pk=attempt_id).first()
        if attempt is None or attempt.user_id != request.user.id:
            return Response({"detail": "Спробу не знайдено."}, status=404)

        email_id = request.data.get("email_id")
        chosen = request.data.get("is_phishing")
        if (
            isinstance(email_id, bool)
            or not isinstance(email_id, int)
            or not isinstance(chosen, bool)
        ):
            return Response(
                {"detail": "Потрібні email_id (число) і is_phishing (true або false)."},
                status=400,
            )

        email = get_object_or_404(TrainingEmail, pk=email_id)
        try:
            result = submit_answer(request.user, attempt, email, chosen)
        except TrainingAttempt.DoesNotExist:
            return Response({"detail": "Спробу не знайдено."}, status=404)
        except EmailNotInAttempt:
            return Response({"detail": "Цього листа немає в спробі."}, status=400)
        except AlreadyAnswered:
            return Response({"detail": "На цей лист уже є відповідь."}, status=400)
        return Response(result)


class MeView(APIView):
    permission_classes = [IsEmployee]

    def get(self, request):
        request.user.refresh_from_db(fields=["points"])
        return Response(me_payload(request.user))
