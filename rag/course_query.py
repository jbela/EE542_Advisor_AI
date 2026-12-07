"""Resolve which courses and semesters a question is about.

resolve_courses(question) -> list of course codes, e.g. ["EE 562"]
resolve_terms(question, today=None) -> list of term codes, e.g. ["20263"]

An empty list means the question names none; callers apply their default.
"""

import os
from datetime import date

from rag.advisor_retrieval import extract_semester
from rag.course_lookup import extract_course_codes


def today():
    """Today's date; TG_TODAY=YYYY-MM-DD pins it for repeatable evaluation."""
    pinned = os.getenv("TG_TODAY")
    return date.fromisoformat(pinned) if pinned else date.today()


def resolve_courses(question):
    return extract_course_codes(question)


def resolve_terms(question, on=None):
    term = extract_semester(question)
    return [term] if term else []
