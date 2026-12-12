"""Coordinate personality-driven conversation with local inference."""

import asyncio
import logging

from backend.personality_generation import (
    build_conversation_messages,
    parse_conversation_response,
    CONVERSATION_TOKEN_BUDGET,
)
from backend.conversation_intent import classify_conversation_intent


log = logging.getLogger(__name__)

CONVERSATION_TIMEOUT = 30


async def generate_conversation(
    advisor_id,
    question,
    chat,
    memory=None,
):
    intent = classify_conversation_intent(question)

    if intent == "safety":
        return {
            "intent": "safety",
            "answer": "",
        }

    if intent != "conversation_candidate":
        return None

    try:
        messages = build_conversation_messages(
            advisor_id,
            question,
            memory,
        )

        if messages is None:
            return None

        raw = await asyncio.wait_for(
            chat(messages, CONVERSATION_TOKEN_BUDGET),
            timeout=CONVERSATION_TIMEOUT,
        )

        return parse_conversation_response(raw)

    except Exception as exc:
        log.warning(
            "Personality generation unavailable: %s",
            type(exc).__name__,
        )
        return None
