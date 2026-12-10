from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from .analyzer import analyze_url
from .external import check_external


DISCLAIMER = "Результат не є гарантією безпеки."
MAX_URL_LENGTH = 2048


class GuestUrlThrottle(AnonRateThrottle):
    rate = "20/min"


class UserUrlThrottle(UserRateThrottle):
    rate = "60/min"


@method_decorator(csrf_exempt, name="dispatch")
class UrlCheckView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [GuestUrlThrottle, UserUrlThrottle]

    def post(self, request):
        site = request.META.get("HTTP_SEC_FETCH_SITE")
        if site and site not in ("same-origin", "none"):
            return Response({"detail": "Запит відхилено."}, status=403)
        raw_url = request.data.get("url", "")
        if not isinstance(raw_url, str):
            return Response({"detail": "Поле url має бути рядком."}, status=400)
        url = raw_url.strip()
        if not url:
            return Response({"detail": "Вкажіть посилання."}, status=400)
        if len(url) > MAX_URL_LENGTH:
            return Response({"detail": "Посилання довше за 2048 символів."}, status=400)

        use_external = request.data.get("use_external", False)
        if not isinstance(use_external, bool):
            return Response({"detail": "Поле use_external має бути true або false."}, status=400)

        try:
            report = analyze_url(url)
        except ValueError:
            return Response(
                {"detail": "Потрібна абсолютна адреса зі схемою http або https."},
                status=400,
            )

        if use_external:
            external = check_external(url)
        else:
            external = {
                "used": False,
                "status": "skipped",
                "flagged": None,
                "message": "Посилання не надсилалося на зовнішню перевірку.",
            }

        return Response(
            {
                "url": url,
                "score": report["score"],
                "level": report["level"],
                "findings": report["findings"],
                "external": external,
                "disclaimer": DISCLAIMER,
            }
        )
