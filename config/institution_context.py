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
