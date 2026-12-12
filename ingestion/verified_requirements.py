"""Load institution-scoped, semester-specific verified requirements."""

import json
from pathlib import Path

from rag.institution_documents import resolve_institution_id


ROOT = Path(__file__).resolve().parents[1]
VERIFIED_DIR = ROOT / "data" / "verified_requirements"


def load_verified_requirements(term_code, institution_id=None):
    institution_id = resolve_institution_id(institution_id)

    path = VERIFIED_DIR / f"ee_{term_code}.json"

    if not path.is_file():
        return {}

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    if not data.get("institution_id"):
        raise ValueError(
            "Verified requirements missing institution metadata"
        )

    if data["institution_id"] != institution_id:
        return {}

    if str(data.get("term_code")) != str(term_code):
        raise ValueError(
            "Verified requirements term mismatch"
        )

    return data.get("courses", {})


def apply_verified_requirements(
    course,
    term_code,
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)

    if course.get("institution_id") != institution_id:
        raise ValueError(
            "Course institution mismatch"
        )

    if (
        course.get("term_code") is not None
        and str(course["term_code"]) != str(term_code)
    ):
        raise ValueError(
            "Course term mismatch"
        )

    verified = load_verified_requirements(
        term_code,
        institution_id=institution_id,
    )

    course_code = course.get("course_code")

    if course_code not in verified:
        return course

    override = verified[course_code]

    result = dict(course)

    result["prerequisites_display"] = override[
        "prerequisites_display"
    ]

    result["prerequisite_verification"] = {
        "institution_id": institution_id,
        "status": override["verification_status"],
        "source": override["verification_source"],
        "source_url": override["source_url"],
        "source_text": override.get("source_text"),
    }

    if "corequisites_display" in override:
        result["corequisites_display"] = override["corequisites_display"]
        result["corequisite_verification"] = {
            "institution_id": institution_id,
            "status": override["verification_status"],
            "source": override["verification_source"],
            "source_url": override["source_url"],
            "source_text": override.get("corequisite_text"),
        }

    return result
