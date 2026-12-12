"""Resolve the institution configured for this Advisor AI deployment."""

import os

from config.institution_config import load_institution_config


def get_active_institution():
    institution_id = os.getenv(
        "ADVISOR_INSTITUTION_ID",
        "usc",
    )

    return load_institution_config(institution_id)


def get_active_institution_id():
    return get_active_institution()["institution_id"]


def get_default_term(institution_id=None):
    """Return the requested institution's default academic term."""

    config = (
        get_active_institution()
        if institution_id is None
        else load_institution_config(institution_id)
    )

    term = config.get("default_term")

    if not isinstance(term, str) or not term.strip():
        raise ValueError("Institution default term is not configured.")

    return term
