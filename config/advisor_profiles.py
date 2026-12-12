"""Shared access to configured advisor identities."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROFILES_FILE = ROOT / "frontend" / "advisor_profiles.json"


def load_profiles():
    profiles = json.loads(
        PROFILES_FILE.read_text(encoding="utf-8")
    )

    if not isinstance(profiles, list):
        raise ValueError("Advisor profiles must be a list")

    ids = [profile["id"] for profile in profiles]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate advisor IDs")

    return profiles


def get_profile(advisor_id):
    if not advisor_id:
        return None

    return next(
        (
            profile
            for profile in load_profiles()
            if profile["id"] == advisor_id
        ),
        None,
    )
