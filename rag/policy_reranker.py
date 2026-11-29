"""Evidence-aware reranking for USC academic policy documents."""

import re


POLICY_CATEGORIES = {
    "undergraduate",
    "graduate",
    "international",
    "shared",
}


def detect_policy_intent(question):
    q = question.lower()

    if re.search(
        r"\b(f-?1|j-?1|visa|immigration|"
        r"international students?|ois|"
        r"maintain(?:ing)? (?:my |their )?status)\b",
        q,
    ):
        if re.search(
            r"\b(reduced course load|fewer units|"
            r"less than full.time|part.time)\b",
            q,
        ):
            return "reduced_course_load"

        return "international_status"

    if re.search(
        r"\b(reduced course load|fewer units)\b",
        q,
    ):
        return "reduced_course_load"

    if re.search(
        r"\b(d.clearance|department clearance|"
        r"registration clearance)\b",
        q,
    ):
        return "clearance"

    if re.search(
        r"\b(master'?s?|graduate|ms degree|m\.s\.)\b",
        q,
    ):
        return "graduate"

    if re.search(
        r"\b(undergraduate|bachelor'?s?|bs degree|b\.s\.)\b",
        q,
    ):
        return "undergraduate"

    if re.search(
        r"\b(degree progress|degree audit|"
        r"graduation progress)\b",
        q,
    ):
        return "degree_progress"

    if re.search(
        r"\b(registration deadline|register by|"
        r"last day to register|registration calendar)\b",
        q,
    ):
        return "registration_calendar"

    return "general"


INTENT_PREFERENCES = {
    "reduced_course_load": {
        "international": 0.015,
    },
    "international_status": {
        "international": 0.015,
    },
    "clearance": {
        "graduate": 0.010,
        "shared": 0.005,
    },
    "graduate": {
        "graduate": 0.015,
    },
    "undergraduate": {
        "undergraduate": 0.015,
    },
    "degree_progress": {
        "shared": 0.010,
    },
    "registration_calendar": {
        "shared": 0.010,
    },
}


TITLE_PREFERENCES = {
    "reduced_course_load": (
        "reduced course load",
    ),
    "international_status": (
        "maintaining status",
    ),
    "clearance": (
        "registration",
    ),
    "graduate": (
        "graduate",
        "master",
    ),
    "undergraduate": (
        "undergraduate",
        "bachelor",
    ),
    "degree_progress": (
        "degree progress",
    ),
    "registration_calendar": (
        "registration calendar",
    ),
}


def rerank_policies(question, results, top_k=5):
    """Rerank retrieved policy evidence without altering source metadata."""

    if top_k <= 0:
        return []

    intent = detect_policy_intent(question)

    preferences = INTENT_PREFERENCES.get(intent, {})
    title_terms = TITLE_PREFERENCES.get(intent, ())

    ranked = []

    for position, doc in enumerate(results):
        original_score = float(doc.get("score") or 0)

        category = str(
            doc.get("category") or ""
        ).lower()

        title = str(
            doc.get("title") or ""
        ).lower()

        if category not in POLICY_CATEGORIES:
            ranked.append(
                (original_score, position, doc)
            )
            continue

        category_bonus = preferences.get(category, 0.0)

        title_bonus = 0.0

        if any(term in title for term in title_terms):
            title_bonus = 0.025

        adjusted_score = (
            original_score
            + category_bonus
            + title_bonus
        )

        ranked.append(
            (adjusted_score, position, doc)
        )

    ranked.sort(
        key=lambda item: (-item[0], item[1])
    )

    return [
        {
            **doc,
            "rerank_score": score,
            "rerank_intent": intent,
        }
        for score, _, doc in ranked[:top_k]
    ]
