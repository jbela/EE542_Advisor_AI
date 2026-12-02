"""Add trusted institution metadata to existing academic records."""

import argparse
import json
import os
from pathlib import Path

from config.institution_config import load_institution_config


ROOT = Path(__file__).resolve().parents[1]
COURSES_DIR = ROOT / "data" / "courses"
SYLLABI_DIR = ROOT / "data" / "processed" / "syllabi"


def migrate_academic_metadata(institution_id, apply=False):
    config = load_institution_config(institution_id)
    institution_id = config["institution_id"]

    paths = (
        sorted(COURSES_DIR.glob("ee_*.json"))
        + sorted(SYLLABI_DIR.glob("*.json"))
    )

    pending = []

    for path in paths:
        document = json.loads(path.read_text(encoding="utf-8"))

        current = document.get("institution_id")

        if current not in (None, institution_id):
            raise ValueError(
                f"Institution mismatch: {path.name}"
            )

        if path.parent == COURSES_DIR:
            if (
                not document.get("term_code")
                or not document.get("source_url")
                or not isinstance(document.get("courses"), list)
            ):
                raise ValueError(f"Invalid course dataset: {path.name}")
        else:
            if (
                document.get("source_type") != "syllabus"
                or not document.get("id")
                or not document.get("file_hash")
                or not isinstance(document.get("pages"), list)
            ):
                raise ValueError(f"Invalid syllabus: {path.name}")

        if current is None:
            updated = {
                **document,
                "institution_id": institution_id,
            }
            pending.append((path, updated))

    print("Institution:", institution_id)
    print("Records inspected:", len(paths))
    print("Records needing migration:", len(pending))

    if not apply:
        print("Dry run only. No files changed.")
        return len(pending)

    for path, document in pending:
        path.write_text(
            json.dumps(
                document,
                indent=2,
                ensure_ascii=False,
            ) + "\n",
            encoding="utf-8",
        )

    print("Updated records:", len(pending))
    return len(pending)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--institution",
        default=os.getenv("ADVISOR_INSTITUTION_ID", "usc"),
    )
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    migrate_academic_metadata(
        institution_id=args.institution,
        apply=args.apply,
    )


if __name__ == "__main__":
    main()
