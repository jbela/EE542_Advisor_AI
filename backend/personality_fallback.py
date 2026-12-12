"""Shared fallback responses for conversational advising."""

from backend.persona_conversation import answer_conversation_message


SAFETY_RESPONSE = (
    "I'm sorry you're going through something this difficult. "
    "Your safety matters more than any academic decision right now. "
    "I'm an AI advising assistant, not a mental health professional. "
    "If you might hurt yourself or someone else, "
    "or are in immediate danger, "
    "please contact your local emergency services. "
    "If possible, reach out to someone you trust who can stay with you, "
    "or contact a local crisis support service. "
    "Are you safe right now?"
)


CLARIFICATION_RESPONSE = (
    "I want to make sure I understand what you need. "
    "Could you tell me a little more about your main concern?"
)


def safety_response():
    return SAFETY_RESPONSE


def conversation_fallback(advisor_id, question, history=None):
    """Reuse existing conversational behavior when available."""

    existing = answer_conversation_message(
        advisor_id,
        question,
        history=history,
    )

    if existing is not None:
        return existing

    return CLARIFICATION_RESPONSE
