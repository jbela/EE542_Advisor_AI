"""Classify questions as routine, advisor review, or specialist referral.

routine              the public sources and rule checks can answer it.
advisor_review       a person must decide or plan (waivers, petitions, degree
                     plans), or the sources could not answer it.
specialist_referral  another office or the instructor owns the decision
                     (OIS, OSAS, Registration Services, financial aid, ...).

The category comes from the question's wording and the evidence decision,
never from the LLM. Office names and links come from the institution config,
so the rules stay the same for another school.
"""

import re
from functools import lru_cache

from config.institution_context import get_active_institution

ROUTINE = "routine"
ADVISOR_REVIEW = "advisor_review"
SPECIALIST = "specialist_referral"

# role -> (pattern, reason). Checked in this order; all matches are kept.
SPECIALIST_TOPICS = [
    ("international", re.compile(
        r"\b(?:visa|f-?1|j-?1|i-?20|ds-?2019|sevis|opt|cpt|immigration|"
        r"international students?|reduced course load|rcl|maintain(?:ing)? (?:my )?status|"
        r"work (?:permit|authorization)|off[- ]campus (?:job|work))\b"),
     "Immigration and visa status decisions belong to OIS."),
    ("accessibility", re.compile(
        r"\b(?:accommodations?|disabilit(?:y|ies)|accessibility|osas|"
        r"extra time (?:on|for) (?:exams?|tests?)|testing accommodations?)\b"),
     "Accommodations are approved by OSAS."),
    ("financial_aid", re.compile(
        r"\b(?:financial aid|scholarships?|fafsa|grants?|student loans?|tuition|"
        r"billing|refunds?|work[- ]study)\b"),
     "Aid, tuition and billing questions belong to the financial aid office."),
    ("wellbeing", re.compile(
        r"\b(?:mental health|counseling|counsell?or|anxiety|depress(?:ed|ion)|"
        r"overwhelmed|crisis|burn(?:ed|t)? ?out|well-?being)\b"),
     "Student Health provides counseling and mental health support."),
    ("registration", re.compile(
        r"\b(?:registration hold|holds? on my (?:account|registration)|transcripts?|"
        r"enrollment verification|late (?:add|drop)|withdraw(?:al|ing)?|"
        r"leave of absence)\b"),
     "Holds, transcripts and withdrawals are processed by Registration Services."),
    ("instructor", re.compile(
        r"\b(?:extensions?|make-?up (?:exam|midterm|final|quiz)|"
        r"miss(?:ed)? (?:the |an |my )?(?:exam|midterm|final|quiz)|regrade|"
        r"grade (?:dispute|appeal)|dispute (?:my|a) grade|incomplete grade|"
        r"letter of recommendation|recommendation letter|"
        r"join (?:a|your|the|their) (?:lab|research group))\b"),
     "Course-specific exceptions are decided by the instructor."),
]

ADVISOR_TOPICS = re.compile(
    r"\b(?:waive|waiver|substitut(?:e|ion)|transfer credits?|equivalen(?:t|cy)|"
    r"petitions?|exceptions?|override|overload|more than \d+ units|"
    r"d-?clearance|count(?:s)? (?:toward|towards|for) my|double[- ]count|"
    r"degree (?:plan|progress|audit|requirements?)|graduat(?:e|ion) (?:on time|check|requirements?)|"
    r"can i graduate|switch (?:to )?(?:my )?(?:program|major|track|degree)|"
    r"change (?:my )?(?:major|program|track)|plan my (?:schedule|semester|courses)|"
    r"directed research|thesis option|course plan)\b"
)

# Evidence decisions that mean a person has to look at the question.
ADVISOR_DECISIONS = {
    "advisor_verification_required",
    "student_context_required",
    "no_enrollment_guarantee",
}
UNANSWERED_DECISIONS = {
    "course_not_found",
    "evidence_unavailable",
    "future_availability_unconfirmed",
}

GRADUATE = re.compile(r"\b(?:master'?s|m\.?s\.?|graduate|grad student|ph\.?d)\b")
UNDERGRADUATE = re.compile(
    r"\b(?:undergrad(?:uate)?|b\.?s\.?|bachelor'?s|freshman|sophomore|junior|senior)\b")
COURSE_NUMBER = re.compile(r"\b[a-z]{2,5}\s*-?\s*(\d)\d{2}[a-z]?\b")


@lru_cache(maxsize=1)
def _offices():
    return get_active_institution().get("referral_offices", {})


def _office(role, reason):
    office = _offices().get(role)
    if not office:
        return None
    return {"role": role, "name": office["name"], "short": office.get("short") or office["name"],
            "url": office.get("url"), "reason": reason}


def advising_roles(question):
    """Graduate or undergraduate advising, from the wording or course level."""
    q = question.lower()
    grad, undergrad = bool(GRADUATE.search(q)), bool(UNDERGRADUATE.search(q))
    if grad != undergrad:
        return ["advising_graduate"] if grad else ["advising_undergraduate"]
    levels = {int(m.group(1)) for m in COURSE_NUMBER.finditer(q)}
    if levels and all(level >= 5 for level in levels):
        return ["advising_graduate"]
    if levels and all(level < 5 for level in levels):
        return ["advising_undergraduate"]
    return ["advising_graduate", "advising_undergraduate"]


def classify_question(question, decision_status=None):
    """Return the category, the reason, and the offices to refer to."""
    q = question.lower().replace("’", "'")
    referrals = []
    for role, pattern, reason in SPECIALIST_TOPICS:
        if pattern.search(q):
            office = _office(role, reason)
            if office:
                referrals.append(office)
    specialist = bool(referrals)

    advisor_reason = None
    if ADVISOR_TOPICS.search(q):
        advisor_reason = "This needs an advisor's decision or a personal plan."
    elif decision_status in ADVISOR_DECISIONS:
        advisor_reason = "The sources cannot settle this; an advisor has to decide."
    elif decision_status in UNANSWERED_DECISIONS and not specialist:
        advisor_reason = "The public sources do not answer this."

    # A specialist question that also asks for a waiver or plan needs both.
    if advisor_reason:
        for role in advising_roles(q):
            office = _office(role, advisor_reason)
            if office:
                referrals.append(office)

    if specialist:
        category, reason = SPECIALIST, referrals[0]["reason"]
    elif advisor_reason:
        category, reason = ADVISOR_REVIEW, advisor_reason
    else:
        category, reason = ROUTINE, "Answerable from public USC sources and rule checks."
    return {"category": category, "reason": reason, "referrals": referrals}


def referral_text(triage, answer):
    """A short 'who to contact' note, skipping offices the answer already names."""
    if triage["category"] == ROUTINE:
        return None
    text = (answer or "").lower()
    lines = []
    for office in triage["referrals"]:
        if office["short"].lower() in text or office["name"].lower() in text:
            continue
        name = f"[{office['name']}]({office['url']})" if office["url"] else office["name"]
        lines.append(f"- {name}")
    if not lines:
        return None
    heading = ("**Who decides this:**" if triage["category"] == SPECIALIST
               else "**Ask an advisor to confirm:**")
    return heading + "\n" + "\n".join(lines)
