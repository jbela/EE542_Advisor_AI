"""Bounded conversation context for Personal Advisor mode."""

MAX_MESSAGES = 60
MAX_MESSAGE_CHARS = 2000


def prepare_conversation_context(messages):
    """Return recent valid messages without unrelated metadata."""

    if not isinstance(messages, list):
        return []

    context = []

    for message in messages:
        if not isinstance(message, dict):
            continue

        role = message.get("role")
        content = message.get("content")

        if role not in ("user", "assistant"):
            continue

        if not isinstance(content, str):
            continue

        if message.get("status") == "error":
            continue

        content = content.strip()

        if not content:
            continue

        context.append({
            "role": role,
            "content": content[:MAX_MESSAGE_CHARS],
        })

    return context[-MAX_MESSAGES:]


PERSONALITY_CONTEXT_MESSAGES = 4
ROUTING_CONTEXT_MESSAGES = 12
PERSONALITY_CONTEXT_CHARS = 500


def prepare_personality_history(messages, limit=PERSONALITY_CONTEXT_MESSAGES):
    """Prepare bounded recent context without restoring forgotten history."""

    from backend.persona_conversation import CLEAR_COMMANDS

    history = prepare_conversation_context(messages)
    context = []
    forget_requested = False

    for message in history:
        content = message["content"]

        normalized = " ".join(
            content.lower()
            .replace("\u2019", "'")
            .rstrip(".!?")
            .split()
        )

        if message["role"] == "user" and normalized in CLEAR_COMMANDS:
            context.clear()
            forget_requested = True
            continue

        if forget_requested and message["role"] == "assistant":
            continue

        context.append({
            "role": message["role"],
            "content": content[:PERSONALITY_CONTEXT_CHARS],
        })

    return context[-limit:]
