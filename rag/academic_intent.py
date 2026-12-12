"""Reusable academic intent detection."""

import re


DEGREE_POLICY_PATTERN = re.compile(
    r"\b(?:degree|graduation|program)\s+requirements?\b"
    r"|\b(?:units?|credits?|credit hours?)\b.{0,100}"
    r"\b(?:graduate|graduation|complete|finish|earn)\b"
    r"|\b(?:graduate|graduation|complete|finish|earn)\b"
    r".{0,100}\b(?:units?|credits?|credit hours?)\b"
    r"|\b(?:count|apply|qualify|satisfy|fulfill|fulfil)\b"
    r".{0,100}\b(?:degree|graduation)\b",
    re.IGNORECASE,
)


GRADUATE_DEGREE_PATTERN = re.compile(
    r"\b(?:master(?:['’]s)?|graduate|postgraduate|"
    r"doctoral|phd|ms|msc)\s+"
    r"(?:degree|program)\b",
    re.IGNORECASE,
)


UNDERGRADUATE_DEGREE_PATTERN = re.compile(
    r"\b(?:bachelor(?:['’]s)?|undergraduate|bs|bsc)"
    r"\s+(?:degree|program)\b",
    re.IGNORECASE,
)


def _existing_degree_policy(question):
    return bool(DEGREE_POLICY_PATTERN.search(question))


def detect_academic_level(question):
    mixed_levels = re.search(
        r"\bgraduate\s+(?:and|or|versus|vs\.?)\s+undergraduate\b"
        r"|\bundergraduate\s+(?:and|or|versus|vs\.?)\s+graduate\b",
        question,
        re.IGNORECASE,
    )

    if mixed_levels:
        return None

    graduate_degree = bool(
        GRADUATE_DEGREE_PATTERN.search(question)
        or re.search(
            r"\b(?:msee|msece|m\.?s\.?c?\.?)\b"
            r"(?:\s+(?:in\s+)?[a-z]|\s*$)"
            r"|\b(?:msee|msece)\b",
            question,
            re.IGNORECASE,
        )
    )

    undergraduate_degree = bool(
        UNDERGRADUATE_DEGREE_PATTERN.search(question)
        or re.search(
            r"\b(?:bsee|bsece|b\.?s\.?c?\.?)\b"
            r"(?:\s+(?:in\s+)?[a-z]|\s*$)"
            r"|\b(?:bsee|bsece)\b",
            question,
            re.IGNORECASE,
        )
    )

    if graduate_degree and undergraduate_degree:
        return None

    if graduate_degree:
        return "graduate"

    if undergraduate_degree:
        return "undergraduate"

    graduate = bool(re.search(
        r"\b(?:master(?:['’]s)?|postgraduate|"
        r"doctoral|phd)\b"
        r"|\bgraduate\s+(?:students?|courses?|"
        r"requirements?|studies|ee|and|or)\b"
        r"|\b(?:and|or)\s+graduate\b",
        question,
        re.IGNORECASE,
    ))

    undergraduate = bool(re.search(
        r"\b(?:undergraduate|bachelor(?:['’]s)?)\b",
        question,
        re.IGNORECASE,
    ))

    if graduate and not undergraduate:
        return "graduate"

    if undergraduate and not graduate:
        return "undergraduate"

    return None



def is_degree_policy(question):
    if _existing_degree_policy(question):
        return True

    degree_abbreviation = bool(re.search(
        r"\b(?:msee|msece|bsee|bsece)\b"
        r"|\b(?:m\.?s\.?c?|b\.?s\.?c?)\.?\s+"
        r"(?:in\s+)?(?:electrical|computer|engineering|ece|ee)\b",
        question,
        re.IGNORECASE,
    ))

    requirement_intent = bool(re.search(
        r"\b(?:requirements?|units?|credits?|"
        r"graduate|graduation|curriculum|"
        r"degree|complete|completion)\b",
        question,
        re.IGNORECASE,
    ))

    return degree_abbreviation and requirement_intent
