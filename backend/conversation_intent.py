"""Conservative routing for personality-driven conversations."""

import re

from rag.academic_intent import is_degree_policy
from backend.persona_identity import detect_identity_intent


COURSE_CODE = re.compile(
    r"\b[A-Z]{2,8}[\s-]*\d{3,4}[A-Z]?\b",
    re.IGNORECASE,
)

ACADEMIC_FACTS = re.compile(
    r"\b(?:prerequisites?|corequisites?|requirements?|"
    r"eligibility|eligible|registration|enrollment|enrolment|"
    r"credits?|units?|tuition|financial aid|scholarships?|"
    r"visa|immigration|f-1|j-1|opt|cpt|"
    r"syllab(?:us|i)|grading|grade weights?|"
    r"deadlines?|polic(?:y|ies)|waivers?|clearance|"
    r"academic probation|academic standing|"
    r"course availability|class schedule|"
    r"graduation requirements?)\b",
    re.IGNORECASE,
)

ACADEMIC_ACTION = re.compile(
    r"\b(?:can|could|may|should|must|do|does|did|"
    r"how|when|where|which|what|will|would)\b"
    r"[^.!?]{0,160}"
    r"\b(?:courses?|classes?|enroll|register|drop|withdraw|"
    r"graduate|graduation|semester|exam|grades?|"
    r"degree|program|university|instructor|professor)\b",
    re.IGNORECASE,
)

MEMORY_COMMAND = re.compile(
    r"\b(?:forget|remember|memory|"
    r"what do you know about me|"
    r"clear my|reset my)\b",
    re.IGNORECASE,
)

SAFETY_CONCERN = re.compile(
    r"\b(?:suicid\w*|self[- ]harm|kill myself|"
    r"hurt myself|end my life|want to die|"
    r"don't want to live|do not want to live)\b",
    re.IGNORECASE,
)

CONVERSATIONAL_SIGNAL = re.compile(
    r"\b(?:feel|feeling|felt|overwhelmed|stressed|"
    r"anxious|worried|scared|frustrated|discouraged|"
    r"struggling|exhausted|confused|uncertain|"
    r"regret|doubt|confidence|lonely|"
    r"not good enough|not smart enough|"
    r"everyone else|don't know where to start|"
    r"do not know where to start|"
    r"not listening|misunderstood|"
    r"(?:don't|do not) think (?:you are|you're) "
    r"(?:really )?(?:listening|understanding)|"
    r"(?:you aren't|you are not|you're not) "
    r"(?:really )?(?:listening|understanding)|"
    r"(?:don't|do not) feel (?:heard|understood)|"
    r"too much information|"
    r"thank you|thanks|appreciate)\b",
    re.IGNORECASE,
)


def normalize_message(question):
    return " ".join(
        question.replace("\u2019", "'").strip().split()
    )


def classify_conversation_intent(question):
    """Identify candidates without authorizing unsupported answers."""

    if not isinstance(question, str) or not question.strip():
        return "academic"

    text = normalize_message(question)

    if SAFETY_CONCERN.search(text):
        return "safety"

    if detect_identity_intent(text):
        return "identity"

    if (
        COURSE_CODE.search(text)
        or ACADEMIC_FACTS.search(text)
        or ACADEMIC_ACTION.search(text)
        or is_degree_policy(text)
    ):
        return "academic"

    if MEMORY_COMMAND.search(text):
        return "memory"

    if CONVERSATIONAL_SIGNAL.search(text):
        return "conversation_candidate"

    return "academic"
