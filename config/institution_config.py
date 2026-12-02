"""Load institution configuration without hardcoding universities."""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTITUTIONS_DIR = ROOT / "config" / "institutions"


def load_institution_config(institution_id):
    if not isinstance(institution_id, str):
        raise ValueError("Institution ID must be a string.")

    institution_id = institution_id.strip().lower()

    if not re.fullmatch(r"[a-z0-9_-]+", institution_id):
        raise ValueError("Invalid institution ID.")

    path = INSTITUTIONS_DIR / f"{institution_id}.json"

    if not path.is_file():
        raise FileNotFoundError(
            f"Institution configuration not found: {institution_id}"
        )

    config = json.loads(
        path.read_text(encoding="utf-8")
    )

    if config.get("institution_id") != institution_id:
        raise ValueError(
            "Institution configuration ID mismatch."
        )

    if not config.get("name"):
        raise ValueError("Institution name is required.")

    if not isinstance(config.get("academic_levels"), list):
        raise ValueError("Academic levels must be a list.")

    if not isinstance(config.get("departments"), list):
        raise ValueError("Departments must be a list.")

    return config
