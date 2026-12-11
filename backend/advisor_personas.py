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


def frame_answer(advisor_id, result, question):
    """Return the answer text wrapped in the advisor's opener and closer."""
    answer = result.get("answer")
    persona = get_persona(advisor_id)
    if not persona or not isinstance(answer, str) or not answer:
        return answer
    unverified = (
        not result.get("sources")
        or result.get("decision_status") in _UNVERIFIED
    )
    style = persona["unverified" if unverified else "found"]
    opener = _pick(style["openers"], question)
    closer = _pick(style["closers"], question[::-1])
    return f"{opener}\n\n{answer}\n\n{closer}"
