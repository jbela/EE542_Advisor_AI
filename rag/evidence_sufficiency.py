"""Conservative evidence-sufficiency checks for academic advising."""

import re

_TIME_WORDS = r"(?:next|this|the|my|upcoming|following|fall|spring|summer|semester|term|year)\b"
_TOPIC = re.compile(
    r"\b(?:interested in|interest in|passionate about|curious about|"
    r"focus(?:ing)? on|specializ(?:e|ing) in|career in|related to|"
    r"(?:courses?|classes|take)\s+(?:in|on|about|for|covering))\s+"
    r"(?!" + _TIME_WORDS + r")[a-z]{3,}"
)


def _names_topic(q):
    return bool(_TOPIC.search(q))


def classify_evidence(question, results):
    """
    Classify whether retrieved evidence supports an advising decision.

    This does not grant approvals or determine student eligibility.
    """

    q = question.lower()
    results = results or []

    if re.search(
        r"\b(guaranteed|guarantee)\b",
        q
    ):
        return {
            "decision_status": "no_enrollment_guarantee",
            "evidence_sufficient": False,
            "reason": (
                "Course prerequisites do not establish "
                "guaranteed enrollment."
            )
        }

    if re.search(
        r"\b(substitute|substitution|transfer credit|"
        r"equivalency|waive|waiver)\b",
        q
    ):
        return {
            "decision_status": "advisor_verification_required",
            "evidence_sufficient": False,
            "reason": (
                "A substitution or waiver decision requires "
                "verification by an authorized USC office."
            )
        }

    # A topic ("I'm interested in cloud computing") makes this a discovery
    # question the catalog can answer; only bare planning needs more context.
    if re.search(
        r"\b(which|what)\s+(courses?|classes)\s+should\s+i\s+take\b",
        q
    ) and not _names_topic(q):
        return {
            "decision_status": "student_context_required",
            "evidence_sufficient": False,
            "missing_information": [
                "degree_program",
                "completed_courses",
                "academic_interests",
                "intended_semester"
            ]
        }

    if re.search(
        r"\b(will|definitely|guaranteed)\b.*"
        r"\b(offered|available|listed)\b",
        q
    ):
        if not any(
            r.get("availability_status") == "listed"
            and r.get("requested_term_checked") is True
            for r in results
        ):
            return {
                "decision_status": "future_availability_unconfirmed",
                "evidence_sufficient": False,
                "reason": (
                    "No collected official listing confirms "
                    "availability for the requested semester."
                )
            }

    if not results:
        return {
            "decision_status": "course_not_found",
            "evidence_sufficient": False,
            "reason": "No matching verified course evidence was retrieved."
        }

    return {
        "decision_status": "evidence_available",
        "evidence_sufficient": True
    }
