"""Bounded conversation context for Personal Advisor mode."""

MAX_MESSAGES = 12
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
