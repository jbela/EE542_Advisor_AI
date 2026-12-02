"""Normalize academic document metadata across institutions."""

ACADEMIC_LEVELS = {
    "undergraduate",
    "graduate",
}

DOCUMENT_TYPES = {
    "policy",
    "syllabus",
    "course",
}


def normalize_academic_level(value):
    if value is None:
        return None

    value = str(value).strip().lower()

    aliases = {
        "undergrad": "undergraduate",
        "bachelor": "undergraduate",
        "bachelors": "undergraduate",
        "masters": "graduate",
        "master": "graduate",
        "postgraduate": "graduate",
    }

    value = aliases.get(value, value)

    if value not in ACADEMIC_LEVELS:
        return None

    return value


def normalize_document_metadata(document, institution_id):
    """Return normalized metadata without modifying the source."""

    if not isinstance(document, dict):
        raise TypeError("Document must be a dictionary.")

    if not isinstance(institution_id, str) or not institution_id.strip():
        raise ValueError("Institution ID is required.")

    source_type = document.get("source_type")

    if source_type == "syllabus" or "pages" in document:
        document_type = "syllabus"
    elif source_type == "course":
        document_type = "course"
    else:
        document_type = "policy"

    category = document.get("category")

    academic_level = normalize_academic_level(
        document.get("academic_level")
    )

    if academic_level is None:
        academic_level = normalize_academic_level(category)

    content_hash = (
        document.get("file_hash")
        if document_type == "syllabus"
        else document.get("content_hash") or document.get("file_hash")
    )

    return {
        "institution_id": institution_id.strip().lower(),
        "document_id": document.get("document_id") or document.get("id"),
        "document_type": document_type,
        "title": document.get("title"),
        "category": category,
        "academic_level": academic_level,
        "course_code": document.get("course_code"),
        "term_code": document.get("term_code"),
        "section_label": document.get("section_label"),
        "department": document.get("department"),
        "source_url": document.get("url"),
        "source_file": document.get("source_file"),
        "content_hash": content_hash,
        "retrieved_at": document.get("retrieved_at"),
        "effective_date": document.get("effective_date"),
        "published_date": document.get("published_date"),
    }
