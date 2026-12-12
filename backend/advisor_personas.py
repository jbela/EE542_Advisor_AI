"""Per-advisor voice for Personal Advisor mode.

A persona changes tone only, never facts. The answer body is left exactly as
the pipeline produced it (deterministic or LLM-generated, with citations);
the persona only adds a short opener and closer around it.

Tone is deliberately not injected into the LLM prompt: with the small local
model, style instructions changed factual answers (e.g. turning "the syllabus
does not specify an AI policy" into "you cannot use ChatGPT").

Advisors without an entry here keep the default assistant voice.
"""

import hashlib

from backend.persona_context import detect_persona_context
from backend.persona_behaviors import BEHAVIORS
from backend.persona_style_retrieval import retrieve_style

PERSONAS = {
    "daniel-brooks": {
        # Used when the answer is backed by retrieved sources.
        "found": {
            "openers": (
                "Good question! Here's what I found.",
                "Happy to help with this one.",
                "Thanks for asking. Here's what I can tell you.",
                "Happy to look into this for you.",
            ),
            "closers": (
                "Let me know if you'd like me to dig into any of this further!",
                "Feel free to ask if anything here is unclear.",
                "If you have any follow-up questions, I'm happy to help.",
            ),
        },
        # Used when nothing could be verified or a person must decide.
        "unverified": {
            "openers": (
                "Thanks for asking. I looked into this for you.",
                "Good question. Here's where things stand.",
                "I checked on this for you.",
            ),
            "closers": (
                "I know that's not a complete answer, but I'm happy to help you "
                "figure out who to reach out to.",
                "If you can share a bit more detail, I'm glad to take another look.",
                "Feel free to ask me anything else in the meantime!",
            ),
        },
    },
    "jennie-park": {
        "found": {
            "openers": (
                "Of course. Let's work through this together.",
                "I'm glad you asked. Let's go over the details.",
                "Let's take a closer look at the information available.",
                "I'd be happy to help you understand your options.",
            ),
            "closers": (
                "If any part of this is unclear, we can go through it together.",
                "I'm happy to help you work through the details at your own pace.",
                "We can work through any remaining questions together.",
                "If you'd like more clarification, I'm here to help.",
            ),
        },
        "unverified": {
            "openers": (
                "I understand that having a clear answer is important.",
                "Let's look at what we can establish so far.",
                "I want to make sure you receive accurate guidance.",
                "Thank you for sharing your question. Here's what I can confirm.",
            ),
            "closers": (
                "We can work through the remaining uncertainty together.",
                "If you have additional information, I'd be happy to review it with you.",
                "It's important to clarify these details before making an academic decision.",
                "I'm happy to help you prepare any questions for your academic advisor.",
            ),
        },
    },
    "arjun-patel": {
        "found": {
            "openers": (
                "Here's what you need to know.",
                "Let's focus on the key information.",
                "Here's the relevant information to help you move forward.",
                "Let's look at the practical details.",
            ),
            "closers": (
                "Use this information to guide your next decision.",
                "If you have another question, we can work through it next.",
                "Keep these details in mind as you plan your next steps.",
                "Let me know if you'd like to explore your options further.",
            ),
        },
        "unverified": {
            "openers": (
                "Here's what we can establish at this point.",
                "Let's separate what is confirmed from what still needs verification.",
                "Here's where things currently stand.",
                "Let's identify what still needs to be clarified.",
            ),
            "closers": (
                "The next step is to resolve the missing information.",
                "Confirm the remaining details before making your decision.",
                "If you provide more information, we can narrow down your options.",
                "Let's establish the missing details before moving forward.",
            ),
        },
    },

}

_UNVERIFIED = {
    "evidence_unavailable",
    "course_not_found",
    "advisor_verification_required",
    "student_context_required",
    "future_availability_unconfirmed",
}


def get_persona(advisor_id):
    return PERSONAS.get(advisor_id) if advisor_id else None


def _pick(options, key):
    # Stable choice per question, so repeated runs give the same text.
    digest = hashlib.sha256(key.encode("utf-8")).digest()
    return options[digest[0] % len(options)]


def _pick_fresh(options, key, recent_answers):
    unused = tuple(
        phrase for phrase in options
        if not any(
            phrase in answer
            for answer in recent_answers
        )
    )

    return _pick(unused or options, key)


def frame_answer(advisor_id, result, question, history=None, memory=None):
    """Return the answer text wrapped in the advisor's opener and closer."""
    answer = result.get("answer")
    persona = get_persona(advisor_id)
    if not persona or not isinstance(answer, str) or not answer:
        return answer
    context = detect_persona_context(question, result)

    style = BEHAVIORS.get(advisor_id, {}).get(context)

    if style is None:
        style = persona[
            "found" if context == "found" else "unverified"
        ]
    recent_answers = [
        message["content"]
        for message in (history or [])
        if isinstance(message, dict)
        and message.get("role") == "assistant"
        and isinstance(message.get("content"), str)
    ][-4:]

    retrieved_style = retrieve_style(
        advisor_id,
        context,
        question,
        recent_answers=recent_answers,
    )

    if retrieved_style is not None:
        style = retrieved_style

    opener = _pick_fresh(
        style["openers"],
        question,
        recent_answers,
    )

    closer = _pick_fresh(
        style["closers"],
        question[::-1],
        recent_answers,
    )

    if (memory or {}).get("response_preference") == "concise":
        return f"{opener}\n\n{answer}"
    return f"{opener}\n\n{answer}\n\n{closer}"

def frame_academic_answer(
    advisor_id,
    result,
    question,
    history=None,
    memory=None,
):
    """Apply optional personality framing without rewriting academic facts."""

    from backend.personality_config import get_personality

    answer = result.get("answer")

    if not isinstance(answer, str) or not answer.strip():
        return answer

    profile = get_personality(advisor_id)

    if profile is None:
        return answer

    if (memory or {}).get("response_preference") == "concise":
        return answer

    context = detect_persona_context(question, result)

    if (
        not result.get("sources")
        or result.get("category") == "specialist_referral"
        or result.get("decision_status") in _UNVERIFIED
        or context in (
            "clarification",
            "unverified",
            "escalation",
        )
    ):
        return answer

    presentation = profile.get("academic_presentation", {})
    style = presentation.get(context, {})

    position = style.get("position", "none")
    phrases = style.get("phrases", [])

    if position == "none" or not phrases:
        return answer

    recent_answers = [
        message["content"]
        for message in (history or [])
        if isinstance(message, dict)
        and message.get("role") == "assistant"
        and isinstance(message.get("content"), str)
    ][-4:]

    available = tuple(
        phrase for phrase in phrases
        if phrase not in answer
        and not any(
            phrase in previous
            for previous in recent_answers
        )
    )

    if not available:
        return answer

    phrase = _pick(available, question)

    if position == "before":
        return f"{phrase}\n\n{answer}"

    if position == "after":
        return f"{answer}\n\n{phrase}"

    return answer
