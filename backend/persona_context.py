"""Detect communication context without changing academic decisions."""

import re


STRESS_PATTERN = re.compile(
    r"\b(?:worried|anxious|overwhelmed|stressed|"
    r"frustrated|scared|nervous|panicking|"
    r"discouraged|struggling|concerned)\b"
    r"|\bi (?:do not|don't) know what to do\b",
    re.IGNORECASE,
)

PLANNING_PATTERN = re.compile(
    r"\b(?:plan my|planning my|course plan|"
    r"degree plan|study plan|plan ahead|"
    r"what should i take|which courses should i take|"
    r"help me choose|help me plan)\b",
    re.IGNORECASE,
)

CLARIFICATION_STATUSES = {
    "student_context_required",
    "catalogue_context_required",
}

ESCALATION_STATUSES = {
    "advisor_verification_required",
    "no_enrollment_guarantee",
}

UNVERIFIED_STATUSES = {
    "evidence_unavailable",
    "course_not_found",
    "future_availability_unconfirmed",
    "catalogue_evidence_unavailable",
    "outside_collected_departments",
    "unknown",
}


def detect_persona_context(question, result):
    """Return a communication context, not an academic decision."""

    status = result.get("decision_status")

    if result.get("category") == "specialist_referral":
        return "escalation"

    if status in ESCALATION_STATUSES:
        return "escalation"

    if status in CLARIFICATION_STATUSES:
        return "clarification"

    if not result.get("sources") and status in {
        "satisfied", "not_satisfied"
    }:
        return "unverified"

    if status == "not_satisfied":
        return "not_satisfied"

    if status == "satisfied":
        return "satisfied"

    if STRESS_PATTERN.search(question):
        return "stressed"

    if not result.get("sources") or status in UNVERIFIED_STATUSES:
        return "unverified"

    if PLANNING_PATTERN.search(question):
        return "planning"

    return "found"
