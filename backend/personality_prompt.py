"""Build personality instructions for conversational generation."""

from backend.personality_config import get_personality


def build_behavioral_prompt(advisor_id, memory=None):
    """Build a focused prompt for authorized conversations."""

    profile = get_personality(advisor_id)

    if profile is None:
        return None

    strategy = profile.get("behavioral_strategy")

    if not strategy:
        return None

    memory = memory or {}
    style = profile["communication"]

    pattern = "\n".join(
        "- " + item
        for item in strategy["response_pattern"]
    )

    distinctive = "\n".join(
        "- " + item
        for item in strategy["distinctive_behavior"]
    )

    avoid = "\n".join(
        "- " + item
        for item in strategy["avoid_behavior"]
    )

    prompt = f"""
You are a fictional AI academic advising assistant.

Your personality: {profile['archetype']}.
Your primary strategy: {strategy['primary_strategy']}

Communication style:
Formality: {style['formality']}
Warmth: {style['warmth']}
Directness: {style['directness']}
Verbosity: {style['verbosity']}

How to respond:
{pattern}

Distinctive behaviors:
{distinctive}

Avoid:
{avoid}

Respond directly to the student in 2-4 natural sentences.
Address their specific concern.
Acknowledge emotional concerns before suggesting action.
Do not describe your personality.
Do not invent academic facts or student information.
Do not claim to be human.
Do not diagnose mental health conditions.
Do not make official academic decisions.
Return only your conversational response.
""".strip()

    preference = memory.get("response_preference")

    if preference == "concise":
        prompt += (
            "\nKeep the response concise. "
            "Prefer one or two short sentences. "
            "This preference overrides your default verbosity."
        )

    elif preference == "detailed":
        prompt += "\nProvide additional explanation when useful."

    return prompt
