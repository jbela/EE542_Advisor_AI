"""Migrate collected document metadata using trusted source configuration."""

import json
from pathlib import Path

from config.institution_config import load_institution_config


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"


def migrate_source_metadata(institution_id="usc"):
    config = load_institution_config(institution_id)

    sources_path = ROOT / config["sources_file"]

    sources = json.loads(
        sources_path.read_text(encoding="utf-8")
    )

    updated = 0

    for source in sources:
        if source.get("institution_id") != config["institution_id"]:
            raise ValueError(
                f"Institution mismatch for {source['id']}"
            )

        path = RAW_DIR / f"{source['id']}.json"

        if not path.is_file():
            continue

        document = json.loads(
            path.read_text(encoding="utf-8")
        )

        if document.get("id") != source["id"]:
            raise ValueError(
                f"Document ID mismatch: {path.name}"
            )

        if (
            document.get("url") != source["url"]
            or document.get("category") != source["category"]
        ):
            raise ValueError(
                f"Source metadata mismatch: {path.name}"
            )

        current = document.get("institution_id")

        if current == institution_id:
            continue

        if current not in (None, institution_id):
            raise ValueError(
                f"Conflicting institution identity: {path.name}"
            )

        document["institution_id"] = institution_id

        path.write_text(
            json.dumps(
                document,
                indent=2,
                ensure_ascii=False,
            ) + "\n",
            encoding="utf-8",
        )

        updated += 1

    print(f"Updated {updated} documents.")
    return updated


if __name__ == "__main__":
    migrate_source_metadata()
