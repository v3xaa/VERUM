import ipaddress
from urllib.parse import urlsplit


WEIGHTS = {
    "NO_HTTPS": 15,
    "IP_HOST": 30,
    "PUNYCODE": 35,
    "SHORTENER": 30,
    "SUSPICIOUS_TLD": 15,
    "AT_SIGN": 25,
    "MANY_SUBDOMAINS": 10,
    "LONG_URL": 10,
    "BRAND_LOOKALIKE": 35,
    "BRAND_IN_SUBDOMAIN": 35,
    "KEYWORDS": 10,
}

MESSAGES = {
    "NO_HTTPS": "Адреса відкривається через http, без шифрування.",
    "IP_HOST": "Замість назви сайту вказано IP-адресу.",
    "PUNYCODE": "У домені є запис xn--. Так маскують літери, схожі на знайомі.",
    "SHORTENER": "Це скорочувач: з самої адреси не видно, куди вона веде.",
    "SUSPICIOUS_TLD": "Така доменна зона часто трапляється в шахрайських адресах.",
    "AT_SIGN": "Перед доменом є символ @. Відкриється те, що стоїть після нього.",
    "MANY_SUBDOMAINS": "В адресі забагато піддоменів.",
    "LONG_URL": "Посилання довге, зайве в ньому легко не помітити.",
    "BRAND_LOOKALIKE": "Назва домену схожа на відомий сервіс, але це не його адреса.",
    "BRAND_IN_SUBDOMAIN": "Назва відомого сервісу стоїть у піддомені чужого сайту.",
    "KEYWORDS": "В адресі є слова на кшталт login, verify, secure або account.",
}

REAL_DOMAINS = {
    "paypal": "paypal.com",
    "google": "google.com",
    "microsoft": "microsoft.com",
    "apple": "apple.com",
    "amazon": "amazon.com",
    "facebook": "facebook.com",
    "instagram": "instagram.com",
    "netflix": "netflix.com",
    "privatbank": "privatbank.ua",
    "monobank": "monobank.ua",
    "novaposhta": "novaposhta.ua",
    "ukrposhta": "ukrposhta.ua",
    "diia": "diia.gov.ua",
    "kyivstar": "kyivstar.ua",
}

SHORTENERS = {
    "bit.ly",
    "tinyurl.com",
    "t.ly",
    "cutt.ly",
    "goo.gl",
    "is.gd",
    "ow.ly",
    "buff.ly",
    "tiny.cc",
    "rb.gy",
    "shorturl.at",
    "t.co",
    "bit.do",
}

SUSPICIOUS_SUFFIXES = (
    ".ru.com",
    ".country",
    ".click",
    ".loan",
    ".work",
    ".buzz",
    ".rest",
    ".top",
    ".xyz",
    ".zip",
    ".kim",
    ".gq",
    ".ml",
    ".cf",
    ".ga",
    ".tk",
)

MULTIPART_SUFFIXES = ("gov.ua", "com.ua", "org.ua", "net.ua", "co.uk", "ru.com")

KEYWORDS = ("login", "verify", "secure", "update", "account", "password", "bank")

LOW_MESSAGE = "Явних ознак фішингу не знайдено"


def analyze_url(url: str) -> dict:
    parsed = urlsplit((url or "").strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("URL must be an absolute http or https address.")

    findings = []
    if parsed.scheme == "http":
        findings.append(_finding("NO_HTTPS"))
    if _is_ip(host):
        findings.append(_finding("IP_HOST"))
    if "xn--" in host:
        findings.append(_finding("PUNYCODE"))
    if _bare_host(host) in SHORTENERS:
        findings.append(_finding("SHORTENER"))
    if _suspicious_tld(host):
        findings.append(_finding("SUSPICIOUS_TLD"))
    if "@" in parsed.netloc:
        findings.append(_finding("AT_SIGN"))
    if _subdomain_count(host) >= 3:
        findings.append(_finding("MANY_SUBDOMAINS"))
    if len(url.strip()) > 75:
        findings.append(_finding("LONG_URL"))
    findings.extend(_brand_findings(host))
    if _has_keyword(host, parsed.path):
        findings.append(_finding("KEYWORDS"))

    score = min(100, sum(item["weight"] for item in findings))
    return {
        "score": score,
        "level": _level(score),
        "findings": findings,
    }


def _finding(code: str) -> dict:
    return {"code": code, "message": MESSAGES[code], "weight": WEIGHTS[code]}


def _level(score: int) -> str:
    if score < 30:
        return "low"
    if score < 60:
        return "medium"
    return "high"


def _is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def _bare_host(host: str) -> str:
    if host.startswith("www."):
        return host[4:]
    return host


def _suspicious_tld(host: str) -> bool:
    for suffix in SUSPICIOUS_SUFFIXES:
        if host.endswith(suffix):
            return True
    return False


def _registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in MULTIPART_SUFFIXES:
        return ".".join(labels[-3:])
    if len(labels) >= 2:
        return ".".join(labels[-2:])
    return host


def _subdomain_count(host: str) -> int:
    if _is_ip(host):
        return 0
    registrable = _registrable(host)
    if host == registrable:
        return 0
    suffix = "." + registrable
    if not host.endswith(suffix):
        return 0
    prefix = host[: -len(suffix)]
    if not prefix:
        return 0
    return prefix.count(".") + 1


def _normalize(value: str) -> str:
    return value.lower().replace("0", "o").replace("1", "l").replace("rn", "m")


def _levenshtein(left: str, right: str) -> int:
    if abs(len(left) - len(right)) > 2:
        return abs(len(left) - len(right))
    previous = list(range(len(right) + 1))
    for index, left_char in enumerate(left, start=1):
        current = [index]
        for column, right_char in enumerate(right, start=1):
            current.append(
                min(
                    current[column - 1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (left_char != right_char),
                )
            )
        previous = current
    return previous[-1]


def _is_real_host(host: str) -> bool:
    for domain in REAL_DOMAINS.values():
        if host == domain or host.endswith("." + domain):
            return True
    return False


def _brand_findings(host: str) -> list[dict]:
    if _is_ip(host) or _is_real_host(host):
        return []

    found = []
    registrable = _registrable(host)
    label = _normalize(registrable.split(".")[0])
    for brand in REAL_DOMAINS:
        if _levenshtein(label, _normalize(brand)) <= 2:
            found.append(_finding("BRAND_LOOKALIKE"))
            break

    registrable_labels = set(registrable.split("."))
    for part in host.split("."):
        if part in registrable_labels:
            continue
        normalized = _normalize(part)
        if any(normalized == _normalize(brand) for brand in REAL_DOMAINS):
            found.append(_finding("BRAND_IN_SUBDOMAIN"))
            break
    return found


def _has_keyword(host: str, path: str) -> bool:
    haystack = f"{host}{path}".lower()
    return any(keyword in haystack for keyword in KEYWORDS)
