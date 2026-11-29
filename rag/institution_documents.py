"""Validate institution identity for locally stored academic documents."""

import json
from pathlib import Path

from config.institution_context import get_active_institution_id
from config.institution_config import load_institution_config


def resolve_institution_id(institution_id=None):
    if institution_id is None:
        institution_id = get_active_institution_id()

    config = load_institution_config(institution_id)

    return config["institution_id"]


def load_institution_document(path, institution_id=None):
    institution_id = resolve_institution_id(institution_id)
    path = Path(path)

    if not path.is_file():
        return None

    document = json.loads(
        path.read_text(encoding="utf-8")
    )

    if document.get("institution_id") != institution_id:
        raise ValueError(
            f"Institution mismatch in academic document: {path.name}"
        )

    return document


def iter_institution_documents(directory, pattern="*.json", institution_id=None):
    institution_id = resolve_institution_id(institution_id)

    for path in sorted(Path(directory).glob(pattern)):
        document = load_institution_document(
            path,
            institution_id=institution_id,
        )

        if document is not None:
            yield path, document
