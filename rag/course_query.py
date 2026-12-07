"""Resolve which courses and semesters a question is about.

resolve_courses(question) -> course codes in order of mention, e.g. ["EE 562"]
resolve_terms(question, on=None) -> term codes in order of mention, e.g. ["20263"]

An empty list means the question names none; callers apply their default.

Courses are recognized from codes ("EE 562", "ee562", "EE-562"), bare
numbers of collected EE courses ("what about 562?") and course titles
("Random Processes in Engineering", "Machine Learning I"). A word followed by
three digits only counts as a code when its prefix is a real department
("which 500-level" is not a course). Semesters are recognized from names
("Fall 2026", "fall '26", "Sp27"), term codes ("20263") and relative phrases
("this semester", "next fall"), using today's date.
"""

import json
import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COURSES_DIR = ROOT / "data" / "courses"
HOME_PREFIX = "EE"

SEASON_DIGIT = {"spring": "1", "summer": "2", "fall": "3", "autumn": "3",
                "sp": "1", "su": "2", "fa": "3"}
SEASON_NAME = {"1": "Spring", "2": "Summer", "3": "Fall"}

CODE = re.compile(r"\b([A-Za-z]{2,5})\s*-?\s*(\d{3}[A-Za-z]?)\b(?!\s*-?\s*level)")
BARE_NUMBER = re.compile(r"(?<![\w$.])(\d{3}[A-Za-z]?)\b(?!\s*-?\s*(?:level|units?|students?|seats?|%))")
NOT_A_COURSE_BEFORE = re.compile(
    r"\b(?:under|over|above|below|than|level|top|about\s+\$|room|section)\s*$", re.I)
# Titles too generic to identify one course.
GENERIC_TITLES = {
    "special topics", "directed research", "seminar", "master's thesis", "thesis",
    "doctoral dissertation", "research", "independent study", "internship",
    "curricular practical training", "graduate certificate",
}


def today():
    """Today's date; TG_TODAY=YYYY-MM-DD pins it for repeatable evaluation."""
    pinned = os.getenv("TG_TODAY")
    return date.fromisoformat(pinned) if pinned else date.today()


# ----------------------------------------------------------------- catalog


