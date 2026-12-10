import random

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from accounts.services import add_points

from .models import TrainingAnswer, TrainingAttempt, TrainingEmail


ATTEMPT_SIZE = 8
CORRECT_POINTS = 10

BADGES = (
    ("first_steps", "Перші кроки"),
    ("sharp_eye", "Гостре око"),
    ("perfect_round", "Чисте коло"),
)


class AlreadyAnswered(Exception):
    pass


class EmailNotInAttempt(Exception):
    pass


def get_mode_b_stats(user_ids) -> dict[int, dict]:
    """Finished Mode B attempts only: {user_id: {"total": int, "correct": int}}."""
    if not user_ids:
        return {}

    rows = (
        TrainingAttempt.objects.filter(
            user_id__in=list(user_ids),
            finished_at__isnull=False,
        )
        .values("user_id")
        .annotate(total=Sum("total"), correct=Sum("correct"))
    )
    stats = {}
    for row in rows:
        total = row["total"] or 0
        if total <= 0:
            continue
        stats[row["user_id"]] = {
            "total": total,
            "correct": row["correct"] or 0,
        }
    return stats


def assigned_emails(attempt: TrainingAttempt) -> list[TrainingEmail]:
    """The eight letters of an attempt, derived from its id.

    The frozen TrainingAttempt model does not store the drawn set. Seeding the
    draw with the attempt id keeps the same letters for the whole attempt
    without an extra column.
    """
    population = list(TrainingEmail.objects.order_by("id"))
    if len(population) <= ATTEMPT_SIZE:
        return population
    return random.Random(attempt.pk).sample(population, ATTEMPT_SIZE)


def public_email(email: TrainingEmail) -> dict:
    return {
        "id": email.id,
        "sender_name": email.sender_name,
        "sender_address": email.sender_address,
        "subject": email.subject,
        "body": email.body,
        "link_label": email.link_label,
        "link_display_url": email.link_display_url,
    }


def start_attempt(user) -> tuple[TrainingAttempt, list[TrainingEmail]]:
    attempt = TrainingAttempt.objects.create(user=user)
    return attempt, assigned_emails(attempt)


def submit_answer(user, attempt: TrainingAttempt, email: TrainingEmail, chosen: bool):
    with transaction.atomic():
        attempt = (
            TrainingAttempt.objects.select_for_update()
            .filter(pk=attempt.pk, user=user)
            .first()
        )
        if attempt is None:
            raise TrainingAttempt.DoesNotExist
        if attempt.finished_at is not None:
            raise AlreadyAnswered

        allowed = {item.id for item in assigned_emails(attempt)}
        if email.id not in allowed:
            raise EmailNotInAttempt
        if TrainingAnswer.objects.filter(attempt=attempt, email=email).exists():
            raise AlreadyAnswered

        is_correct = bool(chosen) == bool(email.is_phishing)
        try:
            TrainingAnswer.objects.create(
                attempt=attempt,
                email=email,
                chosen_is_phishing=chosen,
                is_correct=is_correct,
            )
        except IntegrityError as exc:
            raise AlreadyAnswered from exc

        points_awarded = CORRECT_POINTS if is_correct else 0
        if points_awarded:
            add_points(user, points_awarded)

        answered = attempt.answers.count()
        finished = answered >= len(allowed)
        summary = None
        if finished:
            correct = attempt.answers.filter(is_correct=True).count()
            attempt.total = answered
            attempt.correct = correct
            attempt.finished_at = timezone.now()
            attempt.save(update_fields=["total", "correct", "finished_at"])
            summary = {"total": attempt.total, "correct": attempt.correct}

    return {
        "is_correct": is_correct,
        "correct_answer": email.is_phishing,
        "explanation": email.explanation,
        "points_awarded": points_awarded,
        "attempt_finished": finished,
        "summary": summary,
    }


def badges_for(user) -> list[dict]:
    answers = TrainingAnswer.objects.filter(attempt__user=user)
    answered = answers.count()
    correct = answers.filter(is_correct=True).count()
    accuracy = (correct / answered) if answered else 0
    finished = TrainingAttempt.objects.filter(user=user, finished_at__isnull=False)
    earned = {
        "first_steps": finished.exists(),
        "sharp_eye": answered >= 10 and accuracy >= 0.8,
        "perfect_round": finished.filter(total__gt=0, correct=F("total")).exists(),
    }
    return [
        {"code": code, "title": title}
        for code, title in BADGES
        if earned[code]
    ]


def me_payload(user) -> dict:
    answers = TrainingAnswer.objects.filter(attempt__user=user)
    answered = answers.count()
    correct = answers.filter(is_correct=True).count()
    accuracy = round(correct / answered, 4) if answered else 0
    return {
        "points": user.points,
        "answered": answered,
        "correct": correct,
        "accuracy": accuracy,
        "badges": badges_for(user),
    }
