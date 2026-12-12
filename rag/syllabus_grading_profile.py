"""Load source-validated grading profiles for any imported syllabus."""

import json
import re

from rag.syllabus_grading import SYLLABI_DIR, GRADING_DIR
from ingestion.review_syllabus_facts import (
    validate_candidate,
    validate_policy_candidate,
)
from rag.verified_grading_documents import (
    load_verified_grading_documents,
)


def get_verified_grading_profile(
    course_code,
    term_code,
    institution_id=None,
):
    loaded = load_verified_grading_documents(
        course_code,
        term_code,
        SYLLABI_DIR,
        GRADING_DIR,
        institution_id=institution_id,
    )

    if loaded is None:
        return None

    document, reviewed = loaded
    document_id = document["id"]

    items = reviewed.get("items", [])
    policies = reviewed.get("policies", [])

    if not isinstance(items, list) or not isinstance(policies, list):
        return None

    verified_items = []

    for item in items:
        if not isinstance(item, dict):
            return None

        if item.get("verified") is not True:
            return None

        candidate = {
            **item,
            "type": "assessment_weight",
        }

        if not validate_candidate(candidate, document):
            return None

        verified_items.append({
            "name": item["name"],
            "weight_percent": item["weight_percent"],
            "page_number": item["page_number"],
            "source_quote": item["source_quote"],
        })

    verified_policies = []

    for policy in policies:
        if not isinstance(policy, dict):
            return None

        if policy.get("verified") is not True:
            return None

        if not validate_policy_candidate(policy, document):
            return None

        verified_policies.append({
            "type": policy["type"],
            "page_number": policy["page_number"],
            "source_quote": policy["source_quote"],
        })

    if not verified_items and not verified_policies:
        return None

    return {
        "document_id": document_id,
        "course_code": course_code,
        "term_code": str(term_code),
        "title": document["title"],
        "instructor": document.get("instructor"),
        "section_label": document.get("section_label"),
        "source_file": document.get("source_file"),
        "url": document.get("url"),
        "items": verified_items,
        "policies": verified_policies,
        "institution_id": document["institution_id"],
        "document_type": "syllabus",
    }
