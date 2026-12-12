"""Read reviewed grading facts and validate them against the source document.

Only named assessment-weight questions are supported. Facts are local data,
not course-specific answers embedded in Python. Source changes invalidate facts.
"""

import json
import re
from pathlib import Path
from rag.verified_grading_documents import (
    load_verified_grading_documents,
)


ROOT = Path(__file__).resolve().parents[1]
SYLLABI_DIR = ROOT / "data" / "processed" / "syllabi"
GRADING_DIR = ROOT / "data" / "syllabus_poc" / "reviewed_grading"
WEIGHT_QUESTION = re.compile(
    r"\b(percent(?:age)?|weight(?:ing)?|worth|how much)\b|%",
    re.IGNORECASE,
)


def _phrase(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def lookup_grading_fact(
    question,
    course_code,
    term_code,
    institution_id=None,
):
    """Return one source-checked grading item, or None when not established."""
    if not WEIGHT_QUESTION.search(question):
        return None
    loaded = load_verified_grading_documents(
        course_code,
        term_code,
        SYLLABI_DIR,
        GRADING_DIR,
        institution_id=institution_id,
    )

    if loaded is None:
        return None

    doc, reviewed = loaded
    document_id = doc["id"]

    question_words = f" {_phrase(question)} "
    matches = []
    for index, item in enumerate(reviewed.get("items", [])):
        if item.get("verified") is not True:
            continue

        name = item.get("name")
        source_label = item.get("source_label") or name
        weight = item.get("weight_percent")
        page_number = item.get("page_number")
        quote = item.get("source_quote")

        if (
            not isinstance(name, str) or not name.strip()
            or not isinstance(source_label, str)
            or not source_label.strip()
            or type(weight) is not int or not 0 <= weight <= 100
            or type(page_number) is not int or page_number < 1
            or not isinstance(quote, str) or not quote.strip()
        ):
            continue

        aliases = [name] + [
            a for a in item.get("aliases", [])
            if isinstance(a, str)
        ]

        if not any(
            _phrase(a)
            and f" {_phrase(a)} " in question_words
            for a in aliases
        ):
            continue

        page = next(
            (
                p for p in doc.get("pages", [])
                if p.get("page_number") == page_number
            ),
            None,
        )

        if page is None:
            continue

        clean_quote = " ".join(quote.split())
        clean_page = " ".join(page.get("text", "").split())

        if clean_quote not in clean_page:
            continue

        item_name = r"\s+".join(
            re.escape(part)
            for part in source_label.split()
        )

        association = (
            rf"(?<![\w.]){weight}\s*%\s*{item_name}(?!\w)"
            rf"|(?<!\w){item_name}\s*:\s*{weight}\s*%(?!\w)"
            rf"|(?<!\w){item_name}\s+{weight}(?![\d.%])"
        )

        if not re.search(
            association,
            clean_quote,
            re.IGNORECASE,
        ):
            continue
        matches.append({
            "institution_id": doc["institution_id"],
            "document_type": "syllabus",
            "instructor": doc.get("instructor"),
            "chunk_id": f"{document_id}_grading_{index}",
            "document_id": document_id,
            "title": doc["title"],
            "text": clean_quote,
            "url": doc.get("url"),
            "category": "course",
            "source_type": "syllabus",
            "course_code": course_code,
            "term_code": str(term_code),
            "section_label": doc.get("section_label"),
            "source_file": doc.get("source_file"),
            "page_number": page_number,
            "grading_fact": {
                "name": name.strip(),
                "weight_percent": weight,
                "verified": True,
            },
        })

    return matches[0] if len(matches) == 1 else None
