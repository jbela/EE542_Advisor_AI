"""Conservative interpretation of common student prerequisite questions.

This is not a general transcript parser. Only explicit first-person course
completion statements are accepted; omitted courses remain unknown.
"""

import re

from rag.course_lookup import extract_course_codes
from rag.prerequisite_evaluator import normalize_course_code, extract_course_statuses

CODE = r"[A-Z]{2,5}\s*[- ]?\s*\d{3}[A-Z]?"
CODE_RE = re.compile(r"\b" + CODE + r"\b", re.I)

PERSONAL = re.compile(
    r"\b(?:i['’]ve|i\s+(?:have\s+(?:completed|passed|finished|taken|not)|"
    r"had\s+(?:completed|passed|finished|taken)|haven['’]t|didn['’]t|did\s+not|"
    r"passed|took|finished|completed|only\s+(?:completed|passed|taken)|"
    r"already\s+(?:completed|passed|taken))|"
    r"have i (?:met|satisfied)|do i (?:meet|satisfy|qualify)|"
    r"am i (?:eligible|cleared|allowed)|can i (?:take|enroll|register)|"
    r"would i (?:qualify|be eligible)|my (?:completed|courses|prerequisites))",
    re.I,
)

ELIGIBILITY = re.compile(
    r"\b(?:prereq(?:uisites?)?|pre[- ]?reqs?|co-?req(?:uisites?)?|requirements?|eligible|eligibility|"
    r"satisf(?:y|ied)|meet|qualify|can i (?:take|enroll|register)|"
    r"would i (?:qualify|be eligible)|cleared for|allowed to register)\b",
    re.I,
)

TARGET_PATTERNS = [
    re.compile(r"\b(?:prerequisites?|pre[- ]?reqs?|requirements?|eligibility)\s+(?:for|of)\s+(" + CODE + r")\b", re.I),
    re.compile(r"\b(?:take|taking|enroll\s+in|enrolling\s+in|register\s+for|eligible\s+for|qualify\s+for|cleared\s+for|before|for)\s+(" + CODE + r")\b", re.I),
    re.compile(r"\b(" + CODE + r")\s+(?:prerequisites?|requirements?)\b", re.I),
]

POSITIVE = re.compile(r"\b(?:i\s+(?:(?:have\s+)?(?:already\s+|only\s+)?(?:completed|passed|finished|taken)|took)|i['’]ve\s+(?:(?:already|only)\s+)?(?:completed|passed|finished|taken))\s+", re.I)
NEGATIVE = re.compile(r"\b(?:i\s+(?:have\s+not|haven['’]t|did\s+not|didn['’]t)\s+(?:completed|passed|finished|taken|take)|"
                      r"i\s+(?:still\s+)?need\s+to\s+(?:take|complete)|"
                      r"but\s+not|except)\s+", re.I)
# Same-term enrollment ("I'm taking EE 503 this semester"). Only matters for
# corequisites; a course in progress never counts as a completed prerequisite.
CONCURRENT = re.compile(
    r"\b(?:(?:i['’]?m|i\s+am)\s+(?:currently\s+|also\s+)?(?:taking|enrolled\s+in|registered\s+for|"
    r"registering\s+for)|i\s+(?:will|plan\s+to|am\s+going\s+to)\s+(?:also\s+)?"
    r"(?:take|enroll\s+in|register\s+for)(?=\s+" + CODE + r"(?:\s*(?:,|and|or)\s*" + CODE + r")*\s+"
    r"(?:concurrently|at\s+the\s+same\s+time|in\s+the\s+same\s+(?:semester|term)|alongside)))"
    r"\s+", re.I,
)
# Timing words that may follow a same-term course list.
CONCURRENT_TAIL = re.compile(
    r"\b(?:concurrently|at\s+the\s+same\s+time|in\s+the\s+same\s+(?:semester|term)|"
    r"(?:this|next|the\s+same|the\s+current)\s+(?:semester|term)|right\s+now|now|currently|alongside(?:\s+it)?)\b",
    re.I,
)
CONCURRENT_CLAIM = re.compile(
    "(?:" + CONCURRENT.pattern + r")" + CODE + r"(?:\s*(?:,|and|or)\s*" + CODE + r")*",
    re.I,
)
STOP = re.compile(r"\b(?:have i|do i|can i|am i|would i|will i|what are|which|does|did i)\b", re.I)
CONNECTORS = re.compile(r"\b(?:and|or|also|either|both)\b", re.I)


def is_personal_prerequisite(question):
    return bool(PERSONAL.search(question) and ELIGIBILITY.search(question))


