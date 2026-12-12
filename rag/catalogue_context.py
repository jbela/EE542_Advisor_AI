"""Extract explicitly requested academic catalogue versions."""

import re


YEAR_RANGE = (
    r"(?P<start>20\d{2})\s*[-\u2013\u2014/]\s*"
    r"(?P<end>20\d{2}|\d{2})\b"
)

CATALOGUE_PATTERNS = [
    re.compile(
        YEAR_RANGE + r"\s+(?:academic\s+)?catalog(?:ue)?\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bcatalog(?:ue)?(?:\s+year)?\s*[:=]?\s*"
        + YEAR_RANGE,
        re.IGNORECASE,
    ),
]


def extract_catalogue_year(question):
    years = set()

    for pattern in CATALOGUE_PATTERNS:
        for match in pattern.finditer(question):
            start = int(match.group("start"))
            end = match.group("end")

            if len(end) == 2:
                end = (start // 100) * 100 + int(end)
            else:
                end = int(end)

            if end != start + 1:
                continue

            years.add(f"{start}-{end}")

    if len(years) != 1:
        return None

    return next(iter(years))


def requires_catalogue_verification(question):
    """Identify degree questions requiring a specific catalogue version."""

    catalogue = bool(re.search(
        r"\bcatalog(?:ue)?\b",
        question,
        re.IGNORECASE,
    ))

    year = bool(re.search(
        r"\b20\d{2}\b",
        question,
    ))

    degree = bool(re.search(
        r"\b(?:degree|graduation|graduate|"
        r"requirements?|credits?|units?|"
        r"master|bachelor|msee|msece|"
        r"bsee|bsece|program|programme)\b",
        question,
        re.IGNORECASE,
    ))

    return catalogue and year and degree
