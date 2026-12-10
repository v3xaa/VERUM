import os

import requests
from django.conf import settings


SAFE_BROWSING_URL = "https://safebrowsing.googleapis.com/v4/threatMatches:find"
TIMEOUT_SECONDS = 3


def check_external(url: str) -> dict:
    api_key = os.getenv("SAFE_BROWSING_API_KEY", "") or getattr(
        settings, "SAFE_BROWSING_API_KEY", ""
    )
    api_key = (api_key or "").strip()
    if not api_key:
        return {
            "used": False,
            "status": "not_configured",
            "flagged": None,
            "message": "Ключ зовнішньої перевірки не налаштовано.",
        }

    payload = {
        "client": {"clientId": "verum", "clientVersion": "1.0"},
        "threatInfo": {
            "threatTypes": [
                "MALWARE",
                "SOCIAL_ENGINEERING",
                "UNWANTED_SOFTWARE",
                "POTENTIALLY_HARMFUL_APPLICATION",
            ],
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": url}],
        },
    }
    try:
        response = requests.post(
            SAFE_BROWSING_URL,
            params={"key": api_key},
            json=payload,
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return {
            "used": True,
            "status": "unavailable",
            "flagged": None,
            "message": "Зовнішня перевірка зараз недоступна.",
        }

    flagged = bool(data.get("matches"))
    if flagged:
        message = "Зовнішній сервіс позначив це посилання у своєму списку."
    else:
        message = "Зовнішній сервіс не знайшов це посилання у своєму списку."
    return {
        "used": True,
        "status": "ok",
        "flagged": flagged,
        "message": message,
    }
