"""Coordinate personality-driven conversation with local inference."""

import asyncio
import logging

from backend.personality_generation import (
    build_conversation_messages,
    parse_conversation_response,
    CONVERSATION_TOKEN_BUDGET,
)
from backend.conversation_intent import classify_conversation_intent
from backend.semantic_intent import (
    classify_semantic_intent,
    classify_continuation_intent,
)
from backend.personality_generation import (
    build_behavioral_messages,
    validate_behavioral_response,
    BEHAVIORAL_TOKEN_BUDGET,
)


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

async def generate_behavioral_conversation(
    advisor_id,
    question,
    chat,
    memory=None,
    history=None,
):
    """Classify intent before generating a personality response."""

    from backend.conversation_intent import classify_contextual_intent
    from backend.conversation_context import prepare_personality_history

    deterministic_intent = classify_contextual_intent(
        question, history
    )

    if deterministic_intent == "safety":
        return {"intent": "safety", "answer": ""}

    if deterministic_intent not in (
        "conversation_candidate",
        "contextual_candidate",
    ):
        return None

    try:
        if deterministic_intent == "contextual_candidate":
            recent = prepare_personality_history(history)

            if not recent or recent[-1]["role"] != "assistant":
                return {"intent": "uncertain", "answer": ""}

            semantic_intent = await classify_continuation_intent(
                question,
                recent[-1]["content"],
                chat,
            )

        else:
            semantic_intent = await classify_semantic_intent(
                question,
                chat,
            )

        if semantic_intent != "conversation":
            return {
                "intent": semantic_intent,
                "answer": "",
            }

        messages = build_behavioral_messages(
            advisor_id,
            question,
            memory,
            history=history,
        )

        if messages is None:
            return None

        raw = await asyncio.wait_for(
            chat(messages, BEHAVIORAL_TOKEN_BUDGET),
            timeout=CONVERSATION_TIMEOUT,
        )

        answer = validate_behavioral_response(raw)

        if answer is None:
            return None

        return {
            "intent": "conversation",
            "answer": answer,
        }

    except Exception as exc:
        log.warning(
            "Behavioral generation unavailable: %s",
            type(exc).__name__,
        )
        return None
