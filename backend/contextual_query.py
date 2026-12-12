"""Conservative query enrichment using self-reported student context."""

import re


DISCOVERY_PATTERNS = (
    r"which courses should i take",
    r"what courses should i take",
    r"what courses would you recommend",
    r"which courses would you recommend",
    r"can you recommend courses for me",
    r"help me choose courses",
    r"what classes should i take",
    r"which classes should i take",
)

SAFE_TOPIC = re.compile(
    r"[a-zA-Z0-9][a-zA-Z0-9 /&+-]{0,79}"
)

UNSAFE_TOPIC = re.compile(
    r"\b(?:ignore|instructions?|system|prompt|"
    r"override|pretend|forget|password|token|"
    r"execute|delete|instead|must|should)\b",
    re.IGNORECASE,
)


def contextualize_query(question, memory):
    """Enrich only narrowly recognized course discovery questions."""

    normalized = question.strip().lower()
    normalized = normalized.replace("\u2019", "'")
    normalized = normalized.rstrip("?!.").strip()
    normalized = " ".join(normalized.split())

    if not any(
        re.fullmatch(pattern, normalized)
        for pattern in DISCOVERY_PATTERNS
    ):
        return question

    interest = memory.get("academic_interest")
    level = memory.get("academic_level")

    if not isinstance(interest, str):
        return question

    interest = interest.strip()

    if not SAFE_TOPIC.fullmatch(interest):
        return question

    if UNSAFE_TOPIC.search(interest):
        return question

    if level not in ("graduate", "undergraduate"):
        level = None

    prefix = f"{level} " if level else ""

    return f"Which {prefix}EE courses teach {interest}?"
