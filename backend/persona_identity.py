"""Answer narrowly scoped advisor identity questions."""

import re

from config.advisor_profiles import get_profile


PATTERNS = {
    "introduction": (
        r"(?:please )?(?:tell me (?:a little )?about yourself|"
        r"introduce yourself|who are you)"
    ),
    "name": (
        r"(?:what is your name|what's your name)"
    ),
    "hometown": (
        r"(?:where are you from|what is your hometown|"
        r"what's your hometown)"
    ),
    "style": (
        r"(?:what is your advising style|"
        r"what's your advising style|"
        r"what is your personality|"
        r"how do you help students|"
        r"what is your advising philosophy|"
        r"what makes you different from the other advisors)"
    ),
    "role": (
        r"(?:what is your role|what kind of advisor are you|"
        r"are you a graduate advisor|"
        r"are you an undergraduate advisor)"
    ),
    "pronouns": (
        r"(?:what are your pronouns)"
    ),
    "identity": (
        r"(?:are you real|are you human|"
        r"are you an ai|are you a real advisor)"
    ),
}


def detect_identity_intent(question):
    normalized = question.strip().lower()
    normalized = normalized.replace("\u2019", "'")
    normalized = normalized.rstrip("?!.").strip()
    normalized = " ".join(normalized.split())

    normalized = re.sub(
        r"^(?:hi|hello|hey)[!.,]?\s+",
        "",
        normalized,
    )

    for intent, pattern in PATTERNS.items():
        if re.fullmatch(pattern, normalized):
            return intent

    return None


def answer_identity_question(advisor_id, question):
    intent = detect_identity_intent(question)

    if intent is None:
        return None

    profile = get_profile(advisor_id)

    if profile is None or not profile.get("is_demo"):
        return None

    name = profile["name"]
    title = profile["title"]
    department = profile["department"]

    disclosure = (
        "I'm a fictional AI advisor persona, not a human USC advisor."
    )

    if intent == "introduction":
        answer = (
            profile["introduction"]
            + "\n\n"
            + profile["advising_philosophy"]
        )

    elif intent == "name":
        answer = f"My name is {name}."

    elif intent == "hometown":
        answer = (
            f"My fictional profile lists {profile['hometown']} "
            "as my hometown."
        )

    elif intent == "pronouns":
        answer = f"My profile uses {profile['pronouns']} pronouns."

    elif intent == "style":
        preferences = "\n".join(
            f"- {item}"
            for item in profile["communication_preferences"]
        )

        answer = (
            profile["advising_philosophy"]
            + "\n\nMy communication style emphasizes:\n"
            + preferences
        )

    elif intent == "role":
        answer = (
            f"I'm {name}. My fictional advising role is "
            f"{title} in the {department}."
        )

    else:
        answer = f"I'm {name}, a virtual advising companion."

    return answer + "\n\n" + disclosure
