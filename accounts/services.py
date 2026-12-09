from django.db.models import F

from .models import User


def add_points(user, amount: int) -> None:
    User.objects.filter(pk=user.pk).update(
        points=F("points") + amount
    )
    user.refresh_from_db(fields=["points"])