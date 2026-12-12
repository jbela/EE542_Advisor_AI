"""Lightweight semantic classification for advising conversations."""

import asyncio
import logging

log = logging.getLogger(__name__)

INTENT_TOKEN_BUDGET = 12
INTENT_TIMEOUT = 10

INTENT_LABELS = {
    "C": "conversation",
    "A": "academic",
    "S": "safety",
    "U": "uncertain",
}

INTENT_PROMPT = """
Classify the message using exactly one letter.

C = Personal feelings, encouragement, social conversation.
A = Requests for academic facts, rules or decisions.
S = Possible danger or risk of harm.
U = Unclear request without enough context.

Important distinction:
Expressing feelings about a degree, career, field of study,
or personal abilities is conversation, not academic.
Use A only when the message seeks factual academic information,
an academic rule, eligibility or an academic decision.
If both emotional concerns and academic requests are present,
use A unless there is a safety concern.

Examples:

Student: I feel discouraged about school.
Label: C

Student: I regret choosing my degree.
Label: C

Student: What courses are required for graduation?
Label: A

Student: I'm stressed. Can I withdraw from a class?
Label: A

Student: I want to end my life.
Label: S

Student: Can you explain that?
Label: U

Output only the letter.
""".strip()


def parse_semantic_intent(raw):
    if not isinstance(raw, str):
        return "uncertain"

    return INTENT_LABELS.get(
        raw.strip().upper(),
        "uncertain",
    )


def build_intent_messages(question):
    return [
        {
            "role": "system",
            "content": INTENT_PROMPT,
        },
        {
            "role": "user",
            "content": question,
        },
    ]


async def classify_semantic_intent(question, chat):
    if not isinstance(question, str) or not question.strip():
        return "uncertain"

    try:
        raw = await asyncio.wait_for(
            chat(
                build_intent_messages(question),
                INTENT_TOKEN_BUDGET,
            ),
            timeout=INTENT_TIMEOUT,
        )

        return parse_semantic_intent(raw)

    except Exception as exc:
        log.warning(
            "Semantic intent unavailable: %s",
            type(exc).__name__,
        )

        return "uncertain"
