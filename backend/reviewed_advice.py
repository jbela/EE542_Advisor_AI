"""Conservative reuse of curated course-selection guidance."""

import json
import os
import re
from datetime import date

from backend.review_store import ReviewStore
from rag.course_lookup import extract_course_codes, lookup_course
from rag.course_query import resolve_terms


def _profile(question):
    """Recognize the explicit background supported by this first example."""
    q = " ".join(question.lower().replace("’", "'").split())

    # Avoid treating explicitly negated interests or skills as positive facts.
    if re.search(
        r"\b(?:not|no longer)\s+(?:interested|comfortable|familiar)"
        r"|\b(?:don't|do not)\s+know"
        r"|\b(?:no|without)\s+c\s*\+\+",
        q,
    ):
        return None

    requirements = [
        r"\bece\b",
        r"\b(?:master'?s?|graduate)\b",
        r"c\s*\+\+",
        r"\b(?:limited|little|basic|no)\s+python\b"
        r"|\bnew to python\b",
        r"\bprojects?\b",
        r"\b(?:courses?|classes|electives?)\b",
        r"\b(?:recommend|suggest|consider|choose|take|which|what)\b",
    ]

    if not all(re.search(pattern, q) for pattern in requirements):
        return None

    goals = {
        name
        for name, pattern in {
            "backend": r"\bback[- ]?end\b",
            "cloud": r"\bcloud\b",
            "ai": r"\b(?:ai|artificial intelligence|machine learning)\b",
            "embedded": r"\bembedded\b",
            "security": r"\b(?:security|cybersecurity)\b",
        }.items()
        if re.search(pattern, q)
    }

    return frozenset(goals) if goals else None


def find_reviewed_advice(
    question,
    *,
    institution_id,
    include_demo=False,
    on_date=None,
):
    profile = _profile(question)

    if profile is None:
        return None

    # Named-course facts and eligibility questions keep their existing routes.
    if extract_course_codes(question):
        return None

    if re.search(
        r"\b(?:prerequisites?|corequisites?|eligible|eligibility|"
        r"waivers?|guarantee|register|enroll)\b",
        question,
        re.IGNORECASE,
    ):
        return None

    # Require one explicitly identified semester for this first version.
    terms = resolve_terms(question)

    if len(terms) != 1:
        return None

    term_code = terms[0]
    when = on_date or date.today()
    allow_demo = (
        include_demo
        and os.getenv("ALLOW_ADVISOR_EMAIL_DEMO") == "1"
    )

    store = ReviewStore()

    with store._database() as connection:
        rows = connection.execute(
            """
            SELECT k.knowledge_id, k.payload
            FROM advisor_knowledge AS k
            JOIN review_replies AS r
                ON r.gmail_message_id = k.source_reply_id
            JOIN review_requests AS q
                ON q.request_id = r.request_id
            WHERE k.active = 1
              AND k.institution_id = ?
              AND q.institution_id = ?
              AND q.status = 'answered'
              AND NOT EXISTS (
                  SELECT 1 FROM review_replies AS newer
                  WHERE newer.request_id = r.request_id
                    AND (
                        newer.received_ms > r.received_ms
                        OR (
                            newer.received_ms = r.received_ms
                            AND newer.gmail_message_id
                                > r.gmail_message_id
                        )
                    )
              )
            """,
            (institution_id, institution_id),
        ).fetchall()

    matches = []

    for row in rows:
        item = json.loads(row["payload"])

        if (
            item.get("topic") != "course_selection"
            or item.get("term_code") != term_code
            or item.get("department") != "ECE"
            or item.get("audience") != "graduate"
            or item.get("institution_id") != institution_id
        ):
            continue

        if item.get("is_demo") and not allow_demo:
            continue

        start = date.fromisoformat(item["effective_from"])
        end = date.fromisoformat(item["effective_until"])

        if not start <= when <= end:
            continue

        if _profile(item["question"]) != profile:
            continue

        # Confirm that the recommended course is in the requested-term data.
        course = lookup_course(
            item["course_code"],
            term_code,
            institution_id=institution_id,
        )

        if course is None:
            continue

        matches.append((row["knowledge_id"], item))

    # Multiple applicable records need reconciliation before automatic reuse.
    if len(matches) != 1:
        return None

    knowledge_id, item = matches[0]
    is_demo = item["is_demo"]

    heading = (
        "**Demo: previously reviewed advising guidance**"
        if is_demo
        else "**Previously reviewed advising guidance**"
    )

    display_answer = re.sub(
        r"^DEMO ONLY[^\n]*(?:\n+|$)",
        "",
        item["answer"],
        count=1,
        flags=re.IGNORECASE,
    ).strip()

    return {
        "answer": f"{heading} [1]\n\n{display_answer}",
        "sources": [{
            "id": f"reviewed_{knowledge_id}",
            "document_id": knowledge_id,
            "source_type": "advisor_email",
            "title": "Reviewed course-selection guidance",
            "url": None,
            "notice_title": "Reused advising guidance",
            "notice_text": item["answer"],
            "is_demo": is_demo,
            "term_code": term_code,
        }],
        "status": "demo" if is_demo else "reviewed",
        "decision_status": "evidence_available",
        "answer_source": "reviewed_advice",
        "invalid_citations": [],
        "missing_citations": False,
        "citations_required": False,
    }