"""Load institution-scoped syllabus and reviewed grading records."""

import json
import re
from pathlib import Path

from rag.institution_documents import resolve_institution_id


def load_verified_grading_documents(
    course_code,
    term_code,
    syllabi_dir,
    grading_dir,
    institution_id=None,
):
    institution_id = resolve_institution_id(institution_id)

    documents = []

    for path in sorted(Path(syllabi_dir).glob("*.json")):
        document = json.loads(
            path.read_text(encoding="utf-8")
        )

        if document.get("institution_id") != institution_id:
            continue

        if (
            document.get("course_code") == course_code
            and str(document.get("term_code")) == str(term_code)
        ):
            documents.append(document)

    if len(documents) != 1:
        return None

    document = documents[0]
    document_id = document.get("id", "")

    if not re.fullmatch(r"[A-Za-z0-9_-]+", document_id):
        return None

    reviewed_path = Path(grading_dir) / f"{document_id}.json"

    if not reviewed_path.is_file():
        return None

    reviewed = json.loads(
        reviewed_path.read_text(encoding="utf-8")
    )

    if (
        reviewed.get("institution_id") != institution_id
        or reviewed.get("document_id") != document_id
        or reviewed.get("course_code") != course_code
        or str(reviewed.get("term_code")) != str(term_code)
        or not document.get("file_hash")
        or reviewed.get("source_file_hash") != document["file_hash"]
    ):
        return None

    return document, reviewed