@lru_cache(maxsize=1)
def catalog():
    """Codes, titles and department prefixes from every collected semester."""
    titles, prefixes = {}, {HOME_PREFIX}
    for path in sorted(COURSES_DIR.glob("ee_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for course in data.get("courses", []):
            code = course.get("course_code")
            if not code:
                continue
            # Later semesters overwrite earlier titles.
            titles[code] = " ".join(str(course.get("title") or "").split())
            for field in ("prerequisites", "corequisites"):
                for group in course.get(field) or []:
                    for option in group.get("courseOptions") or []:
                        if option.get("prefix"):
                            prefixes.add(option["prefix"].upper())
    return {"titles": titles, "prefixes": frozenset(prefixes)}


def clear_cache():
    catalog.cache_clear()
    _title_patterns.cache_clear()


def is_collected(code):
    return code in catalog()["titles"]


def is_home_department(code):
    return code.split()[0] == HOME_PREFIX


def _normalize_title(text):
    text = text.lower().replace("’", "'").replace("&", "and")
    return " ".join(re.sub(r"[^a-z0-9' ]+", " ", text).split())


@lru_cache(maxsize=1)
def _title_patterns():
    """(pattern, code) for titles and pre-colon short titles that are unique."""
    owners = {}
    for code, title in catalog()["titles"].items():
        for alias in {title, title.split(":")[0]}:
            alias = _normalize_title(alias)
            if len(alias) < 8 or len(alias.split()) < 2 or alias in GENERIC_TITLES:
                continue
            owners.setdefault(alias, set()).add(code)
    patterns = []
    for alias, codes in owners.items():
        if len(codes) != 1:
            continue
        escaped = re.escape(alias)
        if len(alias.split()) >= 3:
            pattern = r"\b" + escaped + r"\b"
        else:
            # Two-word titles ("power systems") are also ordinary topics, so
            # only a definite reference names the course.
            pattern = (r"(?:\bthe\s+" + escaped + r"\b|\b" + escaped
                       + r"\s+(?:course|class)\b)")
        patterns.append((re.compile(pattern), next(iter(codes))))
    # Longer titles first, so "machine learning ii" wins over "machine learning i".
    patterns.sort(key=lambda item: -len(item[0].pattern))
    return patterns


# ----------------------------------------------------------------- courses


def _code_mentions(question):
    known = catalog()["prefixes"]
    for match in CODE.finditer(question):
        prefix, number = match.group(1), match.group(2).upper()
        # Typed in capitals ("ZZ 123", "CSCI 570") or a known department.
        if prefix.upper() in known or prefix.isupper():
            yield match.start(), match.end(), f"{prefix.upper()} {number}"


def _bare_mentions(question, taken):
    for match in BARE_NUMBER.finditer(question):
        if any(start <= match.start() < end for start, end in taken):
            continue
        if NOT_A_COURSE_BEFORE.search(question[:match.start()]):
            continue
        code = f"{HOME_PREFIX} {match.group(1).upper()}"
        if is_collected(code):
            yield match.start(), match.end(), code


def _title_mentions(question):
    text = _normalize_title(question)
    claimed = []
    for pattern, code in _title_patterns():
        for match in pattern.finditer(text):
            if any(s <= match.start() < e for s, e in claimed):
                continue
            claimed.append((match.start(), match.end()))
            # Title positions are in the normalized text; good enough for order.
            yield match.start(), code


def resolve_courses(question):
    """Course codes the question names, in order of mention."""
    if not isinstance(question, str):
        return []
    found = []
    spans = []
    for start, end, code in _code_mentions(question):
        spans.append((start, end))
        found.append((start, code))
    for start, _end, code in _bare_mentions(question, spans):
        found.append((start, code))
    for start, code in _title_mentions(question):
        found.append((start, code))
    found.sort(key=lambda item: item[0])
    return list(dict.fromkeys(code for _, code in found))


# ----------------------------------------------------------------- terms


def term_code(year, season_digit):
    return f"{int(year)}{season_digit}"


def current_term(on=None):
    """Spring: January to mid-May; summer: mid-May to mid-August; else fall."""
    on = on or today()
    month_day = (on.month, on.day)
    if month_day < (5, 16):
        return term_code(on.year, "1")
    if month_day < (8, 16):
        return term_code(on.year, "2")
    return term_code(on.year, "3")


def _shift(term, step, skip_summer=True):
    """Move step regular semesters forward (+) or back (-)."""
    year, digit = int(term[:4]), term[4]
    order = ["1", "3"] if skip_summer else ["1", "2", "3"]
    if digit not in order:  # summer, when skipping it
        year, digit = (year, "3") if step > 0 else (year, "1")
        step -= 1 if step > 0 else -1
    index = order.index(digit) + step
    year += index // len(order)
    return term_code(year, order[index % len(order)])


def _season_relative(which, season_digit, on):
    """'this/next/last fall' relative to the current semester."""
    current = current_term(on)
    candidates = [term_code(int(current[:4]) + offset, season_digit) for offset in (-1, 0, 1, 2)]
    if which == "this":
        return current if current[4] == season_digit else next(t for t in candidates if t > current)
    if which == "next":
        return next(t for t in candidates if t > current)
    return [t for t in candidates if t < current][-1]


YEAR = r"(?:'|’)?(\d{4}|\d{2})\b"
SEASON_YEAR = re.compile(
    r"\b(spring|summer|fall|autumn|sp|su|fa)\s*(?:semester\s+|term\s+|of\s+)?" + YEAR, re.I)
YEAR_SEASON = re.compile(r"\b(20\d{2})\s+(spring|summer|fall|autumn)\b", re.I)
TERM_CODE = re.compile(r"\b(20\d{2}[123])\b")
RELATIVE_SEMESTER = re.compile(
    r"\b(this|current|next|upcoming|following|last|previous|past)\s+(semester|term)\b", re.I)
RELATIVE_SEASON = re.compile(r"\b(this|next|last|coming)\s+(spring|summer|fall|autumn)\b", re.I)


def _year(text):
    return int(text) + 2000 if len(text) == 2 else int(text)


def resolve_terms(question, on=None):
    """Semesters the question names, in order of mention."""
    if not isinstance(question, str):
        return []
    on = on or today()
    found, spans = [], []
    for match in SEASON_YEAR.finditer(question):
        season = match.group(1).lower()
        # Two-letter abbreviations only with a two-digit year ("Sp27").
        if len(season) == 2 and len(match.group(2)) != 2:
            continue
        spans.append(match.span())
        found.append((match.start(), term_code(_year(match.group(2)), SEASON_DIGIT[season])))
    for match in YEAR_SEASON.finditer(question):
        # "Fall 2026 Spring 2027" must not also read "2026 Spring".
        if any(start <= match.start() < end for start, end in spans):
            continue
        found.append((match.start(), term_code(match.group(1), SEASON_DIGIT[match.group(2).lower()])))
    for match in TERM_CODE.finditer(question):
        found.append((match.start(), match.group(1)))
    for match in RELATIVE_SEMESTER.finditer(question):
        which = match.group(1).lower()
        current = current_term(on)
        if which in ("this", "current"):
            term = current
        elif which in ("next", "upcoming", "following"):
            term = _shift(current, 1)
        else:
            term = _shift(current, -1)
        found.append((match.start(), term))
    for match in RELATIVE_SEASON.finditer(question):
        which = {"coming": "next"}.get(match.group(1).lower(), match.group(1).lower())
        found.append((match.start(),
                      _season_relative(which, SEASON_DIGIT[match.group(2).lower()], on)))
    found.sort(key=lambda item: item[0])
    return list(dict.fromkeys(term for _, term in found))


def describe_term(code):
    return f"{SEASON_NAME[code[4]]} {code[:4]}"


def collected_terms():
    """Semesters with a collected course file, oldest first."""
    terms = []
    for path in COURSES_DIR.glob("ee_*.json"):
        match = re.fullmatch(r"ee_(\d{4}[123])\.json", path.name)
        if match:
            terms.append(match.group(1))
    return sorted(terms)


# ----------------------------------------------------------------- intent

FIELD_PATTERNS = {
    "title": re.compile(r"\b(?:title|called|name of)\b", re.I),
    "units": re.compile(r"\b(?:units?|credits?|credit hours)\b", re.I),
    "description": re.compile(
        r"\b(?:what(?:'s| is)\b.{0,30}\babout|describe|description|overview of|"
        r"summary of|what is covered|what do you learn)\b", re.I),
    "restrictions": re.compile(r"\brestrict(?:ed|ions?)?\b", re.I),
    "preparation": re.compile(
        r"\b(?:recommended preparation|preparation|prepare|background|should i know)\b", re.I),
    "prerequisites": re.compile(
        r"\b(?:prereq\w*|pre-?reqs?|requirements? for|required before|need(?:ed)? before)\b", re.I),
    "corequisites": re.compile(r"\bco-?req\w*", re.I),
    "schedule": re.compile(
        r"\b(?:meets?|meeting|what time|times?|days?|sections?|schedule[d]?)\b", re.I),
    "instructor": re.compile(
        r"\b(?:who (?:teaches|taught|is teaching|will teach)|instructors?|professors?|taught by)\b", re.I),
    "seats": re.compile(r"\b(?:seats?|how full|capacity|spots?)\b", re.I),
    "dclearance": re.compile(r"\bd-?clearance\b", re.I),
    "offered": re.compile(r"\b(?:offered|available|listed)\b", re.I),
}
FREQUENCY = re.compile(
    r"\b(?:how often|usually|typically|regularly|normally|every (?:spring|fall|summer|semester|year)|"
    r"each (?:spring|fall|year)|which semesters?|what semesters?)\b", re.I)
COMPARE = re.compile(r"\b(?:compare|comparison|differences?|different|versus|vs\.?)\b", re.I)
SEQUENCE = re.compile(r"\b(?:first|which order|what order|in order|sequence)\b", re.I)
REVERSE = re.compile(
    r"\b(?:(?:courses?|classes|what|which)\b.{0,25}\b(?:require|requires|need|needs|list|lists)"
    r"|prerequisite (?:for|to) (?:which|what)|what can i take after|unlock)\b", re.I)
OVERVIEW = re.compile(
    r"\b(?:tell me about|what about|info(?:rmation)? (?:on|about)|overview|what(?:'s| is))\b", re.I)
SIMILAR = re.compile(r"\b(?:similar to|like|alternatives? to|instead of|related to)\b", re.I)


def parse_course_question(question, on=None):
    """Courses, semesters, fields asked, and the operation.

    operation is one of: frequency, reverse_prerequisites, compare_courses,
    sequence, lookup, or None when no course is named.
    """
    courses = resolve_courses(question)
    terms = resolve_terms(question, on)
    fields = {name for name, pattern in FIELD_PATTERNS.items() if pattern.search(question)}
    operation = None
    if courses:
        if FREQUENCY.search(question):
            operation = "frequency"
        elif len(courses) == 1 and REVERSE.search(question):
            operation = "reverse_prerequisites"
        elif len(courses) >= 2 and COMPARE.search(question) and len(terms) < 2:
            operation = "compare_courses"
        elif len(courses) >= 2 and SEQUENCE.search(question):
            operation = "sequence"
        else:
            operation = "lookup"
    return {"courses": courses, "terms": terms, "fields": fields, "operation": operation,
            "overview": bool(OVERVIEW.search(question)), "similar": bool(SIMILAR.search(question))}
