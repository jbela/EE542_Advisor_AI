"""Conservative validation of generated student coursework claims."""

import re

from rag.student_question import completion_statuses
from rag.prerequisite_evaluator import normalize_course_code


COURSE_CODE = r"[A-Z]{2,5}\s*[- ]?\s*\d{3}[A-Z]?"

COMPLETION_CLAIM = re.compile(
    r"\b(?:you(?:\s+have|'ve)?|"
    r"the\s+student(?:\s+has)?|"
    r"this\s+student(?:\s+has)?)\s+"
    r"(?:already\s+)?"
    r"(?:completed|passed|finished|taken|took)"
    r"(?:\s+and\s+demonstrated\s+"
    r"(?:strong\s+)?proficiency\s+in)?\s+"
    r"(?P<courses>"
    r"(?:(?:the\s+)?(?:prerequisite\s+)?courses?\s+)?"
    r"(?:such\s+as\s+)?"
    + COURSE_CODE +
    r"(?:\s*(?:,\s*(?:and\s+|or\s+)?|and\s+|or\s+)"
    + COURSE_CODE + r")*)",
    re.IGNORECASE,
)


CONDITIONAL_PREFIX = re.compile(
    r"\b(?:if|assuming|provided that|suppose|whether)\b",
    re.IGNORECASE,
)


def unsupported_completion_claims(answer, question):
    """Return explicitly claimed completed courses not supported by the user."""

    if not isinstance(answer, str):
        return set()

    statuses = completion_statuses(question) if isinstance(question, str) else None

    reported = set()

    if statuses:
        reported = set(statuses.get("completed", set()))

    answer = answer.replace("\u2019", "'")

    unsupported = set()

    for match in COMPLETION_CLAIM.finditer(answer):
        prefix = answer[:match.start()]
        prefix = re.split(r"[.!?;\n]", prefix)[-1]

        if CONDITIONAL_PREFIX.search(prefix):
            continue

        codes = {
            normalize_course_code(code)
            for code in re.findall(
                COURSE_CODE,
                match.group("courses"),
                re.IGNORECASE,
            )
        }

        unsupported.update(
            code for code in codes
            if code and code not in reported
        )

    return unsupported
