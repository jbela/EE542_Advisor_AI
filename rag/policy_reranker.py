"""Evidence-aware reranking for academic policy documents."""

import re
from rag.academic_intent import detect_academic_level


POLICY_CATEGORIES = {
    "undergraduate",
    "graduate",
    "international",
    "shared",
}


INTENT_PATTERNS = {
    "reduced_course_load": (
        r"\b(reduced course load|fewer units|"
        r"less than full.time|part.time|final semester)\b"
    ),
    "international_status": (
        r"\b(f-?1|j-?1|visa|immigration|"
        r"international students?|ois|student status|"
        r"maintaining status)\b"
    ),
    "accommodations": (
        r"\b(accommodations?|accessibility|"
        r"disability services|osas)\b"
    ),
    "clearance": (
        r"\b(d[- ]?clearance|department clearance|"
        r"registration clearance)\b"
    ),
    "degree_progress": (
        r"\b(degree progress|degree audit|"
        r"graduation progress)\b"
    ),
    "registration_calendar": (
        r"\b(registration deadline|register by|"
        r"last day to register|registration calendar)\b"
    ),
}


INTENT_PREFERENCES = {
    "reduced_course_load": {"international": 0.008},
    "international_status": {"international": 0.008},
    "clearance": {"graduate": 0.004, "shared": 0.004},
    "graduate": {"graduate": 0.008},
    "undergraduate": {"undergraduate": 0.008},
    "degree_progress": {"shared": 0.020, "international": -0.020},
    "registration_calendar": {"shared": 0.004},
    "accommodations": {"shared": 0.004},
}


TITLE_PREFERENCES = {
    "reduced_course_load": ("reduced course load",),
    "international_status": ("maintaining status",),
    "clearance": ("registration",),
    "graduate": ("graduate", "master"),
    "undergraduate": ("undergraduate", "bachelor"),
    "degree_progress": ("degree progress", "degree audit", "stars report"),
    "registration_calendar": ("registration calendar",),
    "accommodations": ("accommodation", "accommodations", "accessibility"),
}


PASSAGE_PREFERENCES = {
    "reduced_course_load": (
        "reduced course load",
        "final semester",
        "authorization",
        "approval",
        "full-time enrollment",
    ),
    "international_status": (
        "full-time enrollment",
        "immigration documents",
        "minimum unit requirements",
        "change of address",
        "mode of instruction",
        "employment authorization",
    ),
    "accommodations": (
        "application",
        "documentation",
        "how to register",
        "action steps",
        "meet with",
        "review your request",
        "accommodation letters",
    ),
    "degree_progress": (
        "degree audit",
        "degree requirements",
        "degree completion",
        "academic progress",
        "remaining requirements",
        "stars report",
        "access their",
        "academic record",
        "program of study",
    ),
    "graduate": (
        "degree requirements",
        "required units",
        "minimum units",
        "course requirements",
        "grade point average",
        "curriculum",
    ),
    "undergraduate": (
        "degree requirements",
        "required units",
        "course requirements",
        "curriculum",
    ),
    "clearance": (
        "clearance",
        "request",
        "registration",
        "approval",
    ),
    "registration_calendar": (
        "deadline",
        "last day",
        "registration",
    ),
}


STOPWORDS = {
    "a", "an", "the", "i", "my", "me", "you",
    "your", "how", "what", "which", "where",
    "when", "can", "could", "should", "do",
    "does", "is", "are", "to", "of", "for",
    "in", "on", "and", "or", "with", "at",
    "be", "it", "that", "this",
}


def contains_phrase(text, phrase):
    return bool(
        re.search(
            rf"\b{re.escape(phrase)}\b",
            text,
            re.IGNORECASE,
        )
    )


def tokenize(text):
    return {
        word
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if word not in STOPWORDS
    }




def detect_policy_intent(question):
    for intent, pattern in INTENT_PATTERNS.items():
        if re.search(pattern, question, re.IGNORECASE):
            return intent

    return detect_academic_level(question) or "general"


def passage_bonus(question, text, intent):
    query_words = tokenize(question)
    passage_words = tokenize(text)

    overlap = len(query_words & passage_words)

    lexical_bonus = (
        0.008 * overlap / max(len(query_words), 1)
    )

    matches = sum(
        contains_phrase(text, phrase)
        for phrase in PASSAGE_PREFERENCES.get(intent, ())
    )

    topic_bonus = min(matches * 0.004, 0.020)

    return lexical_bonus + topic_bonus


def passage_similarity(first, second):
    a = tokenize(first)
    b = tokenize(second)

    if not a or not b:
        return 0.0

    return len(a & b) / len(a | b)


def rerank_policies(question, results, top_k=5):
    """Rank compatible and relevant policy passages."""

    if top_k <= 0:
        return []

    intent = detect_policy_intent(question)
    level = detect_academic_level(question)

    preferences = INTENT_PREFERENCES.get(intent, {})
    title_terms = TITLE_PREFERENCES.get(intent, ())

    ranked = []

    for position, doc in enumerate(results):
        original_score = float(doc.get("score") or 0)

        category = str(
            doc.get("category") or ""
        ).lower()

        title = str(doc.get("title") or "")
        text = str(doc.get("text") or "")

        if category not in POLICY_CATEGORIES:
            ranked.append(
                (original_score, position, doc)
            )
            continue

        document_level = doc.get("academic_level")

        if not document_level and category in (
            "graduate", "undergraduate"
        ):
            document_level = category

        if (
            level
            and document_level in (
                "graduate", "undergraduate"
            )
            and document_level != level
        ):
            continue

        category_bonus = preferences.get(category, 0.0)

        title_bonus = (
            0.008
            if any(
                contains_phrase(title, term)
                for term in title_terms
            )
            else 0.0
        )

        level_bonus = (
            0.006
            if level and document_level == level
            else 0.0
        )

        adjusted_score = (
            original_score
            + category_bonus
            + title_bonus
            + level_bonus
            + passage_bonus(question, text, intent)
        )

        ranked.append(
            (adjusted_score, position, doc)
        )

    selected = []

    while ranked and len(selected) < top_k:

        def selection_score(item):
            score, position, doc = item

            redundancy = max(
                (
                    passage_similarity(
                        doc.get("text", ""),
                        previous.get("text", ""),
                    )
                    for previous in selected
                ),
                default=0.0,
            )

            return (
                score - 0.010 * redundancy,
                -position,
            )

        best = max(ranked, key=selection_score)
        ranked.remove(best)

        score, _, doc = best

        selected.append({
            **doc,
            "rerank_score": score,
            "rerank_intent": intent,
        })

    return selected