def without_status_claims(question):
    """The question minus "I'm taking EE 503 this semester"-style statements.

    The semester in such a statement says when the student takes that
    course, not which semester the question is about.
    """
    text = question.replace("’", "'")
    claim = re.compile(CONCURRENT_CLAIM.pattern + r"(?:\s*" + CONCURRENT_TAIL.pattern + r")?", re.I)
    return claim.sub(" ", text)


def target_course(question):
    """Return an unambiguous requested course; never guess from a course list."""
    # "I'm taking EE 503 this term" describes the student, not the target.
    question = CONCURRENT_CLAIM.sub(" ", question.replace("’", "'"))
    targets = set()
    for pattern in TARGET_PATTERNS:
        for match in pattern.finditer(question):
            code = normalize_course_code(match.group(1))
            if code:
                targets.add(code)
    if len(targets) == 1:
        return next(iter(targets))
    if len(targets) > 1:
        return None
    codes = extract_course_codes(question)
    return codes[0] if len(codes) == 1 else None


def _parse_codes(segment):
    """Strict course-code list, with no claims outside supported grammar."""
    codes = [normalize_course_code(m.group()) for m in CODE_RE.finditer(segment)]
    if not codes or None in codes:
        return None
    remainder = CODE_RE.sub(" ", segment)
    remainder = CONNECTORS.sub(" ", remainder)
    remainder = re.sub(r"[,;\s]", "", remainder)
    if remainder:
        return None
    return set(codes)


def completion_statuses(question):
    """Extract explicit course claims or return None.

    Returns completed and not_completed course sets, plus concurrent
    (same-term) courses when any were mentioned.
    """
    # Keep compatibility with already supported narrow phrasing.
    old = extract_course_statuses(question)
    if old is not None and not CONCURRENT.search(question.replace("’", "'")):
        return old

    text = question.replace("’", "'")
    # Refuse contradictions and unsupported claims rather than infer intent.
    markers = sorted(
        [(m.start(), m.end(), "completed") for m in POSITIVE.finditer(text)]
        + [(m.start(), m.end(), "not_completed") for m in NEGATIVE.finditer(text)]
        + [(m.start(), m.end(), "concurrent") for m in CONCURRENT.finditer(text)]
    )
    if not markers:
        return None
    prefix = text[:markers[0][0]].strip()
    # Context sentences before the claim ("I'm an EE master's student.") are
    # ignored only if they are complete sentences that name no courses.
    head, sep, tail = prefix.rpartition(".")
    if sep and not CODE_RE.search(head):
        prefix = tail.strip()
    if prefix and not re.fullmatch(
        r"(?:if|so|for\s+" + CODE + r"[,:]?|regarding\s+" + CODE + r"[,:]?)",
        prefix, re.I,
    ):
        return None
    found = {"completed": set(), "not_completed": set(), "concurrent": set()}
    for i, (_, end, kind) in enumerate(markers):
        next_start = markers[i + 1][0] if i + 1 < len(markers) else len(text)
        clause = text[end:next_start]
        clause = re.split(r"[.!?]", clause, maxsplit=1)[0]
        clause = STOP.split(clause, maxsplit=1)[0]
        clause = re.split(r"\b(?:but|however|although|yet)\b", clause, maxsplit=1, flags=re.I)[0]
        clause = CONCURRENT_TAIL.sub(" ", clause) if kind == "concurrent" else clause
        codes = _parse_codes(clause.strip())
        if codes is None:
            return None
        found[kind].update(codes)
    completed, incomplete, concurrent = (
        found["completed"], found["not_completed"], found["concurrent"])
    if not (completed or incomplete or concurrent):
        return None
    if completed & incomplete or completed & concurrent:
        return None
    # "concurrent" is present only when a same-term course was mentioned.
    return {key: value for key, value in found.items()
            if key != "concurrent" or value}


def has_personal_prerequisite_intent(question):
    """Distinguish eligibility scenarios from offering questions."""

    if not is_personal_prerequisite(question):
        return False

    if not extract_course_codes(question):
        return False

    return bool(
        POSITIVE.search(question)
        or NEGATIVE.search(question)
        or CONCURRENT.search(question)
        or re.search(
            r"\b(?:prerequisites?|pre[- ]?reqs?|"
            r"eligible|eligibility|qualify|"
            r"satisfy|satisfied|"
            r"meet the requirements|"
            r"without|cleared|"
            r"plan to take|might have passed)\b",
            question,
            re.IGNORECASE,
        )
    )
