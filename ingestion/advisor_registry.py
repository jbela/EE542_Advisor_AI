"""Load registered advisor senders and their permitted scope."""

import json
from pathlib import Path


REGISTRY_FILE = Path(__file__).with_name("trusted_advisors.json")

VALID_AUDIENCES = {"MS", "Undergraduate"}


def load_trusted_advisors():
    raw = json.loads(
        REGISTRY_FILE.read_text(encoding="utf-8")
    )

    if not isinstance(raw, dict):
        raise ValueError(
            "trusted_advisors.json must contain an object."
        )

    advisors = {}

    for address, profile in raw.items():
        email = address.strip().lower()

        if not email or not isinstance(profile, dict):
            raise ValueError(
                f"Invalid advisor registration: {address}"
            )

        enabled = profile.get("enabled", False)

        if not isinstance(enabled, bool):
            raise ValueError(
                f"enabled must be true or false: {email}"
            )

        if not enabled:
            continue

        department = str(
            profile.get("department", "")
        ).strip().upper()

        audience = profile.get("audience")

        if not department:
            raise ValueError(
                f"Missing department: {email}"
            )

        if audience not in VALID_AUDIENCES:
            raise ValueError(
                f"Invalid audience for {email}: {audience}"
            )

        if email in advisors:
            raise ValueError(
                f"Duplicate advisor registration: {email}"
            )

        advisors[email] = {
            "department": department,
            "audience": audience,
        }

    return advisors


def get_trusted_advisor(sender):
    email = sender.strip().lower()
    return load_trusted_advisors().get(email)

def normalize_audience(value):
    key = " ".join(str(value).split()).casefold()

    aliases = {
        "ms": "MS",
        "continuing ms students": "MS",
        "undergraduate": "Undergraduate",
        "undergraduate students": "Undergraduate",
    }

    return aliases.get(key)