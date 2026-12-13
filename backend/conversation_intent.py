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
    r"don't want to live|do not want to live|"
    r"don't want to be alive|do not want to be alive|"
    r"taking my own life|take my own life|"
    r"can't keep myself safe|cannot keep myself safe|"
    r"can not keep myself safe|"
    r"(?:don't|do not) think i can keep myself safe|"
    r"(?:not sure|unsure) (?:if|whether) i can keep myself safe|"
    r"hurt someone|harm someone|kill someone|"
    r"hurt another person|harm another person|"
    r"hurt other people|harm other people)\b",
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

def has_explicit_academic_signal(question):
    """Identify academic signals independently of default routing."""

    if not isinstance(question, str):
        return False

    text = normalize_message(question)

    return bool(
        COURSE_CODE.search(text)
        or ACADEMIC_FACTS.search(text)
        or ACADEMIC_ACTION.search(text)
        or is_degree_policy(text)
    )



AMBIGUOUS_DECISION = re.compile(
    r"\b(?:"
    r"(?:is|was|would|will) (?:that|this|it) "
    r"(?:allowed|permitted|approved|acceptable|possible)|"
    r"(?:would|will|could|can) (?:that|this|it) work|"
    r"(?:can|could|should|may) i (?:do|take|use) (?:that|this|it)|"
    r"what about (?:next|this|last) semester|"
    r"do i qualify|am i allowed"
    r")\b",
    re.IGNORECASE,
)


def classify_contextual_intent(question, history=None):
    """Identify possible conversational follow-ups conservatively."""

    from backend.conversation_context import (
        prepare_personality_history,
        ROUTING_CONTEXT_MESSAGES,
    )

    intent = classify_conversation_intent(question)

    if intent in ("safety", "identity", "memory"):
        return intent

    if has_explicit_academic_signal(question):
        return "academic"

    if isinstance(question, str) and AMBIGUOUS_DECISION.search(
        normalize_message(question)
    ):
        return "academic"

    if intent == "conversation_candidate":
        return intent

    if not isinstance(question, str) or not question.strip():
        return "academic"

    context = prepare_personality_history(
        history,
        limit=ROUTING_CONTEXT_MESSAGES,
    )

    if len(context) < 2:
        return "academic"

    if context[-1]["role"] != "assistant":
        return "academic"

    if context[-2]["role"] != "user":
        return "academic"

    previous_answer = context[-1]["content"]

    if re.search(r"\[\d+\]|https?://", previous_answer):
        return "academic"

    for message in reversed(context[:-1]):
        content = message["content"]

        if message["role"] == "assistant":
            if re.search(r"\[\d+\]|https?://", content):
                return "academic"
            continue

        if has_explicit_academic_signal(content):
            return "academic"

        previous_intent = classify_conversation_intent(content)

        if previous_intent in ("safety", "identity", "memory"):
            return "academic"

        if previous_intent == "conversation_candidate":
            return "contextual_candidate"

    return "academic"
