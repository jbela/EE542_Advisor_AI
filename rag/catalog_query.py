"""Structured questions over a whole semester's course records.

"Which 500-level courses have no prerequisites?", "Which courses meet on
Fridays?", "What does Professor Mitra teach?", "How many EE courses are
offered?" are filters over the records, not semantic searches. A question
that also names a topic ("graduate courses on signal processing") keeps its
semantic search; the filters are applied to the search results.
"""

import re

DAYS = {"mon": "Mon", "tue": "Tue", "wed": "Wed", "thu": "Thu", "fri": "Fri", "sat": "Sat",
        "sun": "Sun"}
DAY_WORD = (r"(mon|tue|wed|thu|fri|sat|sun)(?:day|\.)?s?|"
            r"(tues|thur|thurs)(?:day)?s?|(wednes)days?")
DAY_RE = re.compile(r"\b(?:" + DAY_WORD + r")\b", re.I)
NOT_DAY_RE = re.compile(
    r"\b(?:no|not(?:\s+on)?|without|avoid(?:ing)?|except|free)\s+(?:class(?:es)?\s+on\s+)?(?:"
    + DAY_WORD + r")\b|\b(?:" + DAY_WORD + r")\s+(?:off|free)\b", re.I)
LEVEL_RE = re.compile(r"\b([1-7])00[- ]?level\b|\b([1-7])xx\b", re.I)
GRADUATE = re.compile(r"\b(?:graduate|grad|master'?s|phd|doctoral)\b", re.I)
UNDERGRAD = re.compile(r"\b(?:undergrad(?:uate)?|lower[- ]division|upper[- ]division)\b", re.I)
BELOW = re.compile(r"\b(?:under|below|lower than|less than)\s+([1-7]00)\b", re.I)
ABOVE = re.compile(r"\b(?:above|over|higher than|at least|([1-7]00)\s+and\s+(?:above|up|higher))"
                   r"\s*([1-7]00)?\b", re.I)
NO_PREREQS = re.compile(
    r"\b(?:no|without|don't (?:have|need|require)|doesn't (?:have|need|require)|zero)\s+"
    r"(?:any\s+)?(?:pre-?req\w*|prerequisites?)\b|\bno[- ]prereq", re.I)
MORNING = re.compile(r"\bmornings?\b", re.I)
AFTERNOON = re.compile(r"\bafternoons?\b", re.I)
EVENING = re.compile(r"\b(?:evenings?|nights?|at night)\b", re.I)
CLOCK = r"(?:(\d{1,2})(?::(\d\d))?\s*(am|pm|a\.m\.|p\.m\.)?|(noon|midday))"
AFTER_TIME = re.compile(r"\b(?:after|later than|starting after)\s+" + CLOCK, re.I)
BEFORE_TIME = re.compile(r"\b(?:before|earlier than|ending before|ending by)\s+" + CLOCK, re.I)
TIME_WORDS = re.compile(r"\b\d{1,2}(?::\d\d)?\s*(?:am|pm|a\.m\.|p\.m\.)?(?=\W|$)|\b(?:noon|midday)\b", re.I)
COUNT = re.compile(r"\bhow many\b(?:\s+[\w-]+){0,2}\s+(?:courses|classes)\b|\bnumber of (?:courses|classes)\b", re.I)
COURSE_NOUN = re.compile(r"\b(?:courses?|classes|class|sections?|offerings?|teach(?:es|ing)?)\b", re.I)
NAME = r"([A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+)?)"
TITLE = r"(?i:professor|prof\.?|dr\.?|instructor|lecturer)"
INSTRUCTOR_RES = (
    re.compile(r"\b" + TITLE + r"\s+" + NAME),
    re.compile(r"\b(?i:taught by)\s+(?:" + TITLE + r"\s+)?" + NAME),
    re.compile(r"\b(?i:does|is|will)\s+" + NAME + r"\s+(?i:teach|teaching)\b"),
)
NOT_NAMES = {"EE", "I", "USC", "Which", "What", "The", "Spring", "Fall", "Summer"}

