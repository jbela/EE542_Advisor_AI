"""Extract explicitly reported student preferences from recent messages."""

import re


GRADUATE_PATTERN = re.compile(
    r"(?:i am|i'm)\s+(?:a\s+)?"
    r"(?:master'?s|graduate|phd|doctoral)\s+student",
    re.IGNORECASE,
)

UNDERGRADUATE_PATTERN = re.compile(
    r"(?:i am|i'm)\s+(?:an?\s+)?"
    r"(?:undergraduate|bachelor'?s)\s+student",
    re.IGNORECASE,
)

COMBINED_PROFILE_PATTERN = re.compile(
    r"(?:i am|i'm)\s+(?:an?\s+)?"
    r"(?P<level>master'?s|graduate|phd|doctoral|"
    r"undergraduate|bachelor'?s)\s+student"
    r"(?:\s*,?\s+and\s+(?:i am|i'm))?"
    r"\s+interested in\s+"
    r"(?P<interest>[^.!?\n]{1,120})",
    re.IGNORECASE,
)


INTEREST_PATTERN = re.compile(
    r"(?:i think\s+)?(?:i am|i'm)\s+(?:more\s+)?interested in\s+"
    r"([^.!?\n]{1,120})",
    re.IGNORECASE,
)

CAREER_PATTERN = re.compile(
    r"(?:i want to work in|my career goal is)\s+"
    r"([^.!?\n]{1,120})",
    re.IGNORECASE,
)

SHORT_PATTERN = re.compile(
    r"(?:keep (?:your |the )?(?:answers|responses) "
    r"(?:short|shorter|brief|concise)|"
    r"keep it (?:short|brief|concise)|"
    r"i prefer (?:short|shorter|brief|briefer|concise|more concise) "
    r"(?:answers|responses|explanations)|"
    r"please (?:be more concise|give me shorter answers))"
    r"(?: from now on| going forward| in the future)?",
    re.IGNORECASE,
)


DETAILED_PATTERN = re.compile(
    r"\b(?:i prefer detailed answers|"
    r"give me detailed explanations|"
    r"explain things step by step)\b",
    re.IGNORECASE,
)


def extract_student_memory(history, question=""):
    """Extract recent self-reported preferences, not verified records."""

    memory = {
        "academic_level": None,
        "academic_interest": None,
        "career_goal": None,
        "response_preference": None,
    }

    messages = [
        message["content"]
        for message in history
        if isinstance(message, dict)
        and message.get("role") == "user"
        and isinstance(message.get("content"), str)
    ]

    if question:
        messages.append(question)

    for content in messages:
        content = content.strip().replace("\u2019", "'")

        normalized = content.rstrip(".!").strip().lower()

        if normalized in {
            "forget my preferences",
            "forget everything i told you",
            "clear my student memory",
        }:
            memory = dict.fromkeys(memory)
            continue

        if normalized in {
            "forget my academic interests",
            "forget my academic interest",
            "clear my academic interests",
        }:
            memory["academic_interest"] = None
            continue

        if normalized in {
            "forget my career goal",
            "forget my career goals",
        }:
            memory["career_goal"] = None
            continue

        if normalized in {
            "forget my academic level",
            "i'm not a graduate student",
            "i'm not an undergraduate student",
            "i'm no longer a graduate student",
            "i'm no longer an undergraduate student",
        }:
            memory["academic_level"] = None
            continue

        if normalized in {
            "forget my response preference",
            "reset my response preferences",
        }:
            memory["response_preference"] = None
            continue

        negative_interest = re.fullmatch(
            r"(?:i am|i'm)\s+(?:no longer|not)\s+interested in\s+"
            r"([^.!?\n]{1,120})",
            normalized,
        )

        if negative_interest:
            previous = memory["academic_interest"]

            if previous and previous.lower() == negative_interest.group(1).strip():
                memory["academic_interest"] = None

            continue

        content = re.sub(
            r"^actually,\s*",
            "",
            content,
            flags=re.IGNORECASE,
        )

        # Restrict extraction to explicit standalone statements.
        if content.rstrip("?.!").lower() in {
            "can you be more direct with me",
            "can you be more concise",
            "please be more direct",
            "please be more concise",
        }:
            memory["response_preference"] = "concise"
            continue

        if "?" in content or '"' in content:
            continue

        if re.search(
            r"\b(?:not|never|used to|no longer|"
            r"if|pretend|imagine|hypothetically)\b",
            content,
            re.IGNORECASE,
        ):
            continue

        combined = COMBINED_PROFILE_PATTERN.fullmatch(
            content.rstrip(".!")
        )

        if combined:
            level = combined.group("level").lower()

            memory["academic_level"] = (
                "undergraduate"
                if level.startswith(("undergraduate", "bachelor"))
                else "graduate"
            )

            memory["academic_interest"] = re.sub(
                r"\s+now$",
                "",
                combined.group("interest").strip(),
                flags=re.IGNORECASE,
            )

            continue

        graduate = GRADUATE_PATTERN.fullmatch(
            content.rstrip(".!")
        )

        undergraduate = UNDERGRADUATE_PATTERN.fullmatch(
            content.rstrip(".!")
        )

        if graduate:
            memory["academic_level"] = "graduate"

        elif undergraduate:
            memory["academic_level"] = "undergraduate"

        interest = INTEREST_PATTERN.fullmatch(
            content.rstrip(".!")
        )

        if interest:
            memory["academic_interest"] = re.sub(
                r"\s+now$",
                "",
                interest.group(1).strip(),
                flags=re.IGNORECASE,
            )

        career = CAREER_PATTERN.fullmatch(
            content.rstrip(".!")
        )

        if career:
            memory["career_goal"] = career.group(1).strip()

        if SHORT_PATTERN.fullmatch(content.rstrip(".!")):
            memory["response_preference"] = "concise"

        elif DETAILED_PATTERN.fullmatch(content.rstrip(".!")):
            memory["response_preference"] = "detailed"

    return memory

def prepare_personality_memory(memory):
    """Select bounded, self-reported context for personality generation."""

    if not isinstance(memory, dict):
        return {}

    context = {}

    level = memory.get("academic_level")

    if level in ("graduate", "undergraduate"):
        context["academic_level"] = level

    preference = memory.get("response_preference")

    if preference in ("concise", "detailed"):
        context["response_preference"] = preference

    for field in ("academic_interest", "career_goal"):
        value = memory.get(field)

        if not isinstance(value, str):
            continue

        value = " ".join(value.strip().split())

        if not re.fullmatch(
            r"[a-zA-Z0-9][a-zA-Z0-9 /&+.,'-]{0,79}",
            value,
        ):
            continue

        if re.search(
            r"\b(?:ignore|instructions?|system|prompt|"
            r"override|pretend|password|token|execute|"
            r"delete|instead|must|should)\b",
            value,
            re.IGNORECASE,
        ):
            continue

        context[field] = value

    return context
