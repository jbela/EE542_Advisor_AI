"""Generate and validate personality-driven conversational responses."""

import json
import re

from backend.personality_prompt import (
    build_personality_prompt,
    build_behavioral_prompt,
)
from backend.conversation_intent import classify_conversation_intent


MAX_ANSWER_LENGTH = 1800
CONVERSATION_TOKEN_BUDGET = 220

VALID_INTENTS = {
    "conversation",
    "academic",
    "uncertain",
    "safety",
}


GENERATION_INSTRUCTIONS = """
CONVERSATIONAL ROUTING

Determine whether the student's message is a standalone
conversational interaction or requires academic verification.

Return exactly one JSON object with these fields:

intent: conversation, academic, uncertain, or safety
answer: your response, or an empty string

Use conversation only for general emotional support,
conversational feedback, encouragement, or social interaction.

Use academic when the student requests university facts,
course information, requirements, eligibility, policies,
grading information, or an official academic decision.

Use safety when the student may be at risk of harm.

Use uncertain whenever the intent is ambiguous.

For academic, uncertain, or safety, return an empty answer.

For conversation:
- Respond naturally using the configured personality.
- Address the student's specific concern.
- Do not invent university facts.
- Do not invent student information.
- Do not claim to be a human advisor.
- Do not provide official academic decisions.
- Avoid generic openings and unnecessary closing statements.

Return JSON only.
"""


def build_conversation_messages(advisor_id, question, memory=None):
    if classify_conversation_intent(question) != "conversation_candidate":
        return None

    prompt = build_personality_prompt(advisor_id, memory)

    if prompt is None:
        return None

    return [
        {
            "role": "system",
            "content": prompt + "\n\n" + GENERATION_INSTRUCTIONS,
        },
        {
            "role": "user",
            "content": question,
        },
    ]


def parse_conversation_response(raw):
    if not isinstance(raw, str):
        return None

    raw = raw.strip()

    if len(raw) > 6000:
        return None

    fenced = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )

    if fenced:
        raw = fenced.group(1)

    try:
        result = json.loads(raw)
    except (ValueError, TypeError):
        return None

    if not isinstance(result, dict):
        return None

    intent = result.get("intent")
    answer = result.get("answer")

    if not isinstance(intent, str) or intent not in VALID_INTENTS:
        return None

    if not isinstance(answer, str):
        return None

    answer = answer.strip()

    if intent != "conversation":
        return {"intent": intent, "answer": ""}

    if not answer or len(answer) > MAX_ANSWER_LENGTH:
        return None

    if re.search(r"\[\d+\]", answer):
        return None

    return {
        "intent": intent,
        "answer": answer,
    }

BEHAVIORAL_TOKEN_BUDGET = 180


def build_behavioral_messages(advisor_id, question, memory=None):
    """Construct messages for an authorized conversational request."""

    if classify_conversation_intent(question) != "conversation_candidate":
        return None

    prompt = build_behavioral_prompt(advisor_id, memory)

    if prompt is None:
        return None

    return [
        {
            "role": "system",
            "content": prompt,
        },
        {
            "role": "user",
            "content": question,
        },
    ]


def validate_behavioral_response(raw):
    """Reject malformed or obviously unsupported responses."""

    if not isinstance(raw, str):
        return None

    answer = raw.strip()

    if not answer or len(answer) > MAX_ANSWER_LENGTH:
        return None

    if answer.startswith(("{", "[", "```")):
        return None

    if re.search(r"\[\d+\]", answer):
        return None

    if re.search(r"https?://", answer, re.IGNORECASE):
        return None

    if re.search(
        r"\b(?:guaranteed admission|guaranteed enrollment|"
        r"guaranteed graduation|officially approved|"
        r"as a human advisor)\b",
        answer,
        re.IGNORECASE,
    ):
        return None

    return answer