# Words that only describe the filters; anything else is a topic.
FILLER = set("""
a an the and or of in on at to for with by from is are be any all some do does did
which what who whose how many there here this that these those have has having
can could would should will i me my we you your it its
course courses class classes section sections offering offerings ee usc electrical
engineering offered available listed open taught teach teaches teaching cover covers
covering about related level graduate grad undergraduate undergrad masters master's phd
meet meets meeting monday mondays tuesday tuesdays wednesday wednesdays thursday thursdays
friday fridays saturday saturdays sunday sundays mon tue wed thu fri sat morning mornings
afternoon afternoons evening evenings night nights time times am pm after before
start starts starting end ends ending finish finishes later earlier noon midday
no not without prerequisites prerequisite prereqs prereq require requires required need
needs spring fall summer semester term next current list show tell number total count
professor prof dr instructor lecturer by only also just than under below above over
""".split())


def _day_set(text, pattern):
    found = set()
    for match in pattern.finditer(text):
        word = next(g for g in match.groups() if g).lower()[:3]
        word = {"thu": "thu", "tue": "tue", "wed": "wed"}.get(word, word)
        if word in DAYS:
            found.add(DAYS[word])
    return found


def _clock(hour, minute, meridiem, noon=None):
    if noon:
        return "12:00"
    hour, minute = int(hour), int(minute or 0)
    meridiem = (meridiem or "").replace(".", "").lower()
    if meridiem == "pm" and hour < 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0
    elif not meridiem and 1 <= hour <= 7:
        hour += 12          # "after 5" means 5 pm in a class schedule
    return f"{hour:02d}:{minute:02d}"


def parse_catalog_filters(question):
    """The filters a question asks for, or None if it asks for none."""
    filters = {}
    text = question.replace("’", "'")

    match = LEVEL_RE.search(text)
    if match:
        digit = int(match.group(1) or match.group(2))
        filters["level"] = (digit * 100, digit * 100 + 99)
    elif BELOW.search(text):
        filters["level"] = (0, int(BELOW.search(text).group(1)) - 1)
    elif UNDERGRAD.search(text):
        filters["level"] = (0, 499)
    elif GRADUATE.search(text):
        filters["level"] = (500, 799)

    excluded = _day_set(text, NOT_DAY_RE)
    days = _day_set(NOT_DAY_RE.sub(" ", text), DAY_RE)
    if days:
        filters["days"] = days
    if excluded:
        filters["exclude_days"] = excluded

    if NO_PREREQS.search(text):
        filters["no_prerequisites"] = True

    if MORNING.search(text):
        filters["start_before"] = "12:00"
    if AFTERNOON.search(text):
        filters["start_after"], filters["start_before"] = "12:00", "17:00"
    if EVENING.search(text):
        filters["start_after"] = "17:00"
    match = AFTER_TIME.search(text)
    if match:
        filters["start_after"] = _clock(*match.groups())
    match = BEFORE_TIME.search(text)
    if match:
        filters["end_before"] = _clock(*match.groups())

    for pattern in INSTRUCTOR_RES:
        match = pattern.search(text)
        if match and match.group(1).split()[0] not in NOT_NAMES:
            filters["instructor"] = match.group(1).strip()
            break

    if COUNT.search(text):
        filters["count"] = True

    if not filters or not COURSE_NOUN.search(text):
        return None
    filters["topic"] = topic_words(text)
    return filters


def topic_words(text):
    """What is left after removing filter words: the subject, if any."""
    stripped = TIME_WORDS.sub(" ", text.lower())
    stripped = re.sub(r"\b\d{2,5}\b|[^\w' ]", " ", stripped)
    words = [w for w in stripped.split() if w not in FILLER and len(w) > 1]
    for pattern in INSTRUCTOR_RES:
        match = pattern.search(text)
        if match:
            name = {w.lower() for w in match.group(1).split()}
            words = [w for w in words if w not in name]
    return " ".join(words) or None


