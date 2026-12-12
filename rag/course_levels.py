"""Institution-configurable course-level classification."""

import re


def classify_course_level(course_code, config):
    if not isinstance(course_code, str):
        return None

    match = re.fullmatch(
        r"[A-Z]{2,10}[\s-]*(\d+)[A-Z]*",
        course_code.strip(),
        re.IGNORECASE,
    )

    if not match:
        return None

    number = int(match.group(1))

    ranges = config.get("course_level_ranges", {})

    matches = []

    for level, bounds in ranges.items():
        minimum = bounds.get("min")
        maximum = bounds.get("max")

        if not isinstance(minimum, int):
            continue

        if not isinstance(maximum, int):
            continue

        if minimum <= number <= maximum:
            matches.append(level)

    if len(matches) != 1:
        return None

    return matches[0]

def requested_course_level(question):
    if re.search(
        r"\bgraduate(?:[- ]level)?\s+"
        r"(?:and|or|versus|vs\.?)\s+undergraduate\b"
        r"|\bundergraduate(?:[- ]level)?\s+"
        r"(?:and|or|versus|vs\.?)\s+graduate\b",
        question,
        re.IGNORECASE,
    ):
        return None

    graduate = bool(re.search(
        r"\bgraduate(?:[- ]level)?\s+"
        r"(?:[A-Z]{2,10}\s+)?(?:courses?|classes?)\b",
        question,
        re.IGNORECASE,
    ))

    undergraduate = bool(re.search(
        r"\bundergraduate(?:[- ]level)?\s+"
        r"(?:[A-Z]{2,10}\s+)?(?:courses?|classes?)\b",
        question,
        re.IGNORECASE,
    ))

    if graduate and not undergraduate:
        return "graduate"

    if undergraduate and not graduate:
        return "undergraduate"

    return None