MODE_A_WEIGHT = 0.7
MODE_B_WEIGHT = 0.3

LOW_THRESHOLD = 30
HIGH_THRESHOLD = 70

STATUS_SCORES = {
    "clicked": 100,
    "sent": 40,
    "reported": 0,
}

def r_a(statuses: list[str]) -> float | None:
    scores = [
        STATUS_SCORES[status]
        for status in statuses
        if status in STATUS_SCORES
    ]

    if not scores:
        return None

    return sum(scores) / len(scores)

def r_b(total: int, correct: int) -> float | None:
    if total == 0:
        return None

    return 100 * (total - correct) / total

def combine(
    ra: float | None,
    rb: float | None
) -> float | None:

    if ra is None:
        return rb

    if rb is None:
        return ra

    return MODE_A_WEIGHT * ra + MODE_B_WEIGHT * rb

def level(score: float | None) -> str:
    if score is None:
        return "no_data"

    if score < LOW_THRESHOLD:
        return "low"

    if score < HIGH_THRESHOLD:
        return "medium"

    return "high"