# ----------------------------------------------------------------- matching


def course_number(code):
    match = re.search(r"(\d{3})", code or "")
    return int(match.group(1)) if match else None


def _instructor_matches(section, name):
    wanted = name.lower().split()
    for person in section.get("instructors") or []:
        full = f"{person.get('firstName', '')} {person.get('lastName', '')}".lower().split()
        if wanted and all(w in full for w in wanted):
            return True
    return False


def _meeting_ok(meeting, filters):
    days = set(meeting.get("days") or [])
    start, end = meeting.get("startTime") or "", meeting.get("endTime") or ""
    timed = bool(re.fullmatch(r"\d\d:\d\d", start))
    if "days" in filters and not days & filters["days"]:
        return False
    if "start_after" in filters and not (timed and start >= filters["start_after"]):
        return False
    if "start_before" in filters and not (timed and start < filters["start_before"]):
        return False
    if "end_before" in filters and not (timed and end and end <= filters["end_before"]):
        return False
    return True


def matching_sections(course, filters):
    """Sections that satisfy the section-level filters (all, if none apply)."""
    timing = {"days", "start_after", "start_before", "end_before"}
    sections = course.get("sections") or []
    if "instructor" in filters:
        sections = [s for s in sections if _instructor_matches(s, filters["instructor"])]
    if timing & set(filters):
        sections = [s for s in sections
                    if any(_meeting_ok(m, filters) for m in s.get("schedule") or [])]
    return sections


def course_matches(course, filters):
    """(matches, sections that matched) for one course record."""
    number = course_number(course.get("course_code"))
    if "level" in filters:
        low, high = filters["level"]
        if number is None or not low <= number <= high:
            return False, []
    if filters.get("no_prerequisites") and (course.get("prerequisites_display")
                                            or course.get("prerequisites")):
        return False, []
    if "exclude_days" in filters:
        lectures = [s for s in course.get("sections") or []
                    if str(s.get("type", "")).lower().startswith("lec")] or course.get("sections") or []
        if lectures and all(set(m.get("days") or []) & filters["exclude_days"]
                            for s in lectures for m in s.get("schedule") or [] if m.get("days")):
            return False, []
    section_filters = {"instructor", "days", "start_after", "start_before", "end_before"}
    if section_filters & set(filters):
        sections = matching_sections(course, filters)
        return bool(sections), sections
    return True, []


FULL_DAY = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday",
            "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}


def describe_level(filters):
    if "level" not in filters:
        return ""
    low, high = filters["level"]
    return {(500, 799): "graduate-level (500+)", (0, 499): "undergraduate-level (below 500)"}.get(
        (low, high), f"{low}-level" if high - low == 99 else f"numbered {low}-{high}")


def _days(days):
    return " or ".join(FULL_DAY[d] for d in sorted(days, key=list(DAYS.values()).index))


def describe_filters(filters):
    """The non-level filters, as a phrase ("with no prerequisites listed")."""
    parts = []
    if filters.get("no_prerequisites"):
        parts.append("with no prerequisites listed")
    if "instructor" in filters:
        parts.append(f"with a section taught by {filters['instructor']}")
    if "days" in filters:
        parts.append("with a section meeting on " + _days(filters["days"]))
    if "exclude_days" in filters:
        parts.append("with no lecture on " + _days(filters["exclude_days"]))
    if "start_after" in filters:
        parts.append(f"with a section starting at or after {filters['start_after']}")
    if "start_before" in filters:
        parts.append(f"with a section starting before {filters['start_before']}")
    if "end_before" in filters:
        parts.append(f"with a section ending by {filters['end_before']}")
    return ", ".join(parts)